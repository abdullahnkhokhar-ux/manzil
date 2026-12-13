"""Builds backend/cities.json, the list of real cities Manzil uses for GPS matching, pickers and distances.
Run once (or again to refresh):  pip install geonamescache && python backend/build_cities.py
The output file is committed, so the app itself does not need geonamescache."""
import json, unicodedata
from pathlib import Path

OUT = Path(__file__).resolve().parent / "cities.json"
WORLD_MIN_POP = 250_000      # every country keeps its capital and cities above this size
PAKISTAN_MIN_POP = 25_000    # Pakistan is the home market, so it gets small towns too

# Tourist towns that matter to Pakistani travellers and are small or missing in the population list
PK_EXTRA = [
    ("Naran", 34.90, 73.65), ("Nathia Gali", 34.07, 73.38), ("Kalam", 35.49, 72.58), ("Fairy Meadows", 35.39, 74.58),
    ("Ziarat", 30.38, 67.73), ("Shogran", 34.63, 73.47), ("Karimabad (Hunza)", 36.32, 74.66), ("Passu", 36.46, 74.89),
    ("Khaplu", 35.16, 76.33), ("Astore", 35.34, 74.86), ("Chitral", 35.85, 71.79), ("Sharda", 34.79, 74.21),
    ("Rawalakot", 33.86, 73.76), ("Bagh", 33.98, 73.78), ("Kotli", 33.52, 73.90), ("Muzaffarabad", 34.37, 73.47),
    ("Mirpur", 33.15, 73.75), ("Gilgit", 35.92, 74.31), ("Skardu", 35.30, 75.63), ("Murree", 33.91, 73.39),
    ("Swat (Mingora)", 34.78, 72.36), ("Gwadar", 25.12, 62.33), ("Taxila", 33.75, 72.83), ("Chakwal", 32.93, 72.86),
]


def norm(n):
    return "".join(ch for ch in unicodedata.normalize("NFKD", n.lower()) if not unicodedata.combining(ch)).split(" (")[0]


def hav(a, b):
    from math import radians, sin, cos, asin, sqrt
    la1, lo1, la2, lo2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 12742 * asin(sqrt(h))


def main():
    import geonamescache
    gc = geonamescache.GeonamesCache()
    countries = gc.get_countries()
    name_of = {k: v["name"] for k, v in countries.items()}
    capitals = {(k, v["capital"].lower()) for k, v in countries.items() if v.get("capital")}
    rows = []
    for c in gc.get_cities().values():
        cc, pop = c["countrycode"], c["population"]
        cap = (cc, c["name"].lower()) in capitals
        if cc == "PK":
            keep = pop >= PAKISTAN_MIN_POP or cap
        else:
            keep = pop >= WORLD_MIN_POP or cap
        if keep and cc in name_of:
            rows.append(dict(name=c["name"], country=name_of[cc], lat=round(c["latitude"], 4), lng=round(c["longitude"], 4), pop=int(pop)))
    # curated Pakistani tourist towns; skip when a city with the same name is already within 40 km
    for n, la, lo in PK_EXTRA:
        if not any(r["country"] == "Pakistan" and norm(r["name"]) == norm(n) and hav((r["lat"], r["lng"]), (la, lo)) < 40 for r in rows):
            rows.append(dict(name=n, country="Pakistan", lat=la, lng=lo, pop=15_000))
    # one entry per (name, country, place): drop duplicates that are within 25 km of a bigger city with the same name
    rows.sort(key=lambda r: -r["pop"]); out = []
    for r in rows:
        if any(o["country"] == r["country"] and norm(o["name"]) == norm(r["name"]) and hav((o["lat"], o["lng"]), (r["lat"], r["lng"])) < 25 for o in out):
            continue
        out.append(r)
    # suburbs: a place within 15 km of a city at least 8x bigger is a neighbourhood of it (Model Town, Gulberg), not a city. Capitals are kept.
    cap_names = {(c, n) for c, n in capitals}; code_of = {v: k for k, v in name_of.items()}
    def is_capital(r): return (code_of.get(r["country"]), r["name"].lower()) in cap_names
    out = [r for r in out if is_capital(r) or r["pop"] == 15_000 or not any(
        o is not r and o["country"] == r["country"] and o["pop"] >= 8 * r["pop"] and hav((o["lat"], o["lng"]), (r["lat"], r["lng"])) < 15 for o in out)]
    OUT.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(out)} cities to {OUT} ({OUT.stat().st_size / 1024:.0f} KB); Pakistan: {sum(r['country'] == 'Pakistan' for r in out)}")


if __name__ == "__main__":
    main()
