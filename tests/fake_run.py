"""Offline end-to-end test: runs the collector against a fake TMDB over several 'days'.

    python -I tests/fake_run.py
Writes into a temporary copy of the repo, so real data/ is untouched.
"""
import datetime as real_dt
import json
import random
import shutil
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp()) / "repo"
shutil.copytree(SRC, TMP, ignore=shutil.ignore_patterns("data", "mubi.sqlite", "__pycache__", "*.zip"))
(TMP / "data").mkdir()
sys.path.insert(0, str(TMP / "collector"))

import collect  # noqa: E402
import tmdb as tmdb_mod  # noqa: E402

rnd = random.Random(7)
A = ["Quiet", "Silver", "Last", "Distant", "Burning", "Paper", "Hidden", "Northern", "Small", "Winter", "Blue", "Late"]
B = ["Harbor", "Summer", "Rooms", "River", "Garden", "Letters", "Mountain", "Tide", "Hours", "Island", "Station", "Light"]
LANGS = ["fr", "ja", "it", "de", "es", "ko", "pt", "da", "he", "ro", "fa", "ru", "en"]
COUNTRIES = {"fr": ["FR"], "ja": ["JP"], "it": ["IT"], "de": ["DE"], "es": ["ES", "AR"], "ko": ["KR"], "pt": ["BR", "PT"],
             "da": ["DK"], "he": ["IL"], "ro": ["RO"], "fa": ["IR", "FR"], "ru": ["SU"], "en": ["GB", "US"]}
GENRES = ["Drama", "Comedy", "Documentary", "Romance", "Thriller", "Horror", "Science Fiction", "Animation", "History"]
REGIONS = ["DK", "IL", "US", "GB", "FR", "DE", "JP", "BR", "TR", "IN"]

FILMS = {}
for i in range(1, 181):
    lang = rnd.choice(LANGS)
    year = rnd.randint(1955, 2026)
    FILMS[1000 + i] = {
        "id": 1000 + i, "title": f"The {rnd.choice(A)} {rnd.choice(B)}", "original_language": lang,
        "release_date": f"{year}-{rnd.randint(1,12):02d}-15", "runtime": rnd.randint(70, 190),
        "spoken_languages": [{"iso_639_1": lang}] + ([{"iso_639_1": "en"}] if rnd.random() < .3 else []),
        "production_countries": [{"iso_3166_1": c} for c in COUNTRIES[lang]],
        "genres": [{"name": g} for g in rnd.sample(GENRES, rnd.randint(1, 3))],
        "credits": {"crew": [{"job": "Director", "name": f"Director {chr(65 + i % 26)}{i % 17}"}],
                    "cast": [{"name": f"Actor {i % 40 + j}", "order": j} for j in range(6)]},
        "overview": "A synthetic demo synopsis used only for testing the interface.",
        "translations": {"translations": [{"iso_639_1": "he", "data": {"title": f"סרט הדגמה {i}", "overview": "תקציר הדגמה בעברית."}}]} if i % 3 == 0 else {},
        "poster_path": None, "vote_average": round(rnd.uniform(5.5, 8.6), 1), "vote_count": rnd.randint(10, 9000),
        "external_ids": {"imdb_id": f"tt{9000000 + i}"},
    }
    FILMS[1000 + i]["original_title"] = FILMS[1000 + i]["title"]

CATALOG = {cc: set(rnd.sample(sorted(FILMS), rnd.randint(40, 110))) for cc in REGIONS}


def fake_get(self, path, **p):
    self.calls += 1
    if path == "/watch/providers/movie":
        return {"results": [{"provider_id": 8, "provider_name": "Netflix", "display_priorities": {"DK": 1}},
                            {"provider_id": 11, "provider_name": "MUBI", "display_priorities": {c: 5 for c in REGIONS}},
                            {"provider_id": 201, "provider_name": "MUBI Amazon Channel", "display_priorities": {"US": 9}}]}
    if path == "/discover/movie":
        assert p["with_watch_providers"] == "11", p
        ids = sorted(CATALOG[p["watch_region"]])
        page = int(p["page"])
        chunk = ids[(page - 1) * 20: page * 20]
        return {"page": page, "total_pages": max(1, -(-len(ids) // 20)), "results": [{"id": x} for x in chunk]}
    if path.startswith("/movie/"):
        return FILMS.get(int(path.split("/")[2]))
    raise AssertionError(path)


tmdb_mod.TMDB.get = fake_get
collect.TMDB.get = fake_get


def run_day(day, *extra):
    class FakeDT(real_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return real_dt.datetime(2026, 12, day, 6, 5, tzinfo=tz)
    collect.dt.datetime = FakeDT
    sys.argv = ["collect.py", "--skip-imdb", "--skip-coming", *extra]
    import os
    os.environ["TMDB_API_KEY"] = "fake"
    collect.main()


def current(cc):
    return {p["tmdb_id"] for p in collect.load_periods() if p["country"] == cc and not p["last_seen"]}


run_day(10)
assert current("DK") == CATALOG["DK"]

# day 11: 3 films leave DK, 2 arrive
gone = set(sorted(CATALOG["DK"])[:3]); arrive = set(sorted(set(FILMS) - CATALOG["DK"])[:2])
CATALOG["DK"] = (CATALOG["DK"] - gone) | arrive
run_day(11)
assert gone <= current("DK"), "should wait for a 2nd miss before removal"
assert arrive <= current("DK")
run_day(12)
assert not (gone & current("DK")), "removed after 2 misses"
closed = [p for p in collect.load_periods() if p["country"] == "DK" and p["tmdb_id"] in gone]
assert all(p["last_seen"] == "2026-12-10" for p in closed), closed

# day 13: IL collapses to 20% -> suspect, nothing removed
before = current("IL")
CATALOG["IL"] = set(sorted(CATALOG["IL"])[: len(CATALOG["IL"]) // 5])
run_day(13); run_day(14)
assert current("IL") == before, "suspect drop must not remove films"

# scheduled gate: second run on same day is skipped
calls_before = len(open(collect.LOG_FILE, encoding="utf-8").readlines())
run_day(14, "--scheduled")
assert len(open(collect.LOG_FILE, encoding="utf-8").readlines()) == calls_before

# a drop that persists is eventually accepted (day 4 of the drop + 2 misses)
run_day(15); run_day(16); run_day(17)
assert current("IL") == CATALOG["IL"], "persistent drop should be accepted"

cat = json.loads((TMP / "docs/data/catalog.json").read_text(encoding="utf-8"))
print("films exported:", len(cat["films"]), "| regions:", cat["regions"])
removed = [f for f in cat["films"] if "DK" in f["rm"]]
assert len(removed) == 3, removed
new_dk = [f for f in cat["films"] if f["av"].get("DK", "") > cat["region_baseline"]["DK"]]
assert {f["id"] for f in new_dk} == arrive

import build_sqlite  # noqa: E402
build_sqlite.main()
import sqlite3  # noqa: E402
db = sqlite3.connect(TMP / "mubi.sqlite")
print("sqlite current rows:", db.execute("select count(*) from view_current_availability").fetchone()[0])

out = SRC / "tests" / "demo_data"
shutil.rmtree(out, ignore_errors=True)
shutil.copytree(TMP / "docs/data", out)
print("ALL TESTS PASSED; demo data in", out)
