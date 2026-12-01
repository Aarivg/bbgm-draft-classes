import json, gzip, sys, statistics
sys.path.insert(0, '.')
from bbgm_formulas import *
def load(f):
    op = gzip.open if f.endswith('.gz') else open
    with op(f,'rt',encoding='utf-8-sig') as fh: return json.load(fh)
for f in sys.argv[1:]:
    d = load(f); print("==", f.split('/')[-2])
    for y in sorted({p["draft"]["year"] for p in d["players"] if p["tid"]==-2}):
        vals=[]
        for p in d["players"]:
            if p["tid"]!=-2 or p["draft"]["year"]!=y: continue
            r = p["ratings"][-1]; age = y - p["born"]["year"]   # value at draft time
            vals.append((value(r, age), ovr(r), p.get("name") or p.get("firstName","")+" "+p.get("lastName",""), age, r.get("season")))
        vals.sort(reverse=True)
        tgt = [target_value_from_index(i) for i in range(len(vals))]
        gaps = [v[0]-t for v,t in zip(vals[:30], tgt[:30])]
        print(f" {y}: n={len(vals)} rating-season={vals[0][4]} | #1 {vals[0][2]} val {vals[0][0]:.1f} (BBGM avg #1 {VALUE_BY_PICK[0]}) | "
              f"#15 val {vals[14][0]:.1f} (avg {VALUE_BY_PICK[14]}) | #30 val {vals[29][0]:.1f} (avg {VALUE_BY_PICK[29]}) | mean gap top30 {statistics.mean(gaps):+.1f}")
