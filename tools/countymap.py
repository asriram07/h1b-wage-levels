"""Match OFLC Geography.csv counties to us-atlas county FIPS ids.

Used by build.py to write data/counties.json: {fips: area id}.
"""
import json, re, unicodedata

ST = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
      "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
      "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
      "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
      "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
      "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY", "60": "AS", "66": "GU", "69": "MP",
      "72": "PR", "78": "VI"}

# The atlas still has Connecticut's 8 old counties; OFLC uses the 9 planning regions.
# Each old county goes to the planning region holding most of its people.
CT = {"09001": "western connecticut planning region", "09003": "capitol planning region",
      "09005": "northwest hills planning region", "09007": "lower connecticut river valley planning region",
      "09009": "south central connecticut planning region", "09011": "southeastern connecticut planning region",
      "09013": "capitol planning region", "09015": "northeastern connecticut planning region",
      # Valdez-Cordova split in 2019; both halves are in the same OFLC area
      "02261": "chugach census area"}

SUFFIX = re.compile(r"\s+(county|parish|borough|census area|municipality|city and borough|municipio|city)$")


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()
    s = s.replace("saint ", "st. ").replace("ste. ", "ste ")
    return re.sub(r"[^a-z0-9. ]", "", s)


def key(name):
    """(normalized base name, is independent city) for an OFLC county name."""
    n = norm(name)
    city = n.endswith(" city") and not n.endswith("county")
    return SUFFIX.sub("", n), city


def match(geo_rows, atlas_path):
    """geo_rows: iterable of (area, state abbr, county name). Returns ({fips: area}, unmatched list)."""
    atlas = json.load(open(atlas_path))
    lookup = {}
    for g in geo_rows:
        area, st, name = g
        lookup.setdefault((st, *key(name)), area)
        lookup.setdefault((st, norm(name), None), area)
    out, miss = {}, []
    for geom in atlas["objects"]["counties"]["geometries"]:
        fips, name = geom["id"], geom["properties"]["name"]
        st = ST.get(fips[:2])
        if not st:
            continue
        # independent cities have county codes of 510 and up (VA, MD, MO, NV)
        city = int(fips[2:]) >= 510 and st in ("VA", "MD", "MO", "NV")
        n = norm(name)
        area = (lookup.get((st, CT[fips], None)) if fips in CT else None) \
            or lookup.get((st, n, city)) or lookup.get((st, n, not city)) or lookup.get((st, n, None))
        if area:
            out[fips] = area
        else:
            miss.append(f"{fips} {name}, {st}")
    return out, miss
