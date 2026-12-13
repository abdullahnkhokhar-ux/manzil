"""Trip planning from data/raw tables. Anything not in your data is an ASSUMPTION and is labelled as such.

How a price is built (see night_price and cost):
  hotel   = local price of the chosen tier in that city (from your hotel table)  x  learned room / lead-time / stay-length effects  x  season
  transport = real distance for the mode (road routing, rail network, great circle)  x  a fare curve calibrated on listed fares
"""
import json, math, re, numpy as np, pandas as pd
from functools import lru_cache
from pathlib import Path
from backend import geo
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

def rd(n):
    p = RAW / n
    if not p.exists(): return pd.DataFrame()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):   # some files are not UTF-8 (e.g. saved from Excel); latin-1 reads any byte
        try:
            d = pd.read_csv(p, encoding=enc, on_bad_lines="skip", low_memory=False)
            break
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            return pd.DataFrame()
    d.columns = [str(c).strip() for c in d.columns]; return d
def col(d, *keys):
    low = {c.lower(): c for c in d.columns}
    for k in keys:
        if k in low: return low[k]            # exact name first
    for k in keys:
        for c in d.columns:
            if k in c.lower(): return c
def num(series): return pd.to_numeric(series.astype(str).str.replace(",", "").str.extract(r"(\d+\.?\d*)")[0], errors="coerce")   # "Rs. 12,500" -> 12500

H = rd("Pakistan_Tourism_Hotels.csv"); T = rd("Tourist Destinations.csv")
W = rd("Worldwide Travel Cities Dataset (Ratings and Climate).csv"); P = rd("packages.csv"); V = rd("passport-index-tidy.csv")
PRICE = col(H, "price", "rate", "cost") if len(H) else None

# ASSUMPTIONS (PKR). Edit freely; nothing in data/raw holds these yet. train.py re-fits the fares below when you add fare rows.
USD_PKR = 280
CAR_KM, SEATS = 30, 4                                  # PKR per km per vehicle (fuel, tolls, wear) and seats per car
TRAIN_KM = 6                                           # PKR per km per person, one way, AC class
FARE = {"dom": (8000, 18), "intl": (35000, 17, 12, 2000)}   # plane, one way per person: domestic a + b*km; international a + b*km up to knee km, then b2 per extra km (long haul is cheaper per km). Matches the fares in pakistan_transport.csv
NIGHT_FALLBACK = {"home": 9000, "abroad": 30000}       # per room per night, only when no hotel table is loaded
ACT_PP_DAY, LOCAL_PP_DAY = 3000, 1500
TIER_Q = {"budget": .2, "standard": .4, "business": .5, "resort": .75, "luxury": .92}   # where each hotel tier sits in the city's price list
TIER_ABROAD = {"budget": .5, "standard": .8, "business": 1.0, "resort": 1.3, "luxury": 2.5}   # multiples of the country's typical mid-range room
ROOM_DEFAULT = {"standard": 1.0, "deluxe": 1.35, "suite": 2.1}   # used only until train.py learns them from the bookings data
# Typical mid-range hotel room per night in USD (assumption, rounded). Countries not listed use 70.
COUNTRY_USD = {"United Arab Emirates": 110, "Turkey": 70, "United Kingdom": 150, "France": 140, "United States": 160, "Canada": 130, "India": 45, "Malaysia": 50, "Thailand": 45,
    "Japan": 100, "Australia": 140, "Egypt": 45, "Saudi Arabia": 100, "Azerbaijan": 60, "Uzbekistan": 40, "China": 60, "Germany": 120, "Italy": 130, "Spain": 110, "Netherlands": 150,
    "Switzerland": 220, "Singapore": 150, "Indonesia": 40, "Sri Lanka": 45, "Nepal": 30, "Bangladesh": 35, "Qatar": 130, "Oman": 90, "Kuwait": 90, "Bahrain": 90, "Jordan": 70,
    "Morocco": 55, "South Africa": 70, "Russia": 60, "Kazakhstan": 55, "Georgia": 50, "Maldives": 200, "Vietnam": 40, "South Korea": 90, "Philippines": 50, "Brazil": 55, "Mexico": 60,
    "Argentina": 50, "Kenya": 70, "Iran": 35, "Greece": 100, "Portugal": 100, "Austria": 120, "Sweden": 130, "Norway": 160, "Afghanistan": 40, "Kyrgyzstan": 40, "Tajikistan": 35}
def _agents_df():
    for p in sorted(RAW.glob("*.csv")):
        if "agent" in p.name.lower(): return rd(p.name)
    return pd.DataFrame()
A = _agents_df()
TR = rd("pakistan_transport.csv")

def _models(name):
    p = ROOT / "models" / name
    try: return json.loads(p.read_text())
    except Exception: return {}
FACT, TFIT = _models("price_factors.json"), _models("transport_fit.json")   # written by backend/train.py; defaults above are used when absent
if TFIT.get("plane_dom"): FARE["dom"] = tuple(TFIT["plane_dom"])
if TFIT.get("plane_intl"): FARE["intl"] = tuple(TFIT["plane_intl"])
TRAIN_KM = TFIT.get("train_per_km", TRAIN_KM); CAR_KM = TFIT.get("car_per_km", CAR_KM)

def _attractions():
    parts = []
    for p in sorted(RAW.glob("*.csv")):
        if not any(k in p.name.lower() for k in ("attraction", "landmark", "detour", "poi")): continue
        d = rd(p.name); la, lo, nm = col(d, "lat", "latitude"), col(d, "lon", "longitude", "lng"), col(d, "name", "title")
        if not (la and lo and nm): continue
        x = pd.DataFrame(dict(_lat=pd.to_numeric(d[la], errors="coerce"), _lon=pd.to_numeric(d[lo], errors="coerce"), _name=d[nm].fillna("").astype(str)))
        for k, key in (("_country", "country"), ("_city", "city"), ("_cat", "category"), ("_desc", "desc")):
            c = col(d, *{"category": ("category", "kind_label", "kind", "cat")}.get(key, (key,))); x[k] = d[c].fillna("").astype(str).replace("nan", "") if c else ""   # fillna first: newer pandas keeps blank cells as float NaN through astype(str)
        parts.append(x.dropna(subset=["_lat", "_lon"]))
    x = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    return x[x["_name"].str.len() > 1].reset_index(drop=True) if len(x) else x
X = _attractions()

def listed_fare(mode, a, b):
    try:
        f, t = TR["from_city"].str.lower(), TR["to_city"].str.lower(); a, b = a.lower(), b.lower()
        m = TR[(TR["mode"].str.lower() == mode) & (((f == a) & (t == b)) | ((f == b) & (t == a)))]
        return float(m["price_pkr"].median()) if len(m) else None
    except Exception: return None

hav = geo.hav

def near_places(d, r=80, k=12):
    if not len(X): return []
    la1, lo1 = np.radians(d["lat"]), np.radians(d["lng"]); la2, lo2 = np.radians(X["_lat"].values), np.radians(X["_lon"].values)
    km = 12742 * np.arcsin(np.sqrt(np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2))
    idx = np.where(km <= r)[0]; idx = idx[np.argsort(km[idx])][:k]
    return [dict(name=X["_name"].iat[i], desc=X["_desc"].iat[i][:140], category=X["_cat"].iat[i] or "place") for i in idx]

def places(d):
    out = []
    if d["country"] == "Pakistan" and len(T):
        n = d["name"]; m = T[T["district"].astype(str).str.contains(n, case=False, na=False) | T["_key"].astype(str).str.replace("_", " ").str.contains(n, case=False, na=False) | T["Desc"].astype(str).str.contains(n, case=False, na=False)]
        out += [dict(name=str(r._1).replace("_", " "), desc=str(r.Desc)[:140], category=str(r.category)) for r in m.itertuples()]
    out += near_places(d)
    if not out and len(W):
        m = W[(W["city"] == d["name"]) & (W["country"] == d["country"])]
        if len(m): out.append(dict(name=d["name"], desc=str(m.iloc[0].get("short_description", ""))[:140], category="city"))
    seen, res = set(), []
    for p in out:
        if p["name"].lower() not in seen: seen.add(p["name"].lower()); res.append(p)
    return res[:12]

def search(q, limit=15):
    """Free-text destination search: known cities first, then any place mentioned in the tourist files."""
    q = q.strip().lower()
    if len(q) < 2: return []
    out = [d for d in destinations() if q in d["name"].lower()][:limit]
    if not out and len(T):
        low = lambda c: T[c].astype(str).str.lower().str.replace("_", " ")
        m = T[low("district").str.contains(q, regex=False) | low("_key").str.contains(q, regex=False) | low("Desc").str.contains(q, regex=False)].dropna(subset=["latitude", "longitude"])
        if len(m): out.append(dict(name=q.title(), country="Pakistan", lat=float(m["latitude"].mean()), lng=float(m["longitude"].mean())))
    if not out and len(X):
        m = X[X["_name"].str.lower().str.contains(q, regex=False)].head(limit)
        out += [dict(name=X["_name"].iat[i], country=X["_country"].iat[i], lat=float(X["_lat"].iat[i]), lng=float(X["_lon"].iat[i])) for i in m.index]
    return out

def visa(d):
    if d["country"] == "Pakistan" or not len(V): return None
    m = V[(V["Passport"] == "Pakistan") & (V["Destination"] == d["country"])]
    return str(m.iloc[0]["Requirement"]) if len(m) else "unknown"

def agents(city, country, here=None):
    """Agents from the synthetic agents file; falls back to the nearest city in the same country that has agents."""
    if not len(A): return [], None, "No agents file found in data/raw (its name must contain 'agent')."
    ca, pa, na, ya = col(A, "city"), col(A, "phone"), col(A, "agent"), col(A, "country")
    if not (ca and pa and na): return [], None, "The agents file needs agent, phone and city columns."
    d = A.dropna(subset=[pa]).copy(); d["_c"] = d[ca].astype(str).str.strip().str.lower()
    pick = d[d["_c"] == city.lower()]; where, note = city, None
    if not len(pick):
        here = here or next((x for x in destinations() if x["name"] == city and x["country"] == country), None)
        pool = d[d[ya].astype(str).str.lower() == country.lower()] if ya else d
        coords = {x["name"].lower(): x for x in destinations()}; best = None
        for c in pool["_c"].unique():
            if here and c in coords:
                k = hav(here, coords[c])
                if best is None or k < best[0]: best = (k, c)
        if best:
            pick = pool[pool["_c"] == best[1]]; where = str(pick.iloc[0][ca]); note = f"No agents in {city} in your data. Showing the nearest city with agents."
        else: note = f"No agents for {city} or elsewhere in {country} in your data."
    return [dict(agent=str(r[na]), phone=str(r[pa]), city=str(r[ca])) for _, r in pick.head(5).iterrows()], where, note

_STARS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
def _stars(v):
    v = str(v).lower(); m = re.search(r"\d+\.?\d*", v)   # plain re: building a pandas Series per row is very slow on large hotel files
    if m: return float(m.group())
    for w, n in _STARS.items():
        if v.startswith(w): return float(n)
    return np.nan
def _norm(x): return pd.Series(x).astype(str).str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii").str.lower().str.strip().values
def _hotel_listings():
    """Every hotel listing file in data/raw (any csv with 'hotel' in its name, except booking tables) merged into one table: name, city, country, phone, rating, address, price."""
    parts = []
    for p in sorted(RAW.glob("*.csv")):
        n = p.name.lower()
        if "hotel" not in n or "booking" in n: continue
        d = rd(p.name)
        if not len(d): continue
        nm, ct = col(d, "hotelname", "hotel_name", "hotel name", "name"), col(d, "cityname", "city_name", "city")
        if not (nm and ct): continue
        co, ph, rt, ad, pr = col(d, "countryname", "country_name", "countyname", "country"), col(d, "phonenumber", "phone", "contact", "tel", "mobile"), col(d, "hotelrating", "rating", "stars", "star"), col(d, "address", "location"), col(d, "price", "rate", "cost")
        s_ = lambda c: d[c].astype(str).replace("nan", "").str.strip() if c else ""
        x = pd.DataFrame(dict(name=s_(nm), city=s_(ct), country=s_(co) if co else ("Pakistan" if ("pakistan" in n or "lahore" in n) else ""), phone=s_(ph), address=s_(ad)))
        x["rating"] = d[rt].map(_stars) if rt else np.nan; x["price"] = num(d[pr]) if pr else np.nan
        parts.append(x[x["name"].str.len() > 1])
    if not parts: return pd.DataFrame(columns=["name", "city", "country", "phone", "address", "rating", "price", "_c"])
    x = pd.concat(parts, ignore_index=True).drop_duplicates(subset=["name", "city"])
    for c in ("name", "city", "country", "phone", "address"): x[c] = x[c].fillna("").astype(str)
    x["phone"] = x["phone"].str.replace(r"\.0$", "", regex=True); x["_c"] = _norm(x["city"]); x["_k"] = _norm(x["country"]); return x
HL = _hotel_listings()

def hotel_contacts(city, country=None, k=8):
    """Hotels in a city from all listing files, best rated first, with phone and address when the data has them."""
    if not len(HL): return []
    c = _norm(city)[0]; m = HL[HL["_c"] == c]
    if country and len(m) and (m["_k"] != "").any():
        mc = m[m["_k"] == _norm(country)[0]]
        if len(mc): m = mc
    if not len(m): m = HL[HL["_c"].str.startswith(c)]
    m = m.assign(_hp=(m["phone"].str.len() > 3), _r=m["rating"].fillna(0)).sort_values(["_hp", "_r"], ascending=False).head(k)
    return [dict(name=r.name, phone=r.phone if len(r.phone) > 3 else None, rating=None if pd.isna(r.rating) else float(r.rating), address=r.address[:90]) for r in m.rename(columns={"name": "name"}).itertuples()]

def cancel_risk(hotel_type, adults, children, nights, lead):
    p = RAW.parent.parent / "models" / "cancel_model.joblib"
    if not p.exists(): return None
    try:
        import joblib; m = joblib.load(p)
        X = pd.DataFrame([dict(hotel="Resort Hotel" if hotel_type == "resort" else "City Hotel", deposit_type="No Deposit", market_segment="Online TA", customer_type="Transient",
            lead_time=lead, previous_cancellations=0, adults=max(adults, 1), children=children, nights=nights, total_of_special_requests=0, booking_changes=0, weekend_share=2 / 7)])
        return round(float(m["model"].predict_proba(m["pre"].transform(X))[0][1]), 3)
    except Exception: return None

def similar(name, country, k=6):
    """Nearest cities by standardised ratings and climate columns (KNN-style)."""
    if not len(W): return []
    num = W.select_dtypes("number").drop(columns=["id", "latitude", "longitude"], errors="ignore")   # "id" is text in some files, so it is not among the number columns
    idx = W.index[(W["city"] == name) & (W["country"] == country)]
    if num.shape[1] < 2 or not len(idx): return []
    Z = ((num - num.mean()) / num.std().replace(0, 1)).fillna(0); dd = ((Z - Z.loc[idx[0]]) ** 2).sum(axis=1); out = []
    for i in dd.sort_values().index:
        r = W.loc[i]
        if i != idx[0] and pd.notna(r["latitude"]) and pd.notna(r["longitude"]): out.append(dict(name=r["city"], country=r["country"], lat=float(r["latitude"]), lng=float(r["longitude"])))
        if len(out) == k: break
    return out


# ---------------------------------------------------------------- destinations
_dest = None
def destinations():
    """Real cities first (GPS matching uses only kind == 'city'), then towns and areas that only appear in your datasets (kind == 'area')."""
    global _dest
    if _dest is None:
        out, byname = [], {}
        def add(n, c, la, lo, pop=0, kind="city"):
            n = str(n).strip()
            if not n or pd.isna(la) or pd.isna(lo): return
            for o in byname.get(n.lower(), []):
                if hav(o, dict(lat=float(la), lng=float(lo))) < 60: return   # same place already listed (country spellings differ between files)
            d = dict(name=n, country=str(c).strip(), lat=float(la), lng=float(lo), pop=int(pop), kind=kind); out.append(d); byname.setdefault(n.lower(), []).append(d)
        for c in geo.cities(): add(c["name"], c["country"], c["lat"], c["lng"], c["pop"])
        if len(H) and "City" in H.columns and "Latitude" in H.columns:
            for r in H.groupby("City").agg(lat=("Latitude", "mean"), lng=("Longitude", "mean")).dropna().reset_index().itertuples(): add(r.City, "Pakistan", r.lat, r.lng)
        if len(W):
            for r in W.dropna(subset=["latitude", "longitude"]).itertuples(): add(r.city, r.country, r.latitude, r.longitude)
        if len(T):   # districts such as Skardu or Hunza from the tourist places file. Their position is the average of the places in them, so they are areas, not cities
            g = T.assign(dist=T["district"].astype(str).str.strip().str.title()).groupby("dist").agg(lat=("latitude", "mean"), lng=("longitude", "mean")).dropna().reset_index()
            for r in g.itertuples(): add(r.dist, "Pakistan", r.lat, r.lng, kind="area")
        if len(X) and (X["_city"] != "").any():
            g = X[X["_city"] != ""].groupby(["_city", "_country"]).agg(n=("_name", "size"), lat=("_lat", "mean"), lng=("_lon", "mean")).reset_index(); g.columns = ["cty", "ctry", "n", "lat", "lng"]
            for r in g[g.n >= 3].sort_values("n", ascending=False).head(1500).itertuples(): add(r.cty, r.ctry, r.lat, r.lng, kind="area")
        out.sort(key=lambda d: (d["kind"] != "city", -d["pop"], d["name"])); _dest = out
    return _dest

# ---------------------------------------------------------------- hotel price: tier x city x room x season x booking effects
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
def _city_prices():
    """Prices per Pakistani city from every Pakistan hotel file that has a price column (Pakistan_Tourism_Hotels, Lahore_hotels, ...)."""
    h = HL[(HL["_k"] == "pakistan") & HL["price"].between(500, 500000)] if len(HL) else HL
    if not len(h): return {}, None
    return {k: np.sort(v.values) for k, v in h.groupby("_c")["price"]}, float(np.median(h["price"]))
CITY_PRICES, NAT_MED = _city_prices()
NAT_ALL = np.sort(np.concatenate(list(CITY_PRICES.values()))) if CITY_PRICES else np.array([])

def tier_price(d, tier):
    """PKR per room per night for a hotel tier in a place, with where the number came from."""
    q = TIER_Q.get(tier, .5)
    if d["country"] == "Pakistan" and len(NAT_ALL):
        arr = CITY_PRICES.get(_norm(d["name"])[0], np.array([]))
        if len(arr) >= 8: return float(np.quantile(arr, q)), f"{tier} price in {d['name']} hotel data ({len(arr)} hotels)"
        idx = float(np.median(arr) / NAT_MED) if len(arr) >= 3 else 1.0
        return float(np.quantile(NAT_ALL, q) * idx), (f"{tier} price from national hotel data, scaled to {d['name']} ({len(arr)} hotels there)" if len(arr) >= 3 else f"{tier} price from national hotel data (no hotels listed in {d['name']})")
    if d["country"] == "Pakistan": return NIGHT_FALLBACK["home"] * TIER_ABROAD[tier], "assumption (no hotel table loaded)"
    usd = COUNTRY_USD.get(d["country"], 70)
    return usd * USD_PKR * TIER_ABROAD.get(tier, 1.0), f"assumption: typical {d['country']} mid-range room x {tier} tier"

def room_factor(room):
    r = FACT.get("rooms", {}); f = {k: float(r.get(k, {}).get("factor", v)) for k, v in ROOM_DEFAULT.items()}; f["standard"] = 1.0
    f["deluxe"] = max(f["deluxe"], 1.15); f["suite"] = max(f["suite"], 1.4, f["deluxe"] * 1.15)   # a better room is never cheaper, whatever a noisy fit says
    return f.get(room, 1.0)
def _curve(key, x, default=1.0, lo=.85, hi=1.25):
    pts = FACT.get(key)
    if not pts: return default
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return float(min(max(np.interp(x, xs, ys), lo), hi))
NORTH_HILLS = {"murree", "nathia gali", "abbottabad", "shogran", "ziarat", "kalam", "naran"}
def season_factor(d, month):
    """Pakistan: assumption by region (summer tourism in the north, snow season in the hills, mild winter on the plains).
    Abroad: the booking-data month pattern for temperate countries (damped), a winter-peak assumption for hot countries."""
    m = MONTHS.index(month) + 1 if month in MONTHS else 7
    if d["country"] == "Pakistan":
        if d["name"].lower() in NORTH_HILLS or (d["lat"] > 33.8 and d["lng"] < 74 and d["lat"] < 34.4): return 1.3 if m in (12, 1, 2) else 1.25 if m in (6, 7, 8) else 1.0
        if d["lat"] > 34.4: return {5: 1.3, 6: 1.4, 7: 1.4, 8: 1.35, 9: 1.15, 4: 1.05, 10: .95}.get(m, .7)
        return 1.1 if m in (11, 12, 1, 2) else .9 if m in (5, 6, 7, 8) else 1.0
    if abs(d["lat"]) <= 35: return 1.1 if m in (11, 12, 1, 2, 3) else .85 if m in (6, 7, 8) else 1.0
    mm = ((m - 1 + (6 if d["lat"] < 0 else 0)) % 12) + 1; mon = FACT.get("month")
    return 1 + .5 * (float(mon[mm - 1]) - 1) if mon and len(mon) == 12 else 1.0

def night_price(d, tier, room, month, lead, nights):
    """PKR per room per night, and a plain-words note about where it came from."""
    base, src = tier_price(d, tier)
    lf, nf = _curve("lead", lead), _curve("nights", nights, lo=.85, hi=1.1)
    p = base * room_factor(room) * season_factor(d, month) * lf * nf
    return p, src + (" x room, season, booking-lead and stay-length effects learned from booking data" if FACT else " x default room and season effects (run train.py to learn them)")

def hotel_example(d):
    if d["country"] == "Pakistan" and len(H) and "Hotel_Name" in H.columns and "City" in H.columns:
        s = H[H["City"] == d["name"]]
        if len(s):
            if PRICE:
                s = s.assign(_p=num(s[PRICE])).dropna(subset=["_p"]).sort_values("_p")
                if len(s): return dict(name=s.iloc[0]["Hotel_Name"], price=float(s.iloc[0]["_p"]))
            return dict(name=s.iloc[0]["Hotel_Name"], price=None)
    return None

# ---------------------------------------------------------------- transport
def modes(o, d):
    """Modes that make sense for this pair. Plane needs a real flight distance, rail needs stations at both ends, car needs one country and a drivable distance."""
    k = hav(o, d); ok = []
    if o["country"] == d["country"] and k * 1.3 <= 3500: ok.append("car")
    if o["country"] == d["country"] == "Pakistan" and k >= 20 and geo.rail_station(o) and geo.rail_station(d) and geo.rail_station(o) != geo.rail_station(d): ok.append("train")
    if k >= 120: ok.append("plane")
    if o["name"] == d["name"]: ok = ["car"]
    return ok

_FM = {}
def flight_fare(km, lead, domestic=True):
    """One-way plane fare per person in PKR: calibrated base, adjusted by the trained model's booking-ahead effect."""
    if domestic: a, b = FARE["dom"]; base = a + b * km
    else: a, b, b2, knee = FARE["intl"]; base = a + b * min(km, knee) + b2 * max(km - knee, 0)
    factor = 1.0
    try:
        if "m" not in _FM:
            import joblib; p = ROOT / "models" / "flight_model.joblib"; _FM["m"] = joblib.load(p) if p.exists() else None
        m = _FM["m"]
        if m:
            kk = min(km, m["max_km"]); pr = lambda days: float(m["model"].predict(pd.DataFrame([[kk, 0 if km < 1500 else 1, 0, days]], columns=["km", "stops_n", "biz", "days_left"]))[0])
            factor = min(max(pr(min(max(lead, 1), 49)) / pr(30), 0.7), 2.0)
    except Exception: pass
    return base * factor

def transport_cost(o, d, eff, heads, transport, lead, exact=True):
    """(PKR for the whole group, return trip, details). Distance is the real distance for that mode."""
    r = geo.route(transport, o, d, exact)
    if not r: return None
    km = r["km"]; listed = None if transport == "car" else listed_fare(transport, o["name"], d["name"])
    if transport == "car": t = math.ceil(heads / SEATS) * km * CAR_KM * 2          # one car per 4 people, there and back
    elif transport == "plane": t = (listed or flight_fare(km, lead, o["country"] == d["country"])) * eff * 2
    else: t = (listed or km * TRAIN_KM) * eff * 2
    return t, dict(km=round(km), hours=r.get("hours"), km_source=r["source"], stops=r.get("stops"), fare_source="listed fare" if listed else "fare curve")

def cost(o, d, eff, days, transport, hotel_type="business", n_places=None, room="standard", month="July", lead=30, heads=None, adults=None, exact=False, n_rooms=None):
    same = o["name"] == d["name"]; nights = 0 if same else max(days - 1, 1); heads = heads or eff
    det = dict(km=0, hours=None, km_source="same city", stops=None, fare_source="local transport")
    if same: tr = LOCAL_PP_DAY * eff * days
    else:
        x = transport_cost(o, d, eff, heads, transport, lead, exact)
        if not x: return None
        tr, det = x
    night, src = night_price(d, hotel_type, room, month, lead, max(nights, 1))
    rooms = int(n_rooms) if n_rooms and n_rooms > 0 else max(math.ceil((adults or eff) / 2), math.ceil(heads / 4), 1)   # the user's choice, otherwise worked out from the group
    ho = 0 if same else night * rooms * nights
    ac = ACT_PP_DAY * eff * (days if n_places is None else 0) + (ACT_PP_DAY / 2 * eff * n_places if n_places else 0)
    t = dict(transport=round(tr), hotel=round(ho), activities=round(ac)); t["total"] = sum(t.values())
    return dict(breakdown=t, nights=nights, rooms=rooms, night_price=round(night), hotel=hotel_example(d), hotel_price_source=src, **det)

def _rows(o, eff, scope, transport, days, hotel_type="business", month="July", lead=30, heads=None):
    rows = []
    for d in destinations():
        if d["kind"] != "city" and scope != "country": continue
        same_c = d["country"] == o["country"]
        if scope == "city" and d["name"] != o["name"]: continue
        if scope == "country" and (not same_c or d["name"] == o["name"]): continue
        if scope == "abroad" and same_c: continue
        if transport not in modes(o, d): continue
        c = cost(o, d, eff, days, transport, hotel_type, None, "standard", month, lead, heads, None, False)
        if c: rows.append(dict(destination=d, **c))
    return rows

def plan(o, people, budget_pp, scope, transport, days, children=0):
    total = people * budget_pp; eff = people - 0.5 * children  # child = half cost (assumption)
    month = MONTHS[__import__("datetime").date.today().month - 1]
    rows = _rows(o, eff, scope, transport, days, "business", month, 30, people)
    fit = [r for r in rows if r["breakdown"]["total"] <= total]   # never show trips over budget
    fit = sorted(fit, key=lambda r: -r["destination"]["pop"])[:400]   # looking up places for every city in the world is slow; the 400 biggest places are enough
    for r in fit: r["places"] = places(r["destination"]); r["visa"] = visa(r["destination"])
    fit.sort(key=lambda r: (-len(r["places"]), -r["destination"]["pop"], -r["breakdown"]["total"]))
    top = []
    for r in fit[:8]:   # exact (road routed) price for what we are about to show
        c = cost(o, r["destination"], eff, days, transport, "business", None, "standard", month, 30, people, None, True)
        if c and c["breakdown"]["total"] <= total: top.append(dict(r, **c))
    fit = top
    label = {"city": "in your city", "country": "in your country", "abroad": "abroad"}[scope]; notes, hint = [], []
    if not rows: notes.append(f"{transport} is not available for trips {label}. Plane is the only mode between countries.")
    elif not fit:
        notes.append(f"No trip {label} fits your budget of PKR {total:,.0f}. The cheapest costs about PKR {min(r['breakdown']['total'] for r in rows):,.0f}.")
        for sc in ("city", "country", "abroad"):
            if sc != scope and any(r["breakdown"]["total"] <= total for r in _rows(o, eff, sc, "plane" if sc == "abroad" else transport, days, "business", month, 30, people)): hint.append(sc)
    else: notes.append("Distances are real (road routing, rail network, great circle). Hotel prices use the business tier of each city's hotel data. Fares and per-day costs are editable assumptions in backend/trip.py.")
    for r in fit[:6]: r["packages"] = P[P["destination"].astype(str).str.contains(r["destination"]["name"], case=False, na=False)].head(3).to_dict("records") if len(P) else []
    return dict(total_budget=total, best=fit[0] if fit else None, alternatives=fit[1:6], notes=notes, hint=hint)

def _why_not(o, d, transport):
    k = hav(o, d)
    if transport == "plane": return f"No flight between {o['name']} and {d['name']}: they are only {k:.0f} km apart. Go by road or rail."
    if transport == "train": return f"No train between {o['name']} and {d['name']} in the rail data. Trains run on the main Pakistan lines only."
    return f"No road trip between {o['name']} and {d['name']}: they are in different countries or too far apart to drive. Take a plane."

def _road(o, d, transport, c):
    """Driving distance is always reported, even when the trip is by plane or train, so it can be compared with what a map app shows."""
    if o["name"] == d["name"] or o["country"] != d["country"]: return {}
    r = dict(km=c["km"], hours=c["hours"], source=c["km_source"]) if transport == "car" else geo.road_route(o, d)
    return dict(road_km=round(r["km"]), road_hours=r["hours"], road_source=r["source"])

def estimate(o, d, adults, children, days, transport, hotel_type, room, n_places, month="July", lead=30, n_rooms=None):
    if transport not in modes(o, d): return dict(error=_why_not(o, d, transport))
    eff, heads = adults + 0.5 * children, adults + children
    c = cost(o, d, eff, days, transport, hotel_type, n_places or None, room, month, lead, heads, adults, True, n_rooms)
    if not c: return dict(error=_why_not(o, d, transport))
    b = c["breakdown"]; data_based = "hotel data" in c["hotel_price_source"]
    sp = dict(transport=.05 if c["fare_source"] == "listed fare" else .12, hotel=.12 if data_based else .25, activities=.2)   # how far each part could be off
    lo = sum(b[k] * (1 - sp[k]) for k in sp); hi = sum(b[k] * (1 + sp[k]) for k in sp)
    ag, ag_city, ag_note = agents(o["name"], o["country"], o)   # people to call where the trip STARTS
    return dict(destination=d, visa=visa(d), places=places(d), agents=ag, agents_city=ag_city, agents_note=ag_note, hotel_contacts=hotel_contacts(d["name"], d["country"]), **_road(o, d, transport, c),
                bracket=[max(round(lo), 0), round(hi)], used_model=bool(FACT), price_note=c["hotel_price_source"],
                cancel_risk=cancel_risk(hotel_type, adults, children, max(days - 1, 1), lead), **c)