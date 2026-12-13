"""Build a SQLite database from data/ for Power BI, DB Browser, Excel etc.

    python collector/build_sqlite.py            -> mubi.sqlite in the repo root

Tables follow the original design: dim_films, bridge_film_production, bridge_film_languages,
bridge_film_genres, bridge_film_directors, bridge_film_cast, availability_periods,
fact_collection_log, plus the view view_current_availability.
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect import DATA, LOG_FILE, ROOT, load_films, load_periods  # noqa: E402

SCHEMA = """
CREATE TABLE dim_films (
  film_id INTEGER PRIMARY KEY,           -- TMDB id
  imdb_id TEXT, title TEXT, original_title TEXT, title_he TEXT,
  release_year INTEGER, release_date TEXT, runtime INTEGER, original_language TEXT,
  synopsis TEXT, synopsis_he TEXT, imdb_rating REAL, imdb_votes INTEGER,
  tmdb_rating REAL, tmdb_votes INTEGER, poster_url TEXT, tmdb_url TEXT,
  metadata_updated_at TEXT
);
CREATE TABLE bridge_film_production (film_id INTEGER, country_code TEXT);
CREATE TABLE bridge_film_languages (film_id INTEGER, language_code TEXT, is_original_language INTEGER);
CREATE TABLE bridge_film_genres (film_id INTEGER, genre_name TEXT);
CREATE TABLE bridge_film_directors (film_id INTEGER, director TEXT);
CREATE TABLE bridge_film_cast (film_id INTEGER, actor TEXT, billing_order INTEGER);
CREATE TABLE availability_periods (film_id INTEGER, country_code TEXT, first_seen TEXT, last_seen TEXT, is_current INTEGER);
CREATE TABLE fact_collection_log (run_start TEXT, run_end TEXT, status TEXT, regions_ok INTEGER,
  regions_suspect TEXT, regions_failed TEXT, films_current INTEGER, added INTEGER, removed INTEGER,
  new_films INTEGER, api_calls INTEGER, message TEXT);
CREATE VIEW view_current_availability AS
  SELECT a.film_id, a.country_code, a.first_seen, f.title, f.release_year
  FROM availability_periods a JOIN dim_films f USING (film_id) WHERE a.is_current = 1;
CREATE INDEX ix_av ON availability_periods(country_code, is_current);
"""


def main():
    out = ROOT / "mubi.sqlite"
    out.unlink(missing_ok=True)
    db = sqlite3.connect(out)
    db.executescript(SCHEMA)
    for f in load_films().values():
        fid = f["id"]
        db.execute("INSERT INTO dim_films VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            fid, f.get("imdb_id"), f.get("title"), f.get("original_title"), f.get("title_he"),
            f.get("year"), f.get("release_date"), f.get("runtime"), f.get("original_language"),
            f.get("overview"), f.get("overview_he"), f.get("imdb_rating"), f.get("imdb_votes"),
            f.get("tmdb_rating"), f.get("tmdb_votes"),
            f"https://image.tmdb.org/t/p/w500{f['poster_path']}" if f.get("poster_path") else None,
            f"https://www.themoviedb.org/movie/{fid}", f.get("metadata_updated_at")))
        db.executemany("INSERT INTO bridge_film_production VALUES (?,?)", [(fid, c) for c in f.get("production_countries", [])])
        langs = list(dict.fromkeys([f.get("original_language")] + f.get("languages", [])))
        db.executemany("INSERT INTO bridge_film_languages VALUES (?,?,?)",
                       [(fid, l, int(l == f.get("original_language"))) for l in langs if l])
        db.executemany("INSERT INTO bridge_film_genres VALUES (?,?)", [(fid, g) for g in f.get("genres", [])])
        db.executemany("INSERT INTO bridge_film_directors VALUES (?,?)", [(fid, d) for d in f.get("directors", [])])
        db.executemany("INSERT INTO bridge_film_cast VALUES (?,?,?)", [(fid, a, i) for i, a in enumerate(f.get("cast", []))])
    db.executemany("INSERT INTO availability_periods VALUES (?,?,?,?,?)",
                   [(p["tmdb_id"], p["country"], p["first_seen"], p["last_seen"] or None, int(not p["last_seen"]))
                    for p in load_periods()])
    if LOG_FILE.exists():
        with LOG_FILE.open(encoding="utf-8", newline="") as fh:
            rows = list(csv.reader(fh))[1:]
        db.executemany(f"INSERT INTO fact_collection_log VALUES ({','.join('?' * 12)})", [r[:12] for r in rows])
    db.commit()
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
