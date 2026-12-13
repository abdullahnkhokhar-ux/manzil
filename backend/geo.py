"""Real distances between places: great-circle for planes, road routing for cars, the actual rail network for trains.
The city list (backend/cities.json) is built by backend/build_cities.py from GeoNames."""
import heapq, json, math
from functools import lru_cache
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
OSRM = ["https://router.project-osrm.org/route/v1/driving/{},{};{},{}?overview=false",
        "https://routing.openstreetmap.de/routed-car/route/v1/driving/{},{};{},{}?overview=false"]   # two public routing servers, tried in order


def hav(a, b):
    """Great-circle distance in km between two dicts with lat and lng."""
    r = math.pi / 180; dl = (b["lat"] - a["lat"]) * r; dn = (b["lng"] - a["lng"]) * r
    h = math.sin(dl / 2) ** 2 + math.cos(a["lat"] * r) * math.cos(b["lat"] * r) * math.sin(dn / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1.0, h)))


@lru_cache(maxsize=1)
def cities():
    p = HERE / "cities.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


# ---------- Pakistan rail network (main lines and the big branches). Distances are measured between stations, not guessed per trip.
RAIL_NODES = {
    "Karachi": (24.86, 67.01), "Hyderabad": (25.39, 68.37), "Nawabshah": (26.25, 68.40), "Rohri": (27.70, 68.87), "Rahim Yar Khan": (28.42, 70.30),
    "Bahawalpur": (29.40, 71.68), "Multan": (30.20, 71.47), "Khanewal": (30.30, 71.93), "Sahiwal": (30.67, 73.11), "Okara": (30.81, 73.45),
    "Lahore": (31.55, 74.34), "Gujranwala": (32.16, 74.19), "Wazirabad": (32.44, 74.12), "Gujrat": (32.57, 74.08), "Jhelum": (32.93, 73.73),
    "Gujar Khan": (33.25, 73.30), "Rawalpindi": (33.60, 73.05), "Attock": (33.77, 72.36), "Nowshera": (34.02, 71.98), "Peshawar": (34.01, 71.58),
    "Jacobabad": (28.28, 68.44), "Sibi": (29.55, 67.88), "Quetta": (30.19, 67.00), "Faisalabad": (31.42, 73.08), "Sialkot": (32.50, 74.52),
}
RAIL_EDGES = [("Karachi", "Hyderabad"), ("Hyderabad", "Nawabshah"), ("Nawabshah", "Rohri"), ("Rohri", "Rahim Yar Khan"), ("Rahim Yar Khan", "Bahawalpur"),
              ("Bahawalpur", "Multan"), ("Multan", "Khanewal"), ("Khanewal", "Sahiwal"), ("Sahiwal", "Okara"), ("Okara", "Lahore"), ("Lahore", "Gujranwala"),
              ("Gujranwala", "Wazirabad"), ("Wazirabad", "Gujrat"), ("Gujrat", "Jhelum"), ("Jhelum", "Gujar Khan"), ("Gujar Khan", "Rawalpindi"),
              ("Rawalpindi", "Attock"), ("Attock", "Nowshera"), ("Nowshera", "Peshawar"), ("Rohri", "Jacobabad"), ("Jacobabad", "Sibi"), ("Sibi", "Quetta"),
              ("Lahore", "Faisalabad"), ("Faisalabad", "Khanewal"), ("Wazirabad", "Sialkot")]
RAIL_WINDING = 1.08      # track is a little longer than the straight line between two stations
RAIL_ACCESS_KM = 30      # a city counts as served when a station is this close


def _node(name): la, lo = RAIL_NODES[name]; return dict(lat=la, lng=lo)


def rail_station(place):
    """Nearest station for a Pakistani place, or None when the place is not served by the rail network."""
    if place.get("country") != "Pakistan": return None
    best = min(RAIL_NODES, key=lambda n: hav(place, _node(n)))
    return best if hav(place, _node(best)) <= RAIL_ACCESS_KM else None


def rail_route(a, b):
    """Shortest path along the rail network: {km, stops} or None."""
    s, t = rail_station(a), rail_station(b)
    if not s or not t: return None
    if s == t: return dict(km=round(hav(a, b) * RAIL_WINDING, 1), stops=[s])
    g = {}
    for u, v in RAIL_EDGES:
        w = hav(_node(u), _node(v)) * RAIL_WINDING; g.setdefault(u, []).append((v, w)); g.setdefault(v, []).append((u, w))
    dist, prev, q = {s: 0.0}, {}, [(0.0, s)]
    while q:
        d, u = heapq.heappop(q)
        if u == t: break
        if d > dist.get(u, 1e18): continue
        for v, w in g.get(u, []):
            if d + w < dist.get(v, 1e18): dist[v] = d + w; prev[v] = u; heapq.heappush(q, (d + w, v))
    if t not in dist: return None
    path, u = [t], t
    while u != s: u = prev[u]; path.append(u)
    return dict(km=round(dist[t], 1), stops=path[::-1])


@lru_cache(maxsize=2048)
def _osrm(la1, lo1, la2, lo2):
    for url in OSRM:
        try:
            req = Request(url.format(lo1, la1, lo2, la2), headers={"User-Agent": "manzil-travel-app"})
            j = json.loads(urlopen(req, timeout=5).read().decode())
            if j.get("code") == "Ok": r = j["routes"][0]; return r["distance"] / 1000, r["duration"] / 3600
        except Exception: continue
    return None


def road_estimate(a, b):
    """Fast offline estimate: straight line x a detour factor (mountain roads wind more)."""
    k = hav(a, b); north = max(a["lat"], b["lat"]) > 34.3 and a.get("country") == "Pakistan"
    pk = a.get("country") == "Pakistan"; f = 1.6 if north else (1.4 if k < 600 else 1.25) if pk else 1.3   # Rawalpindi-Lahore: 258 km straight, about 375 km by road
    return dict(km=round(k * f, 1), hours=round(k * f / (45 if north else 65), 2), source=f"estimated (straight line x {f})")


def road_route(a, b, exact=True):
    """Driving distance in km and hours from real road routing. If that service is unreachable (or exact=False, used when
    ranking hundreds of cities), falls back to road_estimate and says so in 'source'."""
    r = _osrm(round(a["lat"], 3), round(a["lng"], 3), round(b["lat"], 3), round(b["lng"], 3)) if exact else None
    if r: return dict(km=round(r[0], 1), hours=round(r[1], 2), source="road routing")
    return road_estimate(a, b)


def air_route(a, b):
    k = hav(a, b); return dict(km=round(k, 1), hours=round(k / 800 + 0.75, 2), source="great-circle")


def route(mode, a, b, exact=True):
    """{km, hours, source, stops?} for one mode, or None when that mode cannot connect the two places."""
    if mode == "plane": return air_route(a, b)
    if mode == "car": return road_route(a, b, exact)
    if mode == "train":
        r = rail_route(a, b)
        return dict(km=r["km"], hours=round(r["km"] / 55 + 0.5, 2), source="rail network", stops=r["stops"]) if r else None


def rail_points(a, b):
    """Station coordinates along the route, for drawing it on the globe."""
    r = rail_route(a, b)
    return None if not r else dict(km=r["km"], stops=r["stops"], pts=[[*RAIL_NODES[n]] for n in r["stops"]])
