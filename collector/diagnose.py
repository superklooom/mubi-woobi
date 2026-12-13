"""Diagnostics: why do our per-country MUBI counts exceed JustWatch's own pages?

Runs in GitHub Actions (needs TMDB_API_KEY). Prints a report; changes no data.
"""
import collections
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tmdb import TMDB  # noqa: E402

tmdb = TMDB(os.environ.get("TMDB_API_KEY", ""))
REGIONS = ["SK", "BG", "CZ", "TR", "DK", "US", "IL"]


def discover(region, **extra):
    ids, page, total, total_results = [], 1, 1, None
    while page <= total:
        r = tmdb.get("/discover/movie", watch_region=region, with_watch_providers="11", include_adult="false",
                     sort_by="original_title.asc", page=page, **extra)
        total, total_results = min(r["total_pages"], 500), r["total_results"]
        ids += [m["id"] for m in r["results"]]
        page += 1
    return ids, total_results


print("== providers whose name contains 'mubi'")
for p in tmdb.get("/watch/providers/movie")["results"]:
    if "mubi" in p["provider_name"].lower():
        print(f"  id={p['provider_id']} name={p['provider_name']!r} regions={len(p.get('display_priorities') or {})}")

print("\n== discover counts per region")
samples = {}
for cc in REGIONS:
    ids, tr = discover(cc)
    flat, trf = discover(cc, with_watch_monetization_types="flatrate")
    dup = len(ids) - len(set(ids))
    print(f"  {cc}: fetched={len(ids)} distinct={len(set(ids))} dup={dup} total_results={tr} | flatrate-only={len(set(flat))} (total_results={trf})")
    samples[cc] = list(set(ids))

print("\n== per-film check: is MUBI really listed for that film in that region? (/movie/{id}/watch/providers)")
random.seed(1)
for cc in ["SK", "BG", "DK"]:
    pick = random.sample(samples[cc], min(40, len(samples[cc])))
    verdict = collections.Counter()
    examples = []
    for fid in pick:
        res = (tmdb.get(f"/movie/{fid}/watch/providers") or {}).get("results", {}).get(cc, {})
        kinds = [k for k in ("flatrate", "free", "ads", "rent", "buy") if any(p["provider_id"] == 11 for p in res.get(k, []))]
        key = "+".join(kinds) if kinds else ("region missing" if not res else "MUBI not listed")
        verdict[key] += 1
        if not kinds and len(examples) < 5:
            m = tmdb.get(f"/movie/{fid}") or {}
            examples.append(f"{fid} {m.get('title')!r} ({(m.get('release_date') or '')[:4]}) providers={ {k: [p['provider_name'] for p in v] for k, v in res.items() if isinstance(v, list)} }")
    print(f"  {cc}: {dict(verdict)}")
    for e in examples:
        print(f"     e.g. {e}")

print("\n== union across all MUBI regions")
prov = [p for p in tmdb.get("/watch/providers/movie")["results"] if p["provider_id"] == 11][0]
union = set()
for cc in sorted(prov["display_priorities"]):
    ids, _ = discover(cc)
    union |= set(ids)
print(f"  regions={len(prov['display_priorities'])} union={len(union)}")
print(f"\nAPI calls: {tmdb.calls}")
