"""Daily e-mail recap: films that arrived on MUBI today (any country) + the full Coming Soon list.

    python collector/recap.py --preview recap.html   # write the e-mail to a file, send nothing
    python collector/recap.py --scheduled            # send once a day, from 10:00 Copenhagen time
    python collector/recap.py --force                # send now, even if already sent today

Secrets (GitHub → Settings → Secrets → Actions):
    SMTP_USER   the sending Gmail address           SMTP_PASS  its 16-letter App Password
    MAIL_TO     recipients, comma-separated         (optional) SMTP_HOST / SMTP_PORT, default Gmail
"""
import argparse
import csv
import datetime as dt
import html
import json
import os
import smtplib
import sys
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
EMAIL_STATE = DATA / "email_state.json"
TZ = ZoneInfo("Europe/Copenhagen")
SEND_HOUR = 10
MY_COUNTRY = os.environ.get("MY_COUNTRY", "DK")
MAX_NEW = 40
WATCH_COUNTRIES = ["DK", "IL"]           # shown at the top of every film: available here or not
MAJOR = ["US", "GB", "DE", "FR", "IT", "ES", "CA", "AU", "NL", "SE", "JP", "BR", "MX", "IN", "TR", "IE", "BE", "AT",
         "CH", "NO", "FI", "PL", "PT", "NZ", "AR", "KR", "SG", "ZA", "GR", "CZ"]   # order for the "available in" list
SHOW_COUNTRIES = 6
IMG = "https://image.tmdb.org/t/p/"

try:  # country / language names
    from babel import Locale
    _EN = Locale("en")
    TERRITORIES, LANGUAGES = _EN.territories, _EN.languages
except Exception:  # babel missing: fall back to codes
    TERRITORIES, LANGUAGES = {}, {}
HISTORIC = {"SU": "Soviet Union", "DD": "East Germany", "XG": "East Germany", "YU": "Yugoslavia", "CS": "Czechoslovakia",
            "XC": "Czechoslovakia", "BU": "Burma", "ZR": "Zaire", "AN": "Netherlands Antilles", "XK": "Kosovo"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

ACCENT, INK, MUTED, LINE, BG, CARD = "#e9b44c", "#1a1405", "#6b6b73", "#e7e4dc", "#f6f4ef", "#ffffff"
e = lambda s: html.escape(str(s or ""), quote=True)


def country(c):
    return HISTORIC.get(c) or TERRITORIES.get(c) or c


def language(code):
    return "No dialogue" if code == "xx" else LANGUAGES.get(code) or code


def en_date(iso, weekday=False, year=False):
    d = dt.date.fromisoformat(iso)
    s = f"{MONTHS[d.month - 1]} {d.day}" + (f", {d.year}" if year else "")
    return (f"{DAYS[d.weekday()]}, " if weekday else "") + s


# ---------------------------------------------------------------- data

def load():
    films = {}
    with (DATA / "films.jsonl").open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                x = json.loads(line)
                films[x["id"]] = x
    with (DATA / "availability_periods.csv").open(encoding="utf-8", newline="") as f:
        periods = [{**r, "tmdb_id": int(r["tmdb_id"])} for r in csv.DictReader(f)]
    state = json.loads((DATA / "state.json").read_text(encoding="utf-8"))
    coming_file = DATA / "coming_soon.json"
    coming = json.loads(coming_file.read_text(encoding="utf-8")) if coming_file.exists() else {"films": []}
    return films, periods, state, coming


def build(today, site_url, simulate_new=0):
    films, periods, state, coming = load()
    base = state.get("region_baseline", {})
    current = {}
    for p in periods:
        if not p["last_seen"]:
            current.setdefault(p["tmdb_id"], set()).add(p["country"])

    # films that arrived today, in any country (not counting a country's first day of tracking)
    new = {}
    for p in periods:
        if p["first_seen"] == today and p["first_seen"] > base.get(p["country"], "") and not p["last_seen"]:
            new.setdefault(p["tmdb_id"], set()).add(p["country"])
    # films MubiMap lists as arriving today (countries: wherever we see them now)
    na_file = DATA / "new_arrivals.json"
    if na_file.exists():
        for r in json.loads(na_file.read_text(encoding="utf-8")).get("films", []):
            if r["date"] == today and r.get("tmdb_id") in films:
                new.setdefault(r["tmdb_id"], set(current.get(r["tmdb_id"], ())))
    if simulate_new:  # preview only: pretend some films arrived today
        import random
        rnd = random.Random(4)
        for fid in rnd.sample(sorted(current), simulate_new):
            new[fid] = set(rnd.sample(sorted(current[fid]), min(len(current[fid]), rnd.randint(1, 6))))
    new_list = sorted((fid for fid in new if fid in films),
                      key=lambda i: (MY_COUNTRY not in new[i], -len(new[i]), -(films[i].get("imdb_rating") or 0)))

    upcoming = [r for r in coming.get("films", []) if r["date"] >= today]
    upcoming.sort(key=lambda r: (r["date"], r["title"]))
    # what the last sent e-mail already told: {film: date}. Older state files kept a plain list of films.
    prev = json.loads(EMAIL_STATE.read_text(encoding="utf-8")).get("coming_sent") if EMAIL_STATE.exists() else None
    key = lambda r: str(r.get("tmdb_id") or r["url"])
    if isinstance(prev, list):
        prev = {k: None for k in prev}
    if prev is None:
        newly_announced, date_changed = set(), set()
    else:
        newly_announced = {key(r) for r in upcoming} - set(prev)
        date_changed = {key(r) for r in upcoming if prev.get(key(r)) not in (None, r["date"])}

    html_body = render(today, site_url, films, current, new, new_list, upcoming, newly_announced | date_changed)
    n_new = len(new_list)
    subject = (f"Mubi-Woobi News · {en_date(today)}: "
               + (f"{n_new} new films" if n_new != 1 else "1 new film") + f" · {len(upcoming)} coming soon")
    text = plain_text(today, site_url, films, new, new_list, upcoming)
    has_news = bool(new_list or newly_announced or date_changed)
    print(f"news: {len(new_list)} new films, {len(newly_announced)} newly announced, {len(date_changed)} date changes")
    return subject, html_body, text, {key(r): r["date"] for r in upcoming}, has_news


# ---------------------------------------------------------------- rendering (e-mail safe: tables + inline styles)

def button(label, url, primary=False):
    style = (f"background:{ACCENT};color:{INK};border:1px solid {ACCENT};" if primary
             else f"background:#fff;color:#222;border:1px solid {LINE};")
    return (f'<a href="{e(url)}" style="{style}display:inline-block;padding:6px 11px;border-radius:7px;'
            f'font-size:13px;text-decoration:none;margin:0 6px 6px 0;font-weight:600">{e(label)}</a>')


def links(f, site_url):
    fid = f["id"]
    out = [button("Our site", f"{site_url}#film={fid}", primary=True),
           button("MUBI", f"https://mubi.com/search/films?query={quote(f.get('original_title') or f.get('title') or '')}")]
    if f.get("imdb_id"):
        out.append(button("IMDb", f"https://www.imdb.com/title/{f['imdb_id']}/"))
    out.append(button("TMDB", f"https://www.themoviedb.org/movie/{fid}"))
    out.append(button("Letterboxd", f"https://letterboxd.com/tmdb/{fid}/"))
    if f.get("trailer"):
        out.insert(1, button("▶ Trailer", f"https://www.youtube.com/watch?v={f['trailer']}"))
    return "".join(out)


def ratings(f):
    parts = []
    if f.get("imdb_rating"):
        parts.append(f"IMDb {f['imdb_rating']:.1f}")
    if f.get("tmdb_rating"):
        parts.append(f"TMDB {f['tmdb_rating']:.1f}")
    if f.get("rt") is not None:
        parts.append(f"Rotten Tomatoes {f['rt']}%")
    return "".join(f'<span style="display:inline-block;background:#fff4d6;color:#7a5600;border:1px solid #f3d27a;'
                   f'border-radius:999px;padding:2px 9px;font-size:12.5px;font-weight:700;margin:0 6px 0 0">★ {e(p)}</span>'
                   for p in parts)


def poster(f, width, size="w185"):
    h = int(width * 1.5)
    if f.get("poster_path"):
        return (f'<img src="{IMG}{size}{e(f["poster_path"])}" width="{width}" height="{h}" alt="" '
                f'style="display:block;border-radius:8px;width:{width}px;height:{h}px;object-fit:cover;border:0">')
    return f'<div style="width:{width}px;height:{h}px;border-radius:8px;background:#2a2a30"></div>'


def title_block(f, size=20):
    t = f.get("title")
    others = [f.get("original_title")] if f.get("original_title") and f.get("original_title") != t else []
    out = f'<div style="font-family:Georgia,\'Frank Ruhl Libre\',serif;font-size:{size}px;font-weight:700;line-height:1.2;color:#111">{e(t)}</div>'
    if others:
        out += f'<div dir="auto" style="font-family:Georgia,serif;color:{MUTED};font-size:14px;margin-top:2px">{e(" / ".join(others))}</div>'
    return out


def film_card(f, countries_today, current, site_url):
    meta = " · ".join(e(x) for x in [f.get("year"), f'{f["runtime"]} min' if f.get("runtime") else None,
                                         ", ".join(f.get("directors", [])[:2]) or None] if x)
    genres = ", ".join(f.get("genres", []))
    prod = ", ".join(country(c) for c in f.get("production_countries", []))
    langs = ", ".join(language(l) for l in dict.fromkeys([f.get("original_language")] + f.get("languages", [])) if l)
    syn = (f.get("overview") or "").strip()
    if len(syn) > 330:
        syn = syn[:330].rsplit(" ", 1)[0] + "…"
    now = current.get(f["id"], set())
    pills = []
    for c in WATCH_COUNTRIES:
        if c in now:
            label = f"✓ {country(c)}" + (" · new today" if c in countries_today else "")
            style = f"background:{ACCENT};color:{INK};border:1px solid {ACCENT}"
        else:
            label = f"✗ Not in {country(c)}"
            style = f"background:#fff;color:{MUTED};border:1px solid {LINE}"
        pills.append(f'<span style="{style};border-radius:6px;padding:2px 8px;font-size:12px;font-weight:700;'
                     f'display:inline-block;margin:0 6px 6px 0">{e(label)}</span>')
    flag = "".join(pills) + "<br>"
    rank = {c: i for i, c in enumerate(MAJOR)}
    others = sorted((c for c in now if c not in WATCH_COUNTRIES), key=lambda c: (rank.get(c, 999), country(c)))
    shown_c = others[:SHOW_COUNTRIES]
    avail_txt = ", ".join(e(country(c)) for c in shown_c)
    if len(others) > SHOW_COUNTRIES:
        avail_txt += f' <span style="color:{MUTED}">and {len(others) - SHOW_COUNTRIES} more</span>'
    details = "".join(
        f'<tr><td style="color:{MUTED};padding:1px 10px 1px 0;white-space:nowrap;vertical-align:top">{k}</td><td style="padding:1px 0">{v}</td></tr>'
        for k, v in [("Genre", e(genres)), ("Produced in", e(prod)), ("Languages", e(langs)),
                     ("Cast", e(", ".join(f.get("cast", [])[:5]))), ("Available in", avail_txt)] if v)
    return f'''
<tr><td style="padding:0 0 14px">
 <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{CARD};border:1px solid {LINE};border-radius:12px">
  <tr>
   <td width="124" valign="top" style="padding:16px 0 16px 16px">{poster(f, 108)}</td>
   <td valign="top" style="padding:16px 16px 16px 16px;font-size:14px;line-height:1.5;color:#222">
     {flag}{title_block(f)}
     <div style="color:{MUTED};font-size:13.5px;margin:4px 0 6px">{meta}</div>
     <div style="margin:0 0 8px">{ratings(f)}</div>
     {f'<div style="margin:0 0 8px;color:#333">{e(syn)}</div>' if syn else ""}
     <table role="presentation" cellpadding="0" cellspacing="0" style="font-size:13px;margin:0 0 10px">{details}</table>
     <div>{links(f, site_url)}</div>
   </td>
  </tr>
 </table>
</td></tr>'''


def coming_row(r, films, current, site_url, is_new):
    f = films.get(r.get("tmdb_id")) if r.get("tmdb_id") else None
    when = f'''<td width="118" valign="middle" align="center" style="padding:12px 12px 12px 0">
      <div style="color:{MUTED};font-size:11.5px">{DAYS[dt.date.fromisoformat(r["date"]).weekday()]}</div>
      <div style="background:{ACCENT};color:{INK};border-radius:8px;padding:6px 8px;font-weight:800;font-size:15px;margin-top:3px">{e(en_date(r["date"]))}</div></td>'''
    badge = (f'<span style="background:#e8f7ee;color:#1d7a44;border:1px solid #bfe6cf;border-radius:999px;padding:1px 8px;'
             f'font-size:11.5px;font-weight:700;margin-left:6px">New</span>') if is_new else ""
    if f:
        meta = " · ".join(e(x) for x in [f.get("year"), f'{f["runtime"]} min' if f.get("runtime") else None,
                                             ", ".join(f.get("directors", [])[:2]) or None] if x)
        n_now = len(current.get(f["id"], ()))
        already = f'<div style="color:#1d7a44;font-size:12.5px">Already on MUBI in {n_now} {"country" if n_now == 1 else "countries"}</div>' if n_now else ""
        body = f'''{title_block(f, 17)}{badge}
          <div style="color:{MUTED};font-size:13px;margin:3px 0 4px">{meta} {ratings(f)}</div>{already}
          <div style="margin-top:6px">{button("Our site", f"{site_url}#film={f['id']}", True)}{button("IMDb", f"https://www.imdb.com/title/{f['imdb_id']}/") if f.get("imdb_id") else ""}{button("Letterboxd", f"https://letterboxd.com/tmdb/{f['id']}/")}{button("▶ Trailer", f"https://www.youtube.com/watch?v={f['trailer']}") if f.get("trailer") else ""}</div>'''
        pic = poster(f, 60, "w154")
    else:
        body = f'''<div style="font-family:Georgia,serif;font-size:17px;font-weight:700">{e(r["title"])}</div>{badge}
          <div style="color:{MUTED};font-size:13px">{e(" · ".join(str(x) for x in [r.get("year"), r.get("director")] if x))}</div>
          <div style="margin-top:6px">{button("MubiMap", r["url"])}</div>'''
        pic = poster({}, 60)
    return f'''<tr><td style="border-bottom:1px solid {LINE}">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
        <td width="72" valign="top" style="padding:12px 0 12px 12px">{pic}</td>
        <td valign="top" style="padding:12px 4px;font-size:14px;color:#222">{body}</td>
        {when}
      </tr></table></td></tr>'''


def render(today, site_url, films, current, new, new_list, upcoming, newly_announced):
    shown = new_list[:MAX_NEW]
    more = len(new_list) - len(shown)
    new_html = "".join(film_card(films[i], new[i], current, site_url) for i in shown)
    if not new_list:
        new_html = (f'<tr><td style="padding:14px 16px;background:{CARD};border:1px solid {LINE};border-radius:12px;color:{MUTED}">'
                    f'No new films arrived on MUBI today in the countries we track.</td></tr>')
    if more:
        new_html += f'<tr><td style="padding:0 0 14px">{button(f"And {more} more: see the full list on the site", site_url + "#added=7", True)}</td></tr>'
    keyf = lambda r: str(r.get("tmdb_id") or r["url"])
    coming_html = "".join(coming_row(r, films, current, site_url, keyf(r) in newly_announced) for r in upcoming) or \
        f'<tr><td style="padding:14px;color:{MUTED}">No films have been announced as coming soon right now.</td></tr>'
    n_ann = len(newly_announced)
    section = lambda title, sub: (f'<tr><td style="padding:22px 2px 10px"><div style="font-size:12px;letter-spacing:.08em;color:#a07a1f;font-weight:800">{sub}</div>'
                                  f'<div style="font-family:Georgia,serif;font-size:24px;font-weight:700;color:#111">{title}</div></td></tr>')
    return f'''<!DOCTYPE html><html lang="en" dir="ltr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>Mubi-Woobi News</title></head>
<body style="margin:0;background:{BG};font-family:Arial,Helvetica,sans-serif">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG}"><tr><td align="center" style="padding:20px 10px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:680px;text-align:left">
  <tr><td style="background:#0f0f11;border-radius:14px;padding:22px 22px 20px">
    <div style="font-family:Georgia,serif;font-size:28px;font-weight:700;color:#f2efe8">Mubi-Woobi News</div>
    <div style="color:#c9c5bd;font-size:14px;margin-top:4px">{e(en_date(today, weekday=True, year=True))}</div>
    <div style="margin-top:14px">
      <span style="display:inline-block;background:{ACCENT};color:{INK};border-radius:999px;padding:5px 12px;font-weight:800;font-size:14px;margin:0 6px 6px 0">{len(new_list)} new today</span>
      <span style="display:inline-block;border:1px solid {ACCENT};color:{ACCENT};border-radius:999px;padding:5px 12px;font-weight:700;font-size:14px;margin:0 6px 6px 0">{len(upcoming)} coming soon{f" · {n_ann} new or updated" if n_ann else ""}</span>
    </div>
  </td></tr>
  {section("New on MUBI today", "JUST ARRIVED · ALL COUNTRIES")}
  {new_html}
  {section("Coming soon to MUBI", "COMING SOON")}
  <tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{CARD};border:1px solid {LINE};border-radius:12px">{coming_html}</table></td></tr>
  <tr><td style="padding:22px 4px 8px;color:{MUTED};font-size:12px;line-height:1.6">
    {button("Open MUBI Global Explorer", site_url, True)}<br>
    Availability: JustWatch (via TMDB). Film data and posters: TMDB. IMDb ratings: IMDb Non-Commercial Datasets. Coming soon list: MubiMap.
    A personal project, not affiliated with MUBI. To stop receiving this e-mail, just reply to it.
  </td></tr>
</table></td></tr></table></body></html>'''


def plain_text(today, site_url, films, new, new_list, upcoming):
    lines = [f"Mubi-Woobi News · {en_date(today, year=True)}", "", f"New on MUBI today ({len(new_list)}):"]
    for i in new_list[:MAX_NEW]:
        f = films[i]
        lines.append(f"- {f['title']} ({f.get('year')}) · {', '.join(country(c) for c in sorted(new[i]))} · {site_url}#film={i}")
    lines += ["", f"Coming soon ({len(upcoming)}):"]
    for r in upcoming:
        lines.append(f"- {en_date(r['date'])}: {r['title']} ({r.get('year')}) · {r.get('director') or ''}")
    lines += ["", site_url]
    return "\n".join(lines)


# ---------------------------------------------------------------- send

def send(subject, html_body, text):
    user, pw = os.environ.get("SMTP_USER", "").strip(), os.environ.get("SMTP_PASS", "").replace(" ", "").strip()
    to = [a.strip() for a in os.environ.get("MAIL_TO", "").split(",") if a.strip()]
    if not (user and pw and to):
        raise SystemExit("Missing secrets: SMTP_USER, SMTP_PASS and MAIL_TO")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr(("Mubi-Woobi News", user))
    msg["To"] = user
    msg["Bcc"] = ", ".join(to)
    msg["Message-ID"] = make_msgid(domain=user.split("@")[-1])
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")
    host, port = os.environ.get("SMTP_HOST") or "smtp.gmail.com", int(os.environ.get("SMTP_PORT") or 465)
    with smtplib.SMTP_SSL(host, port, timeout=60) as s:
        s.login(user, pw)
        s.send_message(msg)
    print(f"sent to {len(to)} recipient(s): {subject}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write the e-mail HTML here and send nothing")
    ap.add_argument("--scheduled", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--simulate-new", type=int, default=0, help="preview only: pretend N films arrived today")
    ap.add_argument("--date", help="treat this date (YYYY-MM-DD) as today")
    args = ap.parse_args()

    now = dt.datetime.now(TZ)
    today = args.date or now.date().isoformat()
    site = os.environ.get("SITE_URL") or "https://superklooom.github.io/mubi-woobi/"
    est = json.loads(EMAIL_STATE.read_text(encoding="utf-8")) if EMAIL_STATE.exists() else {}

    if args.scheduled and not args.force and (now.hour < SEND_HOUR or est.get("last_sent") == today):
        print(f"Skipping: {now:%H:%M} Copenhagen, last sent {est.get('last_sent')}")
        return
    collected = json.loads((DATA / "state.json").read_text(encoding="utf-8")).get("last_run_date")
    if args.scheduled and not args.force and collected != today:
        print(f"Waiting: today's catalogue update hasn't run yet (last update {collected})")
        return

    subject, html_body, text, coming_now, has_news = build(today, site, args.simulate_new)
    if args.preview:
        Path(args.preview).write_text(html_body, encoding="utf-8")
        print(f"preview written: {args.preview}\nsubject: {subject}")
        return
    if not has_news and not args.force:
        print("No news today (no new films, nothing newly announced): no e-mail sent.")
        return
    send(subject, html_body, text)
    prev = est.get("coming_sent") or {}
    if isinstance(prev, list):
        prev = {k: None for k in prev}
    est.update(last_sent=today, coming_sent={**prev, **coming_now})
    EMAIL_STATE.write_text(json.dumps(est, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
