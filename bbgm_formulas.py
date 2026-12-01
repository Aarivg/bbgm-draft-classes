"""Python ports of Basketball GM formulas (from zengm-games/zengm, src/worker/core/player/* and realRosters/setDraftProspectRatings.ts).

This file contains portions of ZenGM source code, (C) ZenGM, LLC, shared under the ZenGM license (see LICENSE-ZENGM.md)."""
RATINGS = ["hgt","stre","spd","jmp","endu","ins","dnk","ft","fg","tp","oiq","diq","drb","pss","reb"]

def ovr(r):
    x = (0.159*(r["hgt"]-47.5) + 0.0777*(r["stre"]-50.2) + 0.123*(r["spd"]-50.8) + 0.051*(r["jmp"]-48.7)
         + 0.0632*(r["endu"]-39.9) + 0.0126*(r["ins"]-42.4) + 0.0286*(r["dnk"]-49.5) + 0.0202*(r["ft"]-47.0)
         + 0.0726*(r["tp"]-47.1) + 0.133*(r["oiq"]-46.8) + 0.159*(r["diq"]-46.7) + 0.059*(r["drb"]-54.8)
         + 0.062*(r["pss"]-51.3) + 0.01*(r["fg"]-47.0) + 0.01*(r["reb"]-51.4) + 48.5)
    if x >= 68: f = 8
    elif x >= 50: f = 4 + (x-50)*(4/18)
    elif x >= 42: f = -5 + (x-42)*(9/8)
    elif x >= 31: f = -5 - (42-x)*(5/11)
    else: f = -10
    # JS Math.round rounds .5 up
    import math
    return max(0, min(100, math.floor(x + f + 0.5)))

def pot_no_noise(o, age):
    if age >= 29: return o
    return 72.31428908571982 - 2.33062761*age + 0.83308748*o

def value_combine(cur, pot, age):
    table = [(19,.7),(20,.65),(21,.6),(22,.6),(23,.55),(24,.45),(25,.3),(26,.15),(27,.025)]
    for a,w in table:
        if age <= a: return w*pot + (1-w)*cur
    for a,m in [(28,.95),(29,.94),(30,.93),(33,.92),(38,.91)]:
        if age <= a: return m*cur
    return .9*cur

def value(r, age):
    o = ovr(r); return value_combine(o, pot_no_noise(o, age), age)

def height_to_rating(inches):
    return max(0, min(100, round(100*(inches-66)/(93-66))))

def limit(x): return max(0, min(100, int(round(x))))

# BBGM's own target value curve for a 30-team draft (setDraftProspectRatings.ts)
VALUE_BY_PICK = [64.3,61.7,60.1,58.9,58.1,57.3,56.7,56.1,55.5,55.1,54.7,54.3,53.9,53.5,53.2,52.9,52.6,52.3,52,51.7,
 51.5,51.2,51,50.7,50.5,50.3,50,49.8,49.6,49.3,49.1,48.9,48.6,48.4,48.2,48,47.8,47.5,47.3,47.1,46.8,46.6,46.3,46.1,
 45.8,45.5,45.2,44.9,44.6,44.2,43.9,43.5,43.1,42.6,42.2,41.7,41.2,40.7,40.2,39.6]
VALUE_UNDRAFTED = 36.6
def target_value_from_index(i):
    if i >= len(VALUE_BY_PICK): return VALUE_UNDRAFTED
    lo = int(i); rem = i - lo
    hi = VALUE_BY_PICK[lo+1] if lo+1 < len(VALUE_BY_PICK) else VALUE_UNDRAFTED
    return (1-rem)*VALUE_BY_PICK[lo] + rem*hi

def adjust_to_target_value(r, age, target):
    """Port of adjustRatingsToTargetValue: shift every non-hgt rating by 1 until value crosses target."""
    r = dict(r); diff = target - value(r, age); d = 1 if diff > 0 else -1
    if diff == 0: return r
    while True:
        prev = dict(r); prevdiff = diff; changed = False
        for k in RATINGS:
            if k == "hgt": continue
            n = max(0, min(100, r[k] + d))
            if n != r[k]: r[k] = n; changed = True
        if not changed: return r
        diff = target - value(r, age)
        if (diff <= 0 and d > 0) or (diff >= 0 and d < 0):
            return prev if abs(prevdiff) < abs(diff) else r
