"""Structural checks on a BBGM league file (what augmentPartialPlayer/createStream expect for players)."""
import json, gzip, sys, collections, re, unicodedata
sys.path.insert(0, '.')
from bbgm_formulas import RATINGS
def nk(s):
    s=unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z]","",re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?","",s))
f=sys.argv[1]; season=int(sys.argv[2])
d=json.load(gzip.open(f,'rt',encoding='utf-8') if f.endswith('.gz') else open(f,encoding='utf-8'))
ps=d["players"]; errs=[]
pids=[p["pid"] for p in ps if "pid" in p]
if pids and len(pids)!=len(set(pids)): errs.append("duplicate pids")
if pids and len(pids)!=len(ps): errs.append(f"{len(ps)-len(pids)} players missing pid while others have one")
names=collections.defaultdict(list)
for p in ps:
    nm=p.get("name") or (p.get("firstName","")+" "+p.get("lastName","")).strip()
    for k in ("tid","ratings","draft","born","hgt"):
        if k not in p: errs.append(f"{nm}: missing {k}")
    for r in p["ratings"]:
        miss=[k for k in RATINGS if not isinstance(r.get(k),(int,float)) or not 0<=r[k]<=100]
        if miss: errs.append(f"{nm}: bad ratings {miss}")
    if p["tid"]==-2:
        if p["draft"]["year"]<season: errs.append(f"{nm}: prospect with past draft year {p['draft']['year']}")
        if p["ratings"][0].get("season",p["draft"]["year"])!=p["draft"]["year"]: errs.append(f"{nm}: ratings season != draft year")
    if p["tid"]>=-2: names[nk(nm)].append((p["tid"],p["draft"]["year"]))
dups={k:v for k,v in names.items() if len(v)>1 and any(t==-2 for t,_ in v)}
cls=collections.Counter(p["draft"]["year"] for p in ps if p["tid"]==-2)
print("players",len(ps),"| prospects by year",sorted(cls.items()))
print("active/prospect name collisions involving a prospect:",dups if dups else "none")
print("errors:",len(errs)); [print("  ",e) for e in errs[:15]]
