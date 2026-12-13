"""Trip planning from data/raw tables. Anything not in your data is an ASSUMPTION and is labelled as such."""
import math, numpy as np, pandas as pd
from pathlib import Path
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

def rd(n):
    p = RAW / n
    if not p.exists(): return pd.DataFrame()
    d = pd.read_csv(p, encoding="utf-8-sig", on_bad_lines="skip", low_memory=False)
    d.columns = [str(c).strip() for c in d.columns]; return d
def col(d, *keys):
    low = {c.lower(): c for c in d.columns}
    for k in keys:
        if k in low: return low[k]            # exact name first
    for k in keys:
        for c in d.columns:
            if k in c.lower(): return c

H = rd("Pakistan_Tourism_Hotels.csv"); T = rd("Tourist Destinations.csv")
W = rd("Worldwide Travel Cities Dataset (Ratings and Climate).csv"); P = rd("packages.csv"); V = rd("passport-index-tidy.csv")
PRICE = col(H, "price", "rate", "cost") if len(H) else None

# ASSUMPTIONS (PKR). Edit freely; no dataset in data/raw holds these yet.
RATE = {"train": 6}                                   # PKR per km per person, one way (assumption)
CAR_KM, SEATS = 30, 4                                  # PKR per km per vehicle (fuel, tolls, wear) and seats per car (assumption)
FARE_DOM, FARE_INTL = (8000, 18), (30000, 12)          # plane fare = base + per km, one way; calibrated on fares in Pakistani news (assumption)
NIGHT_FALLBACK = {"home": 9000, "abroad": 30000}       # per room per night
ACT_PP_DAY, LOCAL_PP_DAY = 3000, 1500
HOTEL_MULT = {"budget": 0.6, "standard": 1.0, "business": 1.1, "resort": 1.3, "luxury": 1.8}
ROOM_MULT = {"standard": 1.0, "deluxe": 1.4, "suite": 2.2}  # assumption
EUR_PKR = 330  # assumption, must match train.py
def _agents_df():
    for p in sorted(RAW.glob("*.csv")):
        if "agent" in p.name.lower(): return rd(p.name)
    return pd.DataFrame()
A = _agents_df()
TR = rd("pakistan_transport.csv")

def _attractions():
    parts = []
    for p in sorted(RAW.glob("*.csv")):
        if not any(k in p.name.lower() for k in ("attraction", "landmark", "detour", "poi")): continue
        d = rd(p.name); la, lo, nm = col(d, "lat", "latitude"), col(d, "lon", "longitude", "lng"), col(d, "name", "title")
        if not (la and lo and nm): continue
        x = pd.DataFrame(dict(_lat=pd.to_numeric(d[la], errors="coerce"), _lon=pd.to_numeric(d[lo], errors="coerce"), _name=d[nm].astype(str)))
        for k, key in (("_country", "country"), ("_city", "city"), ("_cat", "category"), ("_desc", "desc")):
            c = col(d, *{"category": ("category", "kind_label", "kind", "cat")}.get(key, (key,))); x[k] = d[c].astype(str).replace("nan", "") if c else ""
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
RAIL = {"Peshawar", "Rawalpindi", "Islamabad", "Lahore", "Multan", "Karachi"}

def hav(a, b):
    r = math.pi / 180; dl = (b["lat"] - a["lat"]) * r; dn = (b["lng"] - a["lng"]) * r
    h = math.sin(dl / 2) ** 2 + math.cos(a["lat"] * r) * math.cos(b["lat"] * r) * math.sin(dn / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

_dest = None
def destinations():
    global _dest
    if _dest is None:
        out, seen = [], set()
        def add(n, c, la, lo):
            k = (str(n).strip().lower(), str(c).strip().lower())
            if k in seen or pd.isna(la) or pd.isna(lo) or not k[0]: return
            seen.add(k); out.append(dict(name=str(n).strip(), country=str(c).strip(), lat=float(la), lng=float(lo)))
        if len(H):
            for r in H.groupby("City").agg(lat=("Latitude", "mean"), lng=("Longitude", "mean")).dropna().reset_index().itertuples(): add(r.City, "Pakistan", r.lat, r.lng)
        if len(T):   # Skardu, Gilgit, Hunza and other districts from the tourist places file
            g = T.assign(dist=T["district"].astype(str).str.strip().str.title()).groupby("dist").agg(lat=("latitude", "mean"), lng=("longitude", "mean")).dropna().reset_index()
            for r in g.itertuples(): add(r.dist, "Pakistan", r.lat, r.lng)
        if len(W):
            for r in W.dropna(subset=["latitude", "longitude"]).itertuples(): add(r.city, r.country, r.latitude, r.longitude)
        if len(X) and (X["_city"] != "").any():
            g = X[X["_city"] != ""].groupby(["_city", "_country"]).agg(n=("_name", "size"), lat=("_lat", "mean"), lng=("_lon", "mean")).reset_index(); g.columns = ["cty", "ctry", "n", "lat", "lng"]
            for r in g[g.n >= 3].sort_values("n", ascending=False).head(1500).itertuples(): add(r.cty, r.ctry, r.lat, r.lng)
        _dest = out
    return _dest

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

def hotel(d):
    if d["country"] == "Pakistan" and PRICE:
        h = H[H["City"] == d["name"]].copy(); h[PRICE] = pd.to_numeric(h[PRICE], errors="coerce"); h = h.dropna(subset=[PRICE])
        if len(h):
            r = h.sort_values(PRICE).iloc[0]
            return float(h[PRICE].median()), f"data: {PRICE} median", dict(name=r["Hotel_Name"], price=float(r[PRICE]))
    key = "home" if d["country"] == "Pakistan" else "abroad"
    nm = None
    if d["country"] == "Pakistan" and len(H):
        s = H[H["City"] == d["name"]]; nm = dict(name=s.iloc[0]["Hotel_Name"], price=None) if len(s) else None
    return NIGHT_FALLBACK[key], "assumption", nm

def visa(d):
    if d["country"] == "Pakistan" or not len(V): return None
    m = V[(V["Passport"] == "Pakistan") & (V["Destination"] == d["country"])]
    return str(m.iloc[0]["Requirement"]) if len(m) else "unknown"

def modes(o, d):
    ok = []
    if o["country"] == d["country"]:
        ok.append("car")
        if o["name"] in RAIL and d["name"] in RAIL and o["country"] == "Pakistan": ok.append("train")
    ok.append("plane"); return ok

def cost(o, d, people, days, transport, hotel_type="standard", n_places=None, room="standard", night_override=None, lead=30):
    same = o["name"] == d["name"]; nights = 0 if same else max(days - 1, 1)
    km = 0 if same else hav(o, d) * {"plane": 1, "train": 1.15, "car": 1.3}[transport]
    listed = None if same or transport == "car" else listed_fare(transport, o["name"], d["name"])
    if same: tr = LOCAL_PP_DAY * people * days
    elif transport == "car": tr = math.ceil(people / SEATS) * km * CAR_KM * 2          # one car shared by up to 4 people, return trip
    elif transport == "plane": fare = listed or flight_fare(hav(o, d), lead, o["country"] == d["country"]); tr = fare * people * 2
    else: tr = (listed or km * RATE["train"]) * people * 2
    night, src, h = hotel(d)
    if night_override: night, src = night_override, "ANN model"
    ho = 0 if same else night * HOTEL_MULT[hotel_type] * ROOM_MULT[room] * math.ceil(people / 2) * nights
    ac = ACT_PP_DAY * people * (days if n_places is None else 0) + (ACT_PP_DAY / 2 * people * n_places if n_places else 0)
    t = dict(transport=round(tr), hotel=round(ho), activities=round(ac)); t["total"] = sum(t.values())
    return dict(breakdown=t, km=round(km), nights=nights, hotel=h, hotel_price_source=src, fare_source="listed fare" if listed else "formula")

def _rows(o, eff, scope, transport, days):
    rows = []
    for d in destinations():
        same_c = d["country"] == o["country"]
        if scope == "city" and d["name"] != o["name"]: continue
        if scope == "country" and (not same_c or d["name"] == o["name"]): continue
        if scope == "abroad" and same_c: continue
        if transport not in modes(o, d): continue
        rows.append(dict(destination=d, **cost(o, d, eff, days, transport)))
    return rows

def plan(o, people, budget_pp, scope, transport, days, children=0):
    total = people * budget_pp; eff = people - 0.5 * children  # child = half cost (assumption)
    rows = _rows(o, eff, scope, transport, days)
    fit = [r for r in rows if r["breakdown"]["total"] <= total]   # never show trips over budget
    for r in fit: r["places"] = places(r["destination"]); r["visa"] = visa(r["destination"])
    fit.sort(key=lambda r: (-len(r["places"]), -r["breakdown"]["total"]))
    label = {"city": "in your city", "country": "in your country", "abroad": "abroad"}[scope]; notes, hint = [], []
    if not rows: notes.append(f"{transport} is not available for trips {label}. Plane is the only mode between countries.")
    elif not fit:
        notes.append(f"No trip {label} fits your budget of PKR {total:,.0f}. The cheapest costs about PKR {min(r['breakdown']['total'] for r in rows):,.0f}.")
        for sc in ("city", "country", "abroad"):
            if sc != scope and any(r["breakdown"]["total"] <= total for r in _rows(o, eff, sc, "plane" if sc == "abroad" else transport, days)): hint.append(sc)
    else: notes.append("Transport and activity costs use editable per-km and per-day assumptions in backend/trip.py.")
    for r in fit[:6]: r["packages"] = P[P["destination"].astype(str).str.contains(r["destination"]["name"], case=False, na=False)].head(3).to_dict("records") if len(P) else []
    return dict(total_budget=total, best=fit[0] if fit else None, alternatives=fit[1:6], notes=notes, hint=hint)

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
def ann_night(hotel_type, room, adults, children, nights, month, lead=30):
    p = RAW.parent.parent / "models" / "price_ann.joblib"
    if not p.exists(): return None
    try:
        import joblib; m = joblib.load(p)
        wk = round(MONTHS.index(month) * 52 / 12 + 2) if month in MONTHS else 26
        row = {**m["defaults"], "hotel": "Resort Hotel" if hotel_type == "resort" else "City Hotel", "reserved_room_type": {"standard": "A", "deluxe": "D", "suite": "G"}[room],
               "meal": "BB", "market_segment": "Online TA", "customer_type": "Transient", "arrival_date_month": month, "arrival_date_week_number": wk, "adults": max(adults, 1),
               "children": children, "babies": 0, "nights": nights, "lead_time": lead, "weekend_share": 2 / 7}
        Xt = m["pre"].transform(pd.DataFrame([row])[m["cols"]]); vals = []
        for mem in (m.get("members") or [dict(model=m["model"], scale=m.get("scale"))]):   # one model, or an ensemble that is averaged
            v = float(mem["model"].predict(Xt)[0])
            if mem.get("scale"): v = v * mem["scale"][1] + mem["scale"][0]
            vals.append(float(np.expm1(v)) if mem.get("log") else v)
        return max(sum(vals) / len(vals), 0)   # already PKR per room night
    except Exception:
        return None   # old model file or missing columns: fall back to the formula

def agents(city, country):
    """Agents from the synthetic agents file; falls back to the nearest city in the same country that has agents."""
    if not len(A): return [], None, "No agents file found in data/raw (its name must contain 'agent')."
    ca, pa, na, ya = col(A, "city"), col(A, "phone"), col(A, "agent"), col(A, "country")
    if not (ca and pa and na): return [], None, "The agents file needs agent, phone and city columns."
    d = A.dropna(subset=[pa]).copy(); d["_c"] = d[ca].astype(str).str.strip().str.lower()
    pick = d[d["_c"] == city.lower()]; where, note = city, None
    if not len(pick):
        here = next((x for x in destinations() if x["name"] == city and x["country"] == country), None)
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

def hotel_contacts(city):
    pc = col(H, "phone", "contact", "tel") if len(H) else None
    if not pc: return []
    h = H[H["City"] == city].dropna(subset=[pc]).head(5)
    return [dict(name=r["Hotel_Name"], phone=str(r[pc])) for _, r in h.iterrows()]

_FM = {}
def flight_fare(km, lead, domestic=True):
    """One-way plane fare per person in PKR: calibrated base, adjusted by the trained model's booking-ahead effect."""
    base_a, base_b = FARE_DOM if domestic else FARE_INTL; base = base_a + base_b * km; factor = 1.0
    try:
        if "m" not in _FM:
            import joblib; p = RAW.parent.parent / "models" / "flight_model.joblib"; _FM["m"] = joblib.load(p) if p.exists() else None
        m = _FM["m"]
        if m:
            kk = min(km, m["max_km"]); pr = lambda days: float(m["model"].predict(pd.DataFrame([[kk, 0 if km < 1500 else 1, 0, days]], columns=["km", "stops_n", "biz", "days_left"]))[0])
            factor = min(max(pr(min(max(lead, 1), 49)) / pr(30), 0.7), 2.0)
    except Exception: pass
    return base * factor

def cancel_risk(hotel_type, adults, children, nights, lead):
    p = RAW.parent.parent / "models" / "cancel_model.joblib"
    if not p.exists(): return None
    try:
        import joblib; m = joblib.load(p)
        X = pd.DataFrame([dict(hotel="Resort Hotel" if hotel_type == "resort" else "City Hotel", deposit_type="No Deposit", market_segment="Online TA", customer_type="Transient",
            lead_time=lead, previous_cancellations=0, adults=max(adults, 1), children=children, nights=nights, total_of_special_requests=0, booking_changes=0, weekend_share=2 / 7)])
        return round(float(m["model"].predict_proba(m["pre"].transform(X))[0][1]), 3)
    except Exception: return None

def _mae():
    try:
        import json; m = json.loads((RAW.parent.parent / "models" / "metrics.json").read_text())
        return next(r["mae"] for r in m["regression"] if r["model"] == m["best"])
    except Exception: return None

def similar(name, country, k=6):
    """Nearest cities by standardised ratings and climate columns (KNN-style)."""
    if not len(W): return []
    num = W.select_dtypes("number").drop(columns=[c for c in ("id", "latitude", "longitude") if c in W.columns])
    idx = W.index[(W["city"] == name) & (W["country"] == country)]
    if num.shape[1] < 2 or not len(idx): return []
    Z = ((num - num.mean()) / num.std().replace(0, 1)).fillna(0); dd = ((Z - Z.loc[idx[0]]) ** 2).sum(axis=1); out = []
    for i in dd.sort_values().index:
        r = W.loc[i]
        if i != idx[0] and pd.notna(r["latitude"]) and pd.notna(r["longitude"]): out.append(dict(name=r["city"], country=r["country"], lat=float(r["latitude"]), lng=float(r["longitude"])))
        if len(out) == k: break
    return out

def estimate(o, d, adults, children, days, transport, hotel_type, room, n_places, month="July", lead=30):
    if transport not in modes(o, d): return dict(error=f"{transport} is not available between {o['name']} and {d['name']}.")
    n = ann_night(hotel_type, room, adults, children, max(days - 1, 1), month, lead)
    n = n * {"budget": .7, "luxury": 1.5}.get(hotel_type, 1) if n else None
    eff = adults + 0.5 * children
    c = cost(o, d, eff, days, transport, "standard" if n else hotel_type, n_places or None, "standard" if n else room, n, lead)
    t = c["breakdown"]["total"]; mae = _mae()
    half = max(mae * math.ceil(eff / 2) * c["nights"], t * .05) if (n and mae) else t * .15   # model test error, else +/-15%
    ag, ag_city, ag_note = agents(d["name"], d["country"])
    return dict(destination=d, visa=visa(d), places=places(d), agents=ag, agents_city=ag_city, agents_note=ag_note, hotel_contacts=hotel_contacts(d["name"]),
                bracket=[max(round(t - half), 0), round(t + half)], used_model=bool(n), cancel_risk=cancel_risk(hotel_type, adults, children, max(days - 1, 1), lead), **c)
