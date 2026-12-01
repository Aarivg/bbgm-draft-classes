# BBGM real draft classes (2027–2030)

Builds Basketball GM draft prospects for future NBA drafts from public rankings, calibrated on BBGM's own
prospect-value curve, and layers them onto any league file — including live-updated rosters.

## Use
```
python build_prospect_csvs.py                       # data/*.txt rankings -> prospects/draft_YYYY.csv
python draftgen.py classes --season 2027 --out out/classes prospects/draft_*.csv
python draftgen.py merge   --season 2027 --out league.json.gz BASE.json.gz prospects/draft_*.csv
python validate.py league.json.gz 2027              # structural checks
python audit_draft.py some-league.json.gz           # compare each class to BBGM's value-by-pick curve
```
* `out/classes/draft-class-YYYY.json` → in BBGM: Players › Draft Scouting › Customize (any league, even mid-save).
* `merge` replaces those years' prospects in a base file, keeps the base file's best other prospects as filler
  (so every class stays 70 deep) and writes `build-report.json` listing every replacement and removal.

## Adding a year
Add a ranked list to `data/` and a block to `build_prospect_csvs.py` (or hand-write `prospects/draft_YYYY.csv`
with `class_rank,name,draft_year,pos,height_in,weight,born_year,school`). Rankings 3+ years out are shrunk toward
the class mean automatically (`CONF_BY_HORIZON` in `draftgen.py`).

## Knobs
| setting | file | default |
|---|---|---|
| HS rank → draft slot | build_prospect_csvs.py `HS_RANK_TO_INDEX` | 1.5 |
| one-board penalty | build_prospect_csvs.py `MISSING_RANK_PENALTY` | 8 |
| horizon shrink | draftgen.py `CONF_BY_HORIZON` | 1.0 / 0.85 / 0.70, then 0.60 |

Sources in `data/`: ESPN 2027 top-100 big board, Tankathon 2027 big board, 247Sports composite HS 2027 & 2028 (top 50), NGS Hoops "Future 50" HS 2029 (for the 2030 draft).

## Licensing
`bbgm_formulas.py` ports a few formulas from ZenGM's source (ovr, pot estimate, value, VALUE_BY_PICK, the
target-value adjuster). That code is © ZenGM, LLC and shared under its license, included as `LICENSE-ZENGM.md`.
Merged league files built on tonga43's roster are not committed here (that repo has no license); build them
locally or grab the CI artifact.
