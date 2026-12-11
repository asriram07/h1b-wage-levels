"""Build the site's data files from the OFLC 2026-27 export and BLS OEWS May 2025.

Usage: python -I tools/build.py <OFLC_Wages_2026-27 dir> <oesm25ma dir> <out dir, e.g. docs> <us-atlas counties-10m.json>

New levels (DOL final rule, effective 2027-02-09):
  Level I  = 34th percentile, Level IV = 88th percentile,
  Levels II and III split the gap between I and IV into thirds.
Percentiles come from the area's BLS 25/50/75/90 percentiles by straight-line
interpolation. Where BLS has no local figure (OFLC used state or national data,
or the value is top-coded), a model calibrated on the areas that do have it is used:
  p34 = 0.988 * current Level II
  p88 = 1.023 * (current IV + (current IV - current III) * 21/17)
All money is annual US dollars (hourly x 2080).
"""
import json, os, shutil, sys
import pandas as pd

oflc, bls, out, atlas = sys.argv[1:5]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from countymap import match
num = lambda s: pd.to_numeric(s, errors="coerce")

alc = pd.read_csv(os.path.join(oflc, "ALC_Export.csv"), dtype=str)
geo = pd.read_csv(os.path.join(oflc, "Geography.csv"), dtype=str)
occ = pd.read_csv(os.path.join(oflc, "oes_soc_occs.csv"), dtype=str)

frames = [pd.read_excel(os.path.join(bls, f), dtype=str) for f in ("MSA_M2025_dl.xlsx", "BOS_M2025_dl.xlsx")]
b = pd.concat(frames)
b = b[b.O_GROUP == "detailed"].copy()
b["Area"] = b.AREA.astype(int).astype(str)
cols = ["PCT10", "PCT25", "MEDIAN", "PCT75", "PCT90"]
for c in cols:
    a, h = num(b["A_" + c]), num(b["H_" + c]) * 2080
    b[c] = a.fillna(h)
b["EMP"] = num(b.TOT_EMP)
b = b[["Area", "OCC_CODE", "EMP"] + cols].drop_duplicates(["Area", "OCC_CODE"])

m = alc.merge(b, left_on=["Area", "SocCode"], right_on=["Area", "OCC_CODE"], how="left")
annual = m.Label == "Annual Wage"
mult = annual.map({True: 1, False: 2080})
for i in range(1, 5):
    m[f"c{i}"] = num(m[f"Level{i}"]) * mult
m["avg"] = num(m.Average) * mult

local = m.GeoLvl == "1"
p34b = m.PCT25 + (m.MEDIAN - m.PCT25) * 9 / 25
p88b = m.PCT75 + (m.PCT90 - m.PCT75) * 13 / 15
p34m = 0.988 * m.c2
p88m = 1.023 * (m.c4 + (m.c4 - m.c3) * 21 / 17)
use34 = local & p34b.notna()
use88 = local & p88b.notna()
m["n1"] = p34b.where(use34, p34m)
m["n4"] = p88b.where(use88, p88m)
m["n2"] = m.n1 + (m.n4 - m.n1) / 3
m["n3"] = m.n1 + (m.n4 - m.n1) * 2 / 3
# flags: 1 = Level I from BLS, 2 = Level IV from BLS, 4 = annual-paid job,
#        8 = high wage (no levels), 16 = no leveled wage; GeoLvl kept separately
m["flag"] = use34.astype(int) + use88.astype(int) * 2 + annual.astype(int) * 4 \
    + (m.Label == "High Wage").astype(int) * 8 + (m.Label == "No Leveled Wage").astype(int) * 16

def ints(row, names):
    return [None if pd.isna(row[n]) else int(round(row[n])) for n in names]

socs = sorted(m.SocCode.unique())
titles = dict(zip(occ.soccode, occ.Title))
soc_i = {s: i for i, s in enumerate(socs)}

g = geo.groupby("Area").agg(name=("AreaName", "first"), st=("StateAb", "first"),
                             counties=("CountyTownName", lambda x: sorted(set(x))))
areas = sorted(set(m.Area) & set(g.index), key=lambda a: (g.loc[a, "st"], g.loc[a, "name"]))
area_i = {a: i for i, a in enumerate(areas)}

os.makedirs(os.path.join(out, "data", "a"), exist_ok=True)
json.dump({
    "ab": 6, "ob": 9,
    "areas": [[a, g.loc[a, "name"], g.loc[a, "st"], g.loc[a, "counties"]] for a in areas],
    "occs": [[s, titles.get(s, s)] for s in socs],
}, open(os.path.join(out, "data", "index.json"), "w"), separators=(",", ":"))

lv = ["c1", "c2", "c3", "c4", "n1", "n2", "n3", "n4"]
m = m[m.Area.isin(area_i)]
# Bundle several areas (or jobs) per file to keep the file count low:
# data/a/<i // AB>.json holds {area id: rows}.
AB = 6
abund = {}
for a, grp in m.groupby("Area"):
    abund.setdefault(area_i[a] // AB, {})[a] = [
        [soc_i[r.SocCode], int(r.GeoLvl), r.flag] + ints(r, lv + ["avg"] + cols + ["EMP"]) for _, r in grp.iterrows()]
# For the map: data/o/<soc>.json is one entry per area (index order): [c1..c4, n1..n4] or null.
os.makedirs(os.path.join(out, "data", "o"), exist_ok=True)
for s, grp in m.groupby("SocCode"):
    v = [None] * len(areas)
    for _, r in grp.iterrows():
        if r.flag & 24 or pd.isna(r.c1):
            continue
        v[area_i[r.Area]] = ints(r, lv)
    json.dump(v, open(os.path.join(out, "data", "o", f"{s}.json"), "w"), separators=(",", ":"))
fips, miss = match(geo[["Area", "StateAb", "CountyTownName"]].itertuples(index=False), atlas)
json.dump({f: area_i[a] for f, a in fips.items() if a in area_i},
          open(os.path.join(out, "data", "counties.json"), "w"), separators=(",", ":"))
shutil.copy(atlas, os.path.join(out, "data", "counties-10m.json"))
print("counties matched", len(fips), "unmatched", miss)
for d, bund in (("a", abund),):
    for k, v in bund.items():
        json.dump(v, open(os.path.join(out, "data", d, f"{k}.json"), "w"), separators=(",", ":"))
print("areas", len(areas), "occs", len(socs), "rows", len(m))
print("Level I from BLS:", int(use34.sum()), " Level IV from BLS:", int(use88.sum()))
chk = m[(m.Area == "41940") & (m.SocCode == "15-1252")][lv]
print(chk.round(0).to_string())
