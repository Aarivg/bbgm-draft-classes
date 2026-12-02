"""Replays BBGM's handleUploadedDraftClass filter (src/worker/api/index.ts) on a draft-class file and reports how many
players BBGM would actually import. 0 means the upload silently becomes an all-random class."""
import json, sys
UNDRAFTED = -2
for f in sys.argv[1:]:
    d = json.load(open(f, encoding="utf-8"))
    season = None
    ga = d.get("gameAttributes")
    if isinstance(ga, list):
        ga = {x["key"]: x["value"] for x in ga}
    if ga and "season" in ga:
        season = ga["season"]
    if "startingSeason" in d:
        season = d["startingSeason"]
    ps = [p for p in d["players"] if p.get("tid") == UNDRAFTED]
    if d.get("version") is not None and d["version"] >= 33:
        flt = [p for p in ps if "draft" not in p or p["draft"].get("year") in (None, "") or p["draft"]["year"] == season]
        if not flt:
            flt = [p for p in ps if season is not None and p["draft"]["year"] == season + 1]
        ps = flt
    ages = sorted({p["draft"]["year"] - p["born"]["year"] for p in ps})  # born.year is kept when season == draft year
    print(f"{f}: BBGM would import {len(ps)}/{len(d['players'])} players | first: {ps[0]['name'] if ps else '-'} | draft ages {ages[:1]}-{ages[-1:]}")
