"""Build Basketball GM draft prospects from ranked CSVs and (optionally) merge them into any league file.

    python draftgen.py classes  --season 2027 prospects/draft_*.csv --out out/
        -> out/draft-class-2027.json, ... one file per year. Import in BBGM via
           Players > Draft Scouting > Customize (works on any league, including mid-save).

    python draftgen.py merge base.json.gz --season 2027 prospects/draft_*.csv --out league.json.gz
        -> base league file with those draft classes replaced/extended (one-click "league file URL").

How ratings are set (mirrors BBGM's own setDraftProspectRatings.ts so real names sit on the same curve as the
random prospects BBGM generates to fill each class):
  1. hgt from real height (BBGM's heightToRating), a position archetype profile (BBGM genRatings means x
     typeFactors), and a small deterministic per-player jitter so prospects aren't clones.
  2. Target "value" (BBGM's valueCombineOvrPot of ovr + pot at draft age) from the prospect's slot in his class,
     via BBGM's VALUE_BY_PICK curve.
  3. Rankings further out are noisier, so the target is shrunk toward the class mean by horizon:
     conf = 1.0 this year, 0.85 next year, 0.7 in two years, 0.6 beyond.
  4. Every non-hgt rating is shifted together until value hits the target (BBGM's adjustRatingsToTargetValue).
Ratings are stored at season = draft year, the convention BBGM itself uses for undrafted players (league
format version >= 33), so they develop exactly like BBGM-native prospects until they're drafted.
"""
import argparse, csv, gzip, hashlib, json, random, re, statistics, sys, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bbgm_formulas import RATINGS, ovr, value, height_to_rating, adjust_to_target_value, target_value_from_index, \
    VALUE_BY_PICK

CLASS_SIZE = 70                                   # BBGM: round(2 rounds * 30 teams * 7/6)
CONF_BY_HORIZON = {0: 1.0, 1: 0.85, 2: 0.70}
CONF_FAR = 0.60
FILLER_MAX_SLOT = 10                              # fillers must value below the #11 slot
CLASS_MEAN_VALUE = statistics.mean(VALUE_BY_PICK)  # ~50.4

# BBGM genRatings.basketball.ts: base means and archetype multipliers
BASE = dict(stre=37, spd=40, jmp=40, endu=17, ins=27, dnk=27, ft=32, fg=32, tp=32, oiq=22, diq=22, drb=37, pss=37, reb=37)
TYPE = {
    "point": dict(jmp=1.65, spd=1.65, drb=1.5, pss=1.5, ft=1.4, fg=1.4, tp=1.4, oiq=1.2, endu=1.4),
    "wing": dict(drb=1.2, dnk=1.5, jmp=1.4, spd=1.4, ft=1.2, fg=1.2, tp=1.2),
    "big": dict(stre=1.2, ins=1.6, dnk=1.5, reb=1.4, ft=0.8, fg=0.8, tp=0.8, diq=1.2),
}
GROUPS = {"ath": {"stre", "spd", "jmp", "endu", "dnk"}, "sho": {"ft", "fg", "tp"}, "ski": {"oiq", "diq", "drb", "pss", "reb"}}
DEFAULT_HEIGHT = {"PG": 75, "G": 76, "SG": 77, "GF": 78, "SF": 79, "F": 80, "PF": 81, "FC": 82, "C": 84}


def norm_key(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s))


def archetype(pos, height):
    if pos in ("PG", "G") or (height <= 75 and pos not in ("PF", "C", "FC")):
        return "point"
    if pos in ("C", "FC") or height >= 82 or (pos == "PF" and height >= 80):
        return "big"
    return "wing"


def base_ratings(name, pos, height):
    rng = random.Random(int(hashlib.sha1(name.encode()).hexdigest()[:8], 16))   # deterministic per player
    typ = archetype(pos, height)
    gf = {g: max(0.75, min(1.25, rng.gauss(1, 0.12))) for g in GROUPS}
    r = {}
    for k, v in BASE.items():
        g = next((g for g, s in GROUPS.items() if k in s), None)
        r[k] = max(0, min(100, round(v * TYPE[typ].get(k, 1) * (gf[g] if g else 1) + rng.gauss(0, 3))))
    r["hgt"] = height_to_rating(height)
    return r, typ


HEADSHOTS_CSV = Path(__file__).parent / "data" / "headshots.csv"


def load_headshots():
    """data/headshots.csv: name,draft_year,school,img_url. Blank img_url -> BBGM's generated face."""
    if not HEADSHOTS_CSV.exists():
        return {}
    with open(HEADSHOTS_CSV, encoding="utf-8") as fh:
        return {norm_key(r["name"]): r["img_url"].strip() for r in csv.DictReader(fh) if r.get("img_url", "").strip()}


def make_player(row, season, headshots=None):
    dy = int(row["draft_year"])
    pos = row["pos"] or "F"
    h_est = not row["height_in"]
    height = int(float(row["height_in"])) if not h_est else DEFAULT_HEIGHT.get(pos, 79)
    born = int(row["born_year"]) if row["born_year"] else dy - 20
    idx = int(row["class_rank"]) - 1
    horizon = dy - season
    conf = CONF_BY_HORIZON.get(horizon, CONF_FAR)
    target = CLASS_MEAN_VALUE + (target_value_from_index(idx) - CLASS_MEAN_VALUE) * conf
    r0, typ = base_ratings(row["name"], pos, height)
    age = dy - born
    r = adjust_to_target_value(r0, age, target)
    # Fine-tune one rating at a time (coarse step above moves all 14 at once, ~0.9 value per step)
    for _ in range(20):
        diff = target - value(r, age)
        best = None
        for k in ("oiq", "diq", "spd", "drb", "pss", "tp", "endu"):
            for d in (1, -1):
                t = dict(r); t[k] = max(0, min(100, t[k] + d))
                nd = abs(target - value(t, age))
                if nd < abs(diff) - 1e-9 and (best is None or nd < best[0]):
                    best = (nd, t)
        if not best:
            break
        r = best[1]
    weight = int(row["weight"]) if row.get("weight") else round(2.9 * height - 30)
    p = {
        "name": row["name"], "tid": -2, "pos": pos, "hgt": height, "weight": weight,
        "born": {"year": born, "loc": ""}, "college": row.get("school", ""),
        "draft": {"year": dy, "round": 0, "pick": 0, "tid": -1, "originalTid": -1},
        "ratings": [{"season": dy, **{k: r[k] for k in RATINGS}}],
        "injury": {"type": "Healthy", "gamesRemaining": 0},
    }
    img = (headshots or {}).get(norm_key(row["name"]))
    if img:
        p["imgURL"] = img
    meta = dict(name=row["name"], year=dy, rank=idx + 1, archetype=typ, age=age, target=round(target, 1),
                value=round(value(r, age), 1), ovr=ovr(r), height_estimated=h_est,
                rank_estimated=row.get("rank_estimated") == "1", sources=row.get("sources", ""))
    return p, meta


def load_rows(paths):
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            rows += list(csv.DictReader(fh))
    return rows


def build(paths, season):
    players, metas = [], []
    headshots = load_headshots()
    for row in load_rows(paths):
        if int(row["draft_year"]) < season:
            continue
        if int(row["class_rank"]) > CLASS_SIZE:      # beyond class size BBGM would leave them undrafted anyway
            continue
        p, m = make_player(row, season, headshots)
        players.append(p); metas.append(m)
    return players, metas


def open_any(path, mode="rt"):
    return gzip.open(path, mode, encoding="utf-8") if str(path).endswith(".gz") else open(path, mode, encoding="utf-8-sig" if "r" in mode else "utf-8")


def merge(base_path, players, out_path, season):
    with open_any(base_path) as fh:
        league = json.load(fh)
    new_years = {p["draft"]["year"] for p in players}
    new_keys = {norm_key(p["name"]) for p in players}
    report = {"replaced_same_name": [], "kept_base_fillers": {}, "removed_base_prospects": {}}
    kept, removed = [], {}
    by_year_base = {}
    for p in league["players"]:
        nm = p.get("name") or f'{p.get("firstName", "")} {p.get("lastName", "")}'.strip()
        if p["tid"] == -2 and norm_key(nm) in new_keys:
            report["replaced_same_name"].append(f'{nm} ({p["draft"]["year"]})')     # avoid duplicates
            continue
        if p["tid"] == -2 and p["draft"]["year"] in new_years:
            by_year_base.setdefault(p["draft"]["year"], []).append(p)
            continue
        kept.append(p)
    # Keep the base file's best remaining prospects as filler so each class stays a full class
    for y in sorted(new_years):
        ours = sum(1 for p in players if p["draft"]["year"] == y)
        base = by_year_base.get(y, [])
        val = lambda p: value(p["ratings"][-1], y - p["born"]["year"])
        base.sort(key=val, reverse=True)
        # Base-file fillers may not crash a real board's top 10 (e.g. a random 58-ovr high schooler at #1).
        conf = CONF_BY_HORIZON.get(y - season, CONF_FAR)
        cap = CLASS_MEAN_VALUE + (target_value_from_index(FILLER_MAX_SLOT) - CLASS_MEAN_VALUE) * conf
        too_good = [p for p in base if val(p) > cap]
        base = [p for p in base if val(p) <= cap]
        report.setdefault("dropped_fillers_above_board", {})[y] = [
            (p.get("name") or f'{p.get("firstName", "")} {p.get("lastName", "")}'.strip(), round(val(p), 1)) for p in too_good]
        n_fill = max(0, CLASS_SIZE - ours)
        kept += base[:n_fill]
        report["kept_base_fillers"][y] = len(base[:n_fill])
        report["removed_base_prospects"][y] = [p.get("name") or f'{p.get("firstName", "")} {p.get("lastName", "")}'.strip()
                                               for p in base[n_fill:]]
    has_pid = any("pid" in p for p in league["players"])
    if has_pid:
        nxt = max(p.get("pid", -1) for p in league["players"]) + 1
        for i, p in enumerate(players):
            p["pid"] = nxt + i
    league["players"] = kept + players
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open_any(out_path, "wt") as fh:
        json.dump(league, fh, ensure_ascii=False, separators=(",", ":"))
    return league, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["classes", "merge"])
    ap.add_argument("inputs", nargs="+", help="[base league file for merge] then prospect CSVs")
    ap.add_argument("--season", type=int, required=True, help="current BBGM season (2027 = 2026-27)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "merge":
        base, csvs = a.inputs[0], a.inputs[1:]
    else:
        base, csvs = None, a.inputs
    players, metas = build(csvs, a.season)
    out = Path(a.out)
    if a.cmd == "classes":
        out.mkdir(parents=True, exist_ok=True)
        for y in sorted({p["draft"]["year"] for p in players}):
            cls = [p for p in players if p["draft"]["year"] == y]
            with open(out / f"draft-class-{y}.json", "w", encoding="utf-8") as fh:
                json.dump({"version": 67, "startingSeason": y, "players": cls}, fh, ensure_ascii=False, indent=1)
            print(f"wrote {out / f'draft-class-{y}.json'} ({len(cls)} players)")
        report = None
    else:
        _, report = merge(base, players, out, a.season)
        print(f"wrote {out}")
    rep = out.parent / "build-report.json" if a.cmd == "merge" else out / "build-report.json"
    with open(rep, "w", encoding="utf-8") as fh:
        json.dump({"prospects": metas, "merge": report}, fh, ensure_ascii=False, indent=1)
    print(f"wrote {rep}")


if __name__ == "__main__":
    main()
