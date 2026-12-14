"""MUBI Global Explorer — daily collector.

1. Finds every country where TMDB/JustWatch lists MUBI as a provider.
2. Pulls the full MUBI catalogue of each country (TMDB /discover).
3. Updates availability periods (first seen / last seen per film × country).
4. Enriches new films with TMDB metadata (+ Hebrew title/synopsis when available).
5. Adds IMDb ratings from the official non-commercial dataset.
6. Exports a compact JSON for the static website in docs/.

Usage:
    python collector/collect.py                 # full daily run
    python collector/collect.py --scheduled     # same, but only at 06:00+ Copenhagen, once a day
    python collector/collect.py --regions DK,IL # limit to some countries (testing)
    python collector/collect.py --export-only   # rebuild the site JSON from data/ only

Availability data: JustWatch (via TMDB). Metadata: TMDB. Ratings: IMDb non-commercial datasets.
"""
import argparse
import base64
import csv
import datetime as dt
import gzip
import html as htmllib
import re
import unicodedata
import io
import json
import os
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tmdb import TMDB  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE_DATA = ROOT / "docs" / "data"
FILMS_FILE = DATA / "films.jsonl"
PERIODS_FILE = DATA / "availability_periods.csv"
LOG_FILE = DATA / "collection_log.csv"
STATE_FILE = DATA / "state.json"
EMBED_FILE = DATA / "embeddings.jsonl"
COMING_FILE = DATA / "coming_soon.json"
COMING_URL = "https://mubimap.com/coming-soon-to-mubi/"
NEW_FILE = DATA / "new_arrivals.json"
NEW_URL = "https://mubimap.com/new-on-mubi/"
NEW_KEEP_DAYS = 120
OMDB_DAILY = 900          # free OMDb key: 1,000 requests a day
OMDB_REFRESH_DAYS = 60
CRITICS_USERS = DATA / "letterboxd_users.txt"
CRITICS_FILE = DATA / "letterboxd_reviews.json"
UA = "mubi-woobi personal site (github.com/superklooom/mubi-woobi)"
EMBED_MODEL = {"model": "Xenova/multilingual-e5-small", "dtype": "q8", "dim": 384}

IMDB_RATINGS_URL = "https://datasets.imdbws.com/title.ratings.tsv.gz"
TZ = ZoneInfo("Europe/Copenhagen")
RUN_HOUR = 6

VIDEO_LANGS = "en,null,xx,fr,de,es,it,pt,ja,ko,zh,da,sv,no,fi,he,ru,pl,ro,tr,fa,ar,hi,nl,el,cs,hu"
DROP_THRESHOLD = 0.70     # a country whose count falls below 70% of yesterday is "suspect": no removals recorded
MISSES_BEFORE_REMOVAL = 2  # a film must be missing on 2 consecutive runs before it counts as removed
METADATA_REFRESH_DAYS = 30
MAX_REFRESH_PER_RUN = 1500
RECENTLY_REMOVED_DAYS = 60
WORKERS = 8

PERIOD_FIELDS = ["tmdb_id", "country", "first_seen", "last_seen"]
LOG_FIELDS = ["run_start", "run_end", "status", "regions_ok", "regions_suspect", "regions_failed",
              "films_current", "added", "removed", "new_films", "api_calls", "message"]


# ---------------------------------------------------------------- storage

def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def load_films():
    films = {}
    if FILMS_FILE.exists():
        with FILMS_FILE.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    film = json.loads(line)
                    films[film["id"]] = film
    return films


def save_films(films):
    with FILMS_FILE.open("w", encoding="utf-8", newline="\n") as f:
        for fid in sorted(films):
            f.write(json.dumps(films[fid], ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")


def load_periods():
    if not PERIODS_FILE.exists():
        return []
    with PERIODS_FILE.open(encoding="utf-8", newline="") as f:
        return [{**r, "tmdb_id": int(r["tmdb_id"])} for r in csv.DictReader(f)]


def save_periods(periods):
    periods.sort(key=lambda r: (r["tmdb_id"], r["country"], r["first_seen"]))
    with PERIODS_FILE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PERIOD_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(periods)


def append_log(row):
    new = not LOG_FILE.exists()
    with LOG_FILE.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in LOG_FIELDS})


# ---------------------------------------------------------------- collection

def find_mubi(tmdb):
    """Return (provider_ids, regions) for MUBI. Override with env MUBI_PROVIDER_IDS='11'."""
    data = tmdb.get("/watch/providers/movie", language="en-US") or {}
    override = os.environ.get("MUBI_PROVIDER_IDS")
    wanted = {int(x) for x in override.split(",")} if override else None
    ids, regions = [], set()
    for p in data.get("results", []):
        name = (p.get("provider_name") or "").strip().lower()
        if (wanted and p["provider_id"] in wanted) or (not wanted and name == "mubi"):
            ids.append(p["provider_id"])
            regions.update((p.get("display_priorities") or {}).keys())
    if not ids:
        raise RuntimeError("MUBI was not found in TMDB's provider list")
    if not regions:  # fallback: ask each region
        all_regions = (tmdb.get("/watch/providers/regions") or {}).get("results", [])
        for r in all_regions:
            cc = r["iso_3166_1"]
            res = (tmdb.get("/watch/providers/movie", watch_region=cc) or {}).get("results", [])
            if any(p["provider_id"] in ids for p in res):
                regions.add(cc)
    return sorted(ids), sorted(regions)


def fetch_region(tmdb, region, provider_ids):
    """All TMDB ids of films on MUBI in one country. Raises on failure."""
    ids, page, total = set(), 1, 1
    while page <= total:
        res = tmdb.get("/discover/movie", watch_region=region,
                       with_watch_providers="|".join(map(str, provider_ids)),
                       include_adult="false", include_video="false",
                       sort_by="original_title.asc", page=page)
        if res is None:
            raise RuntimeError(f"discover returned 404 for {region}")
        total = min(res.get("total_pages", 1), 500)
        ids.update(m["id"] for m in res.get("results", []))
        page += 1
    return ids


def pick_trailer(m):
    """Best YouTube trailer key: official English trailer first, then any trailer (original language next), then a teaser."""
    vids = [v for v in ((m.get("videos") or {}).get("results") or []) if v.get("site") == "YouTube" and v.get("key")]
    if not vids:
        return None
    orig = m.get("original_language")
    rank = lambda v: ({"Trailer": 0, "Teaser": 1, "Clip": 3}.get(v.get("type"), 4),
                      0 if v.get("iso_639_1") == "en" else 1 if v.get("iso_639_1") == orig else 2,
                      0 if v.get("official") else 1, -(v.get("size") or 0))
    best = min(vids, key=rank)
    return best["key"] if best.get("type") in ("Trailer", "Teaser", "Clip") else None


def parse_movie(m, today):
    credits = m.get("credits") or {}
    crew, cast = credits.get("crew") or [], credits.get("cast") or []
    rd = m.get("release_date") or ""
    he = {}
    for t in ((m.get("translations") or {}).get("translations") or []):
        if t.get("iso_639_1") == "he":
            he = t.get("data") or {}
            break
    return {
        "id": m["id"],
        "title": m.get("title") or m.get("original_title"),
        "original_title": m.get("original_title"),
        "title_he": (he.get("title") or "").strip() or None,
        "release_date": rd or None,
        "year": int(rd[:4]) if rd[:4].isdigit() else None,
        "runtime": m.get("runtime") or None,
        "original_language": m.get("original_language"),
        "languages": [x["iso_639_1"] for x in m.get("spoken_languages") or []],
        "production_countries": [x["iso_3166_1"] for x in m.get("production_countries") or []],
        "genres": [g["name"] for g in m.get("genres") or []],
        "directors": list(dict.fromkeys(c["name"] for c in crew if c.get("job") == "Director")),
        "cast": [c["name"] for c in sorted(cast, key=lambda c: c.get("order", 999))[:10]],
        "overview": m.get("overview") or "",
        "overview_he": (he.get("overview") or "").strip() or None,
        "poster_path": m.get("poster_path"),
        "tmdb_rating": round(m["vote_average"], 1) if m.get("vote_count") else None,
        "tmdb_votes": m.get("vote_count") or 0,
        "imdb_id": (m.get("external_ids") or {}).get("imdb_id") or m.get("imdb_id"),
        "trailer": pick_trailer(m),
        "metadata_updated_at": today,
    }


def enrich(tmdb, films, ids, today):
    def one(fid):
        return fid, tmdb.get(f"/movie/{fid}", language="en-US",
                             append_to_response="credits,external_ids,translations,videos", include_video_language=VIDEO_LANGS)
    done = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for fut in as_completed([pool.submit(one, i) for i in ids]):
            try:
                fid, m = fut.result()
            except Exception as e:  # keep going; the film is retried tomorrow
                print(f"  ! metadata failed: {e}")
                continue
            if not m:
                continue
            old = films.get(fid, {})
            new = parse_movie(m, today)
            for k in ("imdb_rating", "imdb_votes", "rt", "mc", "omdb_checked"):
                if k in old:
                    new[k] = old[k]
            films[fid] = new
            done += 1
    return done


def add_imdb_ratings(films):
    wanted = {f["imdb_id"]: f for f in films.values() if f.get("imdb_id")}
    if not wanted:
        return 0
    req = urllib.request.Request(IMDB_RATINGS_URL, headers={"User-Agent": "mubi-global-explorer/1.0"})
    n = 0
    with urllib.request.urlopen(req, timeout=120) as resp:
        with gzip.open(io.BufferedReader(resp), "rt", encoding="utf-8") as f:
            next(f)
            for line in f:
                tconst, rating, votes = line.rstrip("\n").split("\t")
                film = wanted.get(tconst)
                if film:
                    film["imdb_rating"], film["imdb_votes"] = float(rating), int(votes)
                    n += 1
    return n


def update_periods(periods, state, seen, suspect, today):
    """seen: {region: set(ids)} for regions fetched successfully."""
    open_idx = {(p["tmdb_id"], p["country"]): p for p in periods if not p["last_seen"]}
    pending = state.setdefault("pending_missing", {})   # "id|CC" -> [misses, last_seen_date]
    last_ok = state.setdefault("region_last_ok", {})
    added, removed = {}, {}
    for cc, ids in seen.items():
        a = r = 0
        for fid in ids:
            key = f"{fid}|{cc}"
            pending.pop(key, None)
            if (fid, cc) not in open_idx:
                p = {"tmdb_id": fid, "country": cc, "first_seen": today, "last_seen": ""}
                periods.append(p)
                open_idx[(fid, cc)] = p
                a += 1
        if cc not in suspect:
            for (fid, c), p in list(open_idx.items()):
                if c != cc or fid in ids:
                    continue
                key = f"{fid}|{cc}"
                misses, last_seen = pending.get(key, [0, last_ok.get(cc, today)])
                misses += 1
                if misses >= MISSES_BEFORE_REMOVAL:
                    p["last_seen"] = last_seen
                    pending.pop(key, None)
                    del open_idx[(fid, c)]
                    r += 1
                else:
                    pending[key] = [misses, last_seen]
        last_ok[cc] = today
        added[cc], removed[cc] = a, r
    return added, removed


# ---------------------------------------------------------------- coming soon (MubiMap)

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def _norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def parse_coming_soon(page, today, past=False):
    """MubiMap list rows -> [{title, year, director, date, url}]. Dates have no year: infer it from today.
    past=True for "on MUBI since" lists (a date after today belongs to last year)."""
    rows = []
    pat = re.compile(r'<a href="(?P<url>/film/[^"]+)" class="list-row">.*?<div class="lr-title">(?P<title>.*?)</div>'
                     r'<div class="lr-meta">(?P<meta>.*?)</div>.*?<div class="lr-date">.*?<strong[^>]*>(?P<date>.*?)</strong>', re.S)
    t = dt.date.fromisoformat(today)
    for m in pat.finditer(page):
        title = htmllib.unescape(re.sub(r"<[^>]+>", "", m["title"])).strip()
        meta = [x.strip() for x in htmllib.unescape(re.sub(r"<[^>]+>", "", m["meta"])).split("·")]
        year = int(meta[0]) if meta and meta[0].isdigit() else None
        director = next((x for x in meta[1:] if x and not x.startswith("★")), None)
        dm = re.match(r"([A-Za-z]+)\s+(\d{1,2})", htmllib.unescape(m["date"]).strip())
        if not dm or dm[1].lower() not in MONTHS:
            continue
        d = dt.date(t.year, MONTHS[dm[1].lower()], int(dm[2]))
        if past and d > t + dt.timedelta(days=2):   # "December 28" seen in January is last year
            d = d.replace(year=t.year - 1)
        elif not past and d < t - dt.timedelta(days=60):  # "January 3" seen in December is next year
            d = d.replace(year=t.year + 1)
        rows.append({"title": title, "year": year, "director": director, "date": d.isoformat(),
                     "url": "https://mubimap.com" + m["url"]})
    return rows


def match_tmdb(tmdb, row, films, today):
    """Find the TMDB id for a coming-soon row (title + year, confirmed by director). Adds metadata to films."""
    surname = lambda name: (_norm(name).split() or [""])[-1]
    want = {surname(d) for d in (row["director"] or "").split(",") if d.strip()}
    tries = [dict(primary_release_year=row["year"])] if row["year"] else []
    tries.append({})
    for extra in tries:
        res = (tmdb.get("/search/movie", query=row["title"], include_adult="false", **extra) or {}).get("results", [])
        for cand in res[:6]:
            y = (cand.get("release_date") or "")[:4]
            if row["year"] and y.isdigit() and abs(int(y) - row["year"]) > 1:
                continue
            fid = cand["id"]
            if fid not in films or "trailer" not in films[fid]:
                m = tmdb.get(f"/movie/{fid}", language="en-US", append_to_response="credits,external_ids,translations,videos", include_video_language=VIDEO_LANGS)
                if not m:
                    continue
                parsed = parse_movie(m, today)
            else:
                parsed = films[fid]
            # surnames only: "Andrey" vs "Andrei", missing middle names etc.
            if not want or want & {surname(d) for d in parsed.get("directors", [])}:
                films[fid] = {**films.get(fid, {}), **parsed}
                return fid
    return None


def update_coming_soon(tmdb, films, today):
    req = urllib.request.Request(COMING_URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        page = r.read().decode("utf-8", "replace")
    rows = parse_coming_soon(page, today)
    if not rows:
        raise RuntimeError("coming-soon page parsed to 0 films (layout changed?)")
    unmatched = 0
    for row in rows:
        row["tmdb_id"] = match_tmdb(tmdb, row, films, today)
        unmatched += row["tmdb_id"] is None
    COMING_FILE.write_text(json.dumps({"fetched": today, "source": COMING_URL, "films": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return len(rows), unmatched


def update_new_arrivals(tmdb, films, today):
    """MubiMap's "New arrivals": films that arrived on MUBI recently, with the date. Kept and merged day by day."""
    req = urllib.request.Request(NEW_URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        page = r.read().decode("utf-8", "replace")
    rows = parse_coming_soon(page, today, past=True)
    if not rows:
        raise RuntimeError("new-arrivals page parsed to 0 films (layout changed?)")
    old = json.loads(NEW_FILE.read_text(encoding="utf-8")).get("films", []) if NEW_FILE.exists() else []
    known = {r["url"]: r for r in old}
    unmatched = 0
    for row in rows:
        prev = known.get(row["url"])
        row["tmdb_id"] = prev["tmdb_id"] if prev and prev.get("tmdb_id") else match_tmdb(tmdb, row, films, today)
        unmatched += row["tmdb_id"] is None
        known[row["url"]] = {**(prev or {}), **row}
    cutoff = (dt.date.fromisoformat(today) - dt.timedelta(days=NEW_KEEP_DAYS)).isoformat()
    keep = sorted((r for r in known.values() if r["date"] >= cutoff), key=lambda r: (r["date"], r["title"]), reverse=True)
    NEW_FILE.write_text(json.dumps({"fetched": today, "source": NEW_URL, "films": keep}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return len(rows), unmatched


# ---------------------------------------------------------------- Rotten Tomatoes + Metacritic (via OMDb)

def update_omdb(films, wanted_ids, today):
    """Tomatometer and Metascore for films on MUBI (and coming soon). A few hundred a day until all are done."""
    key = os.environ.get("OMDB_API_KEY", "").strip()
    if not key:
        return None
    stale = (dt.date.fromisoformat(today) - dt.timedelta(days=OMDB_REFRESH_DAYS)).isoformat()
    todo = [i for i in wanted_ids if i in films and films[i].get("imdb_id") and films[i].get("omdb_checked", "") < stale]
    todo.sort(key=lambda i: (films[i].get("omdb_checked") is not None, films[i].get("omdb_checked", "")))  # never-checked first
    done = found = 0
    for fid in todo[:OMDB_DAILY]:
        url = f"https://www.omdbapi.com/?i={films[fid]['imdb_id']}&apikey={urllib.parse.quote(key)}&tomatoes=true"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
                res = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 401:  # bad key or daily limit reached: try again tomorrow
                print(f"  ! OMDb: {e.read()[:120]!r}")
                break
            continue
        except Exception:
            continue
        if res.get("Response") == "False" and "limit" in (res.get("Error") or "").lower():
            print("  ! OMDb daily limit reached")
            break
        rt = mc = None
        for rating in res.get("Ratings") or []:
            if rating.get("Source") == "Rotten Tomatoes" and rating.get("Value", "").endswith("%"):
                rt = int(rating["Value"].rstrip("%"))
            elif rating.get("Source") == "Metacritic" and "/" in rating.get("Value", ""):
                mc = int(rating["Value"].split("/")[0])
        f = films[fid]
        f["rt"], f["mc"], f["omdb_checked"] = rt, mc, today
        if not f.get("runtime") and re.match(r"^\d+ min$", res.get("Runtime") or ""):
            f["runtime"] = int(res["Runtime"].split()[0])   # TMDB had no runtime: take OMDb's
        done += 1
        found += rt is not None
        time.sleep(0.15)
    return done, found, max(0, len(todo) - done)


# ---------------------------------------------------------------- Letterboxd reviews (public RSS of chosen members)

def _xml_text(el, tag, ns):
    x = el.find(tag, ns)
    return (x.text or "").strip() if x is not None and x.text else ""


def review_text(desc_html):
    """Letterboxd RSS description -> (plain text paragraphs, has_spoiler_warning). Empty text if only 'Watched on ...'."""
    paras = re.findall(r"<p>(.*?)</p>", desc_html or "", re.S)
    out, spoiler = [], False
    for p_ in paras:
        if "<img" in p_:
            continue
        txt = htmllib.unescape(re.sub(r"<br\s*/?>", "\n", p_))
        txt = re.sub(r"<[^>]+>", "", txt).strip()
        if not txt:
            continue
        if txt.lower().startswith("this review may contain spoilers"):
            spoiler = True
            continue
        if re.match(r"^(Watched|Rewatched) on ", txt) and len(paras) <= 2:
            continue
        out.append(txt)
    return "\n\n".join(out), spoiler


def update_letterboxd(today):
    import xml.etree.ElementTree as ET
    users = [u.strip() for u in CRITICS_USERS.read_text(encoding="utf-8").splitlines()
             if u.strip() and not u.strip().startswith("#")] if CRITICS_USERS.exists() else []
    store = json.loads(CRITICS_FILE.read_text(encoding="utf-8")) if CRITICS_FILE.exists() else {"members": {}, "entries": {}}
    ns = {"letterboxd": "https://letterboxd.com", "tmdb": "https://themoviedb.org", "dc": "http://purl.org/dc/elements/1.1/"}
    added = 0
    for user in users:
        req = urllib.request.Request(f"https://letterboxd.com/{user}/rss/",
                                     headers={"User-Agent": "Mozilla/5.0 (compatible; mubi-woobi personal feed reader)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            root = ET.fromstring(r.read())
        chan = root.find("channel")
        name = None
        for item in chan.findall("item"):
            fid = _xml_text(item, "tmdb:movieId", ns)
            if not fid.isdigit():
                continue                                   # lists etc.
            name = name or _xml_text(item, "dc:creator", ns)
            guid = _xml_text(item, "guid", None) or _xml_text(item, "link", None)
            text, spoiler = review_text(_xml_text(item, "description", None))
            rating = _xml_text(item, "letterboxd:memberRating", ns)
            entry = {"user": user, "tmdb_id": int(fid), "film": _xml_text(item, "letterboxd:filmTitle", ns),
                     "year": _xml_text(item, "letterboxd:filmYear", ns),
                     "rating": float(rating) if rating else None,
                     "liked": _xml_text(item, "letterboxd:memberLike", ns) == "Yes",
                     "rewatch": _xml_text(item, "letterboxd:rewatch", ns) == "Yes",
                     "watched": _xml_text(item, "letterboxd:watchedDate", ns) or None,
                     "text": text[:4000], "spoiler": spoiler, "link": _xml_text(item, "link", None)}
            if guid not in store["entries"]:
                added += 1
            store["entries"][guid] = entry
        store["members"][user] = {"name": name or user, "url": f"https://letterboxd.com/{user}/", "checked": today}
    CRITICS_FILE.write_text(json.dumps(store, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return len(users), added, len(store["entries"])


# ---------------------------------------------------------------- export

def export_site(films, periods, state):
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    today = dt.date.fromisoformat(state.get("last_run_date") or dt.date.today().isoformat())
    cutoff = (today - dt.timedelta(days=RECENTLY_REMOVED_DAYS)).isoformat()
    avail, removed = {}, {}
    for p in periods:
        if not p["last_seen"]:
            avail.setdefault(p["tmdb_id"], {})[p["country"]] = p["first_seen"]
        elif p["last_seen"] >= cutoff:
            removed.setdefault(p["tmdb_id"], {})[p["country"]] = p["last_seen"]

    coming = {}
    if COMING_FILE.exists():
        for r in json.loads(COMING_FILE.read_text(encoding="utf-8")).get("films", []):
            if r.get("tmdb_id") and r["date"] >= today.isoformat():
                coming[r["tmdb_id"]] = min(r["date"], coming.get(r["tmdb_id"], r["date"]))

    arrived = {}
    if NEW_FILE.exists():
        for r in json.loads(NEW_FILE.read_text(encoding="utf-8")).get("films", []):
            if r.get("tmdb_id"):
                arrived[r["tmdb_id"]] = max(r["date"], arrived.get(r["tmdb_id"], ""))

    reviews = {}
    if CRITICS_FILE.exists():
        cstore = json.loads(CRITICS_FILE.read_text(encoding="utf-8"))
        names = {u: m.get("name") or u for u, m in cstore.get("members", {}).items()}
        for e in cstore.get("entries", {}).values():
            if e.get("user") not in names:
                continue                                   # member removed from the list
            reviews.setdefault(e["tmdb_id"], []).append({
                "u": names[e["user"]], "un": e["user"], "r": e.get("rating"), "lk": e.get("liked"), "rw": e.get("rewatch"),
                "d": e.get("watched"), "x": e.get("text") or "", "s": e.get("spoiler"), "l": e.get("link")})
        for v in reviews.values():
            v.sort(key=lambda r: (bool(r["x"]), r["d"] or ""), reverse=True)

    vectors = {}
    if EMBED_FILE.exists():
        with EMBED_FILE.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    vectors[r["id"]] = base64.b64decode(r["e"])
    vec_blob = bytearray()

    out, overviews = [], {}
    for fid in sorted(set(avail) | set(removed) | set(coming) | set(arrived)):
        f = films.get(fid)
        if not f:
            continue
        av = avail.get(fid, {})
        rm = {c: d for c, d in removed.get(fid, {}).items() if c not in av}
        if not av and not rm and fid not in coming and fid not in arrived:
            continue
        out.append({
            "id": fid, "t": f.get("title"), "ot": f.get("original_title"), "ht": f.get("title_he"),
            "y": f.get("year"), "rt": f.get("runtime"), "ol": f.get("original_language"),
            "l": f.get("languages"), "pc": f.get("production_countries"), "g": f.get("genres"),
            "d": f.get("directors"), "c": f.get("cast"), "p": f.get("poster_path"),
            "tr": f.get("tmdb_rating"), "tv": f.get("tmdb_votes"), "tm": f.get("rt"), "mc": f.get("mc"),
            "im": f.get("imdb_id"), "ir": f.get("imdb_rating"), "iv": f.get("imdb_votes"),
            "av": av, "rm": rm,
        })
        if f.get("trailer"):
            out[-1]["yt"] = f["trailer"]
        if fid in coming:
            out[-1]["cs"] = coming[fid]
        if fid in arrived:
            out[-1]["na"] = arrived[fid]
        if fid in reviews:
            out[-1]["rv"] = reviews[fid]
        vec = vectors.get(fid)
        if vec and len(vec) == EMBED_MODEL["dim"]:
            out[-1]["vi"] = len(vec_blob) // EMBED_MODEL["dim"]
            vec_blob += vec
        overviews[fid] = {"en": f.get("overview") or "", "he": f.get("overview_he") or ""}

    catalog = {
        "generated_at": dt.datetime.now(TZ).isoformat(timespec="minutes"),
        "data_date": today.isoformat(),
        "region_baseline": state.get("region_baseline", {}),
        "regions": state.get("regions", []),
        "films": out,
        "embed": {**EMBED_MODEL, "count": len(vec_blob) // EMBED_MODEL["dim"]},
    }
    (SITE_DATA / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (SITE_DATA / "vectors.bin").write_bytes(bytes(vec_blob))
    (SITE_DATA / "overviews.json").write_text(json.dumps(overviews, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(out)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scheduled", action="store_true", help="skip unless it's 06:00+ in Copenhagen and no run today")
    ap.add_argument("--regions", help="comma-separated ISO codes, e.g. DK,IL (testing)")
    ap.add_argument("--export-only", action="store_true")
    ap.add_argument("--accept-drops", action="store_true", help="record removals even when a country's count drops sharply")
    ap.add_argument("--skip-imdb", action="store_true")
    ap.add_argument("--skip-coming", action="store_true")
    args = ap.parse_args()

    DATA.mkdir(exist_ok=True)
    state, films, periods = load_state(), load_films(), load_periods()

    if args.export_only:
        print(f"exported {export_site(films, periods, state)} films")
        return

    now = dt.datetime.now(TZ)
    today = now.date().isoformat()
    if args.scheduled and (now.hour < RUN_HOUR or state.get("last_run_date") == today):
        print(f"Skipping: {now:%H:%M} Copenhagen, last run {state.get('last_run_date')}")
        return

    run = {"run_start": now.isoformat(timespec="seconds"), "status": "ok", "message": ""}
    tmdb = TMDB(os.environ.get("TMDB_API_KEY", ""))
    try:
        provider_ids, regions = find_mubi(tmdb)
        if args.regions:
            only = {r.strip().upper() for r in args.regions.split(",")}
            regions = [r for r in regions if r in only]
        print(f"MUBI provider ids {provider_ids}; {len(regions)} countries")

        seen, failed = {}, []
        with ThreadPoolExecutor(WORKERS) as pool:
            futs = {pool.submit(fetch_region, tmdb, cc, provider_ids): cc for cc in regions}
            for fut in as_completed(futs):
                cc = futs[fut]
                try:
                    seen[cc] = fut.result()
                except Exception as e:
                    failed.append(cc)
                    print(f"  ! {cc}: {e}")
        if not seen:
            raise RuntimeError("no country could be fetched — nothing written")

        counts = state.setdefault("region_counts", {})
        baseline = state.setdefault("region_baseline", {})
        streak = state.setdefault("suspect_streak", {})
        suspect = set()
        for cc, ids in seen.items():
            prev = counts.get(cc)
            if prev and prev >= 50 and len(ids) < prev * DROP_THRESHOLD and not args.accept_drops:
                streak[cc] = streak.get(cc, 0) + 1
                if streak[cc] <= 3:  # a drop that persists for 4 runs is accepted as real
                    suspect.add(cc)
                    print(f"  ? {cc}: {len(ids)} films vs {prev} before — removals not recorded (day {streak[cc]}/3)")
            else:
                streak.pop(cc, None)
            if cc not in suspect:
                streak.pop(cc, None)
            if cc not in baseline:
                baseline[cc] = today  # films first seen on a country's first day are not "new"
            if cc not in suspect:
                counts[cc] = len(ids)

        added, removed = update_periods(periods, state, seen, suspect, today)

        current_ids = {p["tmdb_id"] for p in periods if not p["last_seen"]}
        need_meta = [i for i in current_ids if i not in films or "trailer" not in films[i]]
        stale_before = (dt.date.fromisoformat(today) - dt.timedelta(days=METADATA_REFRESH_DAYS)).isoformat()
        stale = sorted((i for i in current_ids if i in films and films[i].get("metadata_updated_at", "") < stale_before),
                       key=lambda i: films[i].get("metadata_updated_at", ""))[:MAX_REFRESH_PER_RUN]
        print(f"metadata: {len(need_meta)} new, {len(stale)} refresh")
        enrich(tmdb, films, need_meta + stale, today)

        if not args.skip_coming:
            try:
                n_cs, n_un = update_coming_soon(tmdb, films, today)
                print(f"coming soon: {n_cs} films ({n_un} not matched to TMDB)")
            except Exception as e:
                print(f"  ! coming soon skipped: {e}")
            try:
                n_u, n_new, n_all = update_letterboxd(today)
                print(f"letterboxd: {n_u} member(s), {n_new} new entries, {n_all} kept")
            except Exception as e:
                print(f"  ! letterboxd skipped: {e}")
            try:
                n_na, n_un = update_new_arrivals(tmdb, films, today)
                print(f"new arrivals: {n_na} films ({n_un} not matched to TMDB)")
            except Exception as e:
                print(f"  ! new arrivals skipped: {e}")

        if not args.skip_imdb:
            try:
                print(f"IMDb ratings: {add_imdb_ratings(films)} matched")
            except Exception as e:
                print(f"  ! IMDb ratings skipped: {e}")

        try:
            coming_ids = {r["tmdb_id"] for r in json.loads(COMING_FILE.read_text(encoding="utf-8")).get("films", [])
                          if r.get("tmdb_id")} if COMING_FILE.exists() else set()
            res = update_omdb(films, current_ids | coming_ids, today)
            if res is None:
                print("Rotten Tomatoes: no OMDB_API_KEY secret yet, skipped")
            else:
                print(f"Rotten Tomatoes: {res[0]} films checked, {res[1]} with a Tomatometer, {res[2]} still to do")
        except Exception as e:
            print(f"  ! Rotten Tomatoes skipped: {e}")

        state["regions"] = sorted(set(state.get("regions", [])) | set(seen))
        state["provider_ids"] = provider_ids
        state["last_run_date"] = today
        state.setdefault("initial_load", today)

        save_films(films)
        save_periods(periods)
        save_state(state)
        n_export = export_site(films, periods, state)

        run.update(regions_ok=len(seen) - len(suspect), regions_suspect=" ".join(sorted(suspect)),
                   regions_failed=" ".join(sorted(failed)), films_current=len(current_ids),
                   added=sum(added.values()), removed=sum(removed.values()), new_films=len(need_meta))
        if failed or suspect:
            run["status"] = "partial"
        summary = (f"{len(current_ids)} films on MUBI across {len(seen)} countries; "
                   f"+{run['added']} / -{run['removed']} availability changes; {len(need_meta)} new films; "
                   f"{n_export} exported; {tmdb.calls} API calls")
        print(summary)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                f.write(f"### MUBI update {today}\n{summary}\n")
                if suspect:
                    f.write(f"\n⚠️ Sharp drop, removals not recorded: {' '.join(sorted(suspect))}\n")
                if failed:
                    f.write(f"\n❌ Failed: {' '.join(sorted(failed))}\n")
    except BaseException as e:
        run["status"], run["message"] = "error", str(e)[:300]
        traceback.print_exc()
        raise
    finally:
        run["run_end"] = dt.datetime.now(TZ).isoformat(timespec="seconds")
        run["api_calls"] = tmdb.calls
        append_log(run)


if __name__ == "__main__":
    main()
