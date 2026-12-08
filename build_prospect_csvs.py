"""Turn raw ranking lists (data/*.txt) into one ordered CSV per draft year (prospects/draft_YYYY.csv).

Rules (all tunable at the top of the file):
  * 2027: consensus of ESPN top-100 + Tankathon big board. Consensus rank = mean of the ranks a player has;
    a player on only one board gets a penalty (MISSING_RANK_PENALTY) so one outlier list can't vault him.
  * HS class Y -> draft Y+1 (one-and-done), as long as he turns 19 during that calendar year (NBA age rule).
  * HS players are interleaved with college/international players by an expected draft slot:
        expected_index = HS_RANK_TO_INDEX * (hs_rank - 1)
    i.e. HS #1 projects ~pick 1, HS #10 ~pick 14, HS #40 ~ early 2nd round.
  * Players a board flags as ineligible until a later year (Tankathon's "2028" rows) move to that year.
"""
import csv, re, unicodedata
from pathlib import Path

HERE = Path(__file__).parent
DATA, OUT = HERE / "data", HERE / "prospects"
CURRENT_SEASON_END = 2027          # BBGM season label for 2026-27
MISSING_RANK_PENALTY = 8
HS_RANK_TO_INDEX = 1.5

# Same person, different spelling across sources -> canonical key
ALIASES = {"jojotugler": "josephtugler", "neoklisavdalas": "neoavdalas", "kaydenmingo": "dylanmingo"}
DISPLAY_OVERRIDES = {"josephtugler": "Joseph Tugler"}


def key(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s)
    s = re.sub(r"[^a-z]", "", s)
    return ALIASES.get(s, s)


def inches(h):
    h = h.strip().replace('"', "")
    if not h:
        return None
    m = re.match(r"(\d+)['\-](\d+(?:\.\d+)?)", h)
    return round(int(m.group(1)) * 12 + float(m.group(2))) if m else round(float(h))


POS_MAP = {"PG": "PG", "SG": "SG", "SF": "SF", "PF": "PF", "C": "C", "CG": "G", "G": "G", "F": "F",
           "SG/PG": "G", "PG/SG": "G", "SG/SF": "GF", "SF/PG": "GF", "SF/SG": "GF", "SF/PF": "F",
           "PF/SF": "F", "PF/C": "FC", "C/PF": "FC"}
CLASS_AGE = {"Freshman": 19, "Sophomore": 20, "Junior": 21, "Senior": 22, "International": 19}


def read(fn):
    return [l.rstrip("\n").split("|") for l in open(DATA / fn, encoding="utf-8") if l.strip()]


def build():
    years = {}

    # ---- 2027 consensus
    players = {}
    for i, (name, pos, school, hgt, age) in enumerate(read("espn_2027.txt"), 1):
        p = players.setdefault(key(name), {"name": name})
        p.update(espn=i, pos=POS_MAP.get(pos, pos), school=school,
                 born=round(2026.9 - float(age)) if age else None)
        if hgt:
            p["height_in"] = int(hgt)
    for rank, name, pos, school, hgt, wt, cls in read("tankathon_2027.txt"):
        p = players.setdefault(key(name), {"name": name})
        p.update(tank=int(rank), pos=POS_MAP.get(pos, pos), height_in=inches(hgt), weight=int(wt))
        p.setdefault("school", school)
        if not p.get("born"):
            p["born"] = 2027 - CLASS_AGE.get(cls, 20)
        p["name"] = name  # Tankathon spelling keeps diacritics
    rows = []
    for k, p in players.items():
        ranks = [r for r in (p.get("espn"), p.get("tank")) if r]
        score = sum(ranks) / len(ranks) + (MISSING_RANK_PENALTY if len(ranks) == 1 else 0)
        rows.append(dict(name=DISPLAY_OVERRIDES.get(k, p["name"]), draft_year=2027, order_score=score,
                         sources=";".join(f"{s}#{p[s]}" for s in ("espn", "tank") if p.get(s)),
                         pos=p.get("pos", ""), height_in=p.get("height_in") or "", weight=p.get("weight") or "",
                         born_year=p.get("born") or "", school=p.get("school", ""), rank_estimated=0))
    years[2027] = rows

    # ---- Later years from HS composite rankings (class Y -> draft Y+1)
    for fn, hs_class in (("hs2027_247.txt", 2027), ("hs2028_247.txt", 2028), ("hs2029_ngs.txt", 2029)):
        dy = hs_class + 1
        for rank, name, pos, hgt, wt, school in read(fn):
            born = hs_class - 18          # typical HS senior age; 247 does not publish birthdates
            if dy - born < 19:            # NBA age rule: must turn 19 in the draft's calendar year
                dy_eff = born + 19
            else:
                dy_eff = dy
            years.setdefault(dy_eff, []).append(dict(
                name=name, draft_year=dy_eff, order_score=1 + HS_RANK_TO_INDEX * (int(rank) - 1),
                sources=f"{fn.split('_')[1].split('.')[0]}_hs{hs_class}#{rank}", pos=POS_MAP.get(pos, pos),
                height_in=inches(hgt), weight=int(wt) if wt else "", born_year=born, school=school, rank_estimated=0))

    # Tankathon lists these as freshmen who are not draft-eligible until 2028 (age rule). They were top
    # HS-2027-class players before reclassifying; slot estimated -> flagged rank_estimated=1.
    for name, pos, hgt, wt, school, est in (("Marcus Spears Jr.", "PF", "6'10\"", 210, "Texas", 1),
                                            ("Joaquim Boumtje-Boumtje", "C", "6'11\"", 225, "Duke", 12),
                                            ("Nikola Kusturica", "GF", "6'8\"", 180, "UCLA", 15)):
        years[2028].append(dict(name=name, draft_year=2028, order_score=est, sources="tankathon_2028_watch",
                                pos=pos, height_in=inches(hgt), weight=wt, born_year=2009, school=school,
                                rank_estimated=1))

    # Featured Virginia players requested for the downloadable classes. The 2027 export includes only
    # the first 70 prospects, so Sam Lewis needs an estimated slot to appear alongside Johann Grünloh.
    for row in years[2027]:
        if key(row["name"]) == key("Sam Lewis"):
            row.update(order_score=62, sources=row["sources"] + ";uva_featured", rank_estimated=1)
            break
    else:
        raise ValueError("Sam Lewis is missing from the 2027 source boards")
    for year, name, pos, height, weight, born, score in (
        (2027, "Chance Mallory", "PG", 70, 170, 2007, 61),
        (2029, "Silas Barksdale", "PF", 81, 232, 2007, 76),
        (2030, "Favour Ibe", "C", 85, 248, 2006, 76),
    ):
        years[year].append(dict(name=name, draft_year=year, order_score=score,
                                sources="uva_roster_feature", pos=pos, height_in=height, weight=weight,
                                born_year=born, school="Virginia", rank_estimated=1))

    OUT.mkdir(exist_ok=True)
    for y, rows in sorted(years.items()):
        seen, uniq = set(), []
        for r in sorted(rows, key=lambda r: r["order_score"]):
            if key(r["name"]) not in seen:
                seen.add(key(r["name"])); uniq.append(r)
        for i, r in enumerate(uniq, 1):
            r["class_rank"] = i
        cols = ["class_rank", "name", "draft_year", "pos", "height_in", "weight", "born_year", "school",
                "sources", "order_score", "rank_estimated"]
        with open(OUT / f"draft_{y}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader(); w.writerows(uniq)
        print(f"draft_{y}.csv: {len(uniq)} prospects")


if __name__ == "__main__":
    build()
