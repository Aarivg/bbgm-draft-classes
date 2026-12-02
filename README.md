# BBGM real draft classes (2027–2030)

## ⬇️ Download
**[Download all four classes (zip)](https://github.com/AarivG/bbgm-draft-classes/raw/main/downloads/bbgm-draft-classes-2027-2030.zip)**: one click, then unzip.
The class files include player photo URLs where verified images are available. Basketball GM loads the photos from those URLs; the image files are not embedded in the zip.

Or grab one year (open the link, then click the **Download raw file** button, top right of the file view):
[2027](https://github.com/AarivG/bbgm-draft-classes/blob/main/downloads/draft-class-2027.json) ·
[2028](https://github.com/AarivG/bbgm-draft-classes/blob/main/downloads/draft-class-2028.json) ·
[2029](https://github.com/AarivG/bbgm-draft-classes/blob/main/downloads/draft-class-2029.json) ·
[2030](https://github.com/AarivG/bbgm-draft-classes/blob/main/downloads/draft-class-2030.json)

**Add a class to a league you're already playing** (works with tonga43's daily roster, the official Real Players league, anything):
1. In your league, open **Players › Draft Scouting**.
2. Click **Customize** next to the year, then upload that year's `draft-class-YYYY.json`.
3. Repeat for each year you want.

Uploading replaces every prospect in that year's class. If the file has fewer than 70 players (2028–2030 have
50–53), BBGM tops the class up with random players. A class can only be replaced before that year's draft;
if 2030 isn't on the Draft Scouting page yet, upload it after your league rolls into the next season.

Files are rebuilt every Monday from the ranking lists in `data/`.

---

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

## Headshots
Fill in `img_url` in `data/headshots.csv` (college and international prospects are pre-listed) with a direct image
link, e.g. from the player's school roster page or ESPN profile. The next build writes it to the player's `imgURL`, which
BBGM shows as the player photo; blank rows keep BBGM's generated face. Matching is by name, so links survive
every weekly rebuild.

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
