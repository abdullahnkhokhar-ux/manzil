"""One command to run everything:  python start.py
  - installs backend packages (first run only)
  - trains the models if models/price_factors.json is missing (or when you pass --train)
  - starts the backend (http://localhost:8000) and the frontend (http://localhost:5173)
Press Ctrl+C once to stop both.  Options: --train (retrain now)  --fast (quick training)  --no-install"""
import subprocess, sys, time, webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FRONT = ROOT / "frontend"
args = set(sys.argv[1:])
PY = sys.executable
WIN = sys.platform.startswith("win")

def run(cmd, cwd=ROOT, shell=False):
    print("\n>", cmd if isinstance(cmd, str) else " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=cwd, shell=shell)

# 1. packages
if "--no-install" not in args:
    if not (ROOT / ".deps_ok").exists():
        if run([PY, "-m", "pip", "install", "-r", "backend/requirements.txt"]) != 0: sys.exit("pip install failed")
        (ROOT / ".deps_ok").write_text("ok")
    if not (FRONT / "node_modules").exists():
        if run("npm install", FRONT, shell=True) != 0: sys.exit("npm install failed. Is Node.js installed?")

# 2. data check and training
raw = [p for p in (ROOT / "data" / "raw").glob("*.csv")]
print(f"\nFound {len(raw)} CSV file(s) in data/raw: {', '.join(p.name for p in raw) or 'none'}")
if "--train" in args or not (ROOT / "models" / "price_factors.json").exists():
    if not any("hotel_bookings" in p.name for p in raw):
        print("hotel_bookings.csv is not in data/raw, so training is skipped. The app will use default prices until you add it and run: python start.py --train")
    else:
        if run([PY, "backend/train.py"] + (["--fast"] if "--fast" in args else [])) != 0: print("Training failed. Fix the error above, then run: python start.py --train")

# 3. servers
procs = []
try:
    procs.append(subprocess.Popen([PY, "run_backend.py"], cwd=ROOT))
    time.sleep(2)
    procs.append(subprocess.Popen("npm run dev", cwd=FRONT, shell=True))
    time.sleep(4)
    webbrowser.open("http://localhost:5173")
    print("\nBackend: http://localhost:8000   Frontend: http://localhost:5173   (Ctrl+C to stop both)\n")
    while all(p.poll() is None for p in procs): time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    print("\nStopped.")
