# Manzil
Put every dataset directly in `data/raw/` (no subfolders).

Run everything at once:  python start.py   (Windows: double-click start.bat)
   first run installs packages and trains; python start.py --train retrains; --fast for a quick training run

Check data:   python backend/data_check.py
Train models: python backend/train.py        (add --fast for a quick test run)
Backend:      pip install -r backend/requirements.txt && python run_backend.py   (run from the manzil folder)
Frontend:     cd frontend && npm install && npm run dev

## How prices and distances work
- Cities: `backend/cities.json` is a list of real cities (about 2,600, every country, 300+ in Pakistan). GPS only ever matches these, never district averages. Rebuild with `pip install geonamescache && python backend/build_cities.py`.
- Distances: plane = great circle; car = real road routing (OSRM), with a straight-line x detour fallback that is labelled "estimated"; train = shortest path on the Pakistan rail network in `backend/geo.py`.
- Hotel price = local price of the chosen tier (budget, business, resort, luxury) from Pakistan_Tourism_Hotels.csv  x  room, season, booking-lead and stay-length effects learned by `train.py` from hotel_bookings.csv (saved in `models/price_factors.json`). Abroad, the level is a labelled assumption table in `backend/trip.py`.
- Transport: fare curves in `backend/trip.py`, re-fitted by `train.py` from every `*transport*.csv` row (`models/transport_fit.json`). A listed fare for the exact city pair always wins.
