import math, numpy as np
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.data_check import check
from backend import trip, geo
from pydantic import BaseModel

class City(BaseModel):
    name: str; country: str; lat: float; lng: float
class PlanIn(BaseModel):
    origin: City; people: int = 1; budget_pp: float = 5000; scope: str = "country"; transport: str = "car"; days: int = 3; children: int = 0
class EstIn(BaseModel):
    origin: City; dest: City; adults: int = 2; children: int = 0; days: int = 3; transport: str = "car"; hotel: str = "standard"; room: str = "standard"; places: int = 0; month: str = "July"; lead: int = 30; rooms: int | None = None

def clean(o):
    """Make results JSON safe: numpy numbers become plain numbers and NaN becomes null."""
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, np.generic): o = o.item()
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)): return None
    return o

app = FastAPI(title="Manzil API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/api/health")
def health(): return {"status": "ok"}

@app.get("/api/data-check")
def data_check(): return check()

@app.get("/api/destinations")
def destinations(): return clean(trip.destinations())

@app.get("/api/places")
def places(name: str, country: str): return clean(trip.places(dict(name=name, country=country)))

@app.post("/api/plan")
def plan(b: PlanIn): return clean(trip.plan(b.origin.model_dump(), b.people, b.budget_pp, b.scope, b.transport, b.days, b.children))

@app.post("/api/estimate")
def estimate(b: EstIn): return clean(trip.estimate(b.origin.model_dump(), b.dest.model_dump(), b.adults, b.children, b.days, b.transport, b.hotel, b.room, b.places, b.month, b.lead, b.rooms))

@app.get("/api/insights")
def insights():
    import json; from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "models" / "metrics.json"
    return json.loads(p.read_text()) if p.exists() else {}

@app.get("/api/similar")
def similar(name: str, country: str): return clean(trip.similar(name, country))

@app.get("/api/search")
def search(q: str): return clean(trip.search(q))

@app.get("/api/rail-route")
def rail_route(lat1: float, lng1: float, c1: str, lat2: float, lng2: float, c2: str):
    """Stations along the real rail network between two places, for drawing the train path. ok=false when either end has no station."""
    r = geo.rail_points(dict(lat=lat1, lng=lng1, country=c1), dict(lat=lat2, lng=lng2, country=c2))
    return dict(ok=True, **r, hours=round(r["km"] / 55 + 0.5, 2)) if r else dict(ok=False)