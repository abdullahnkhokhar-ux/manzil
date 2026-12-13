"""Writes data_profile.txt: for every CSV in data/raw, the number of rows, each column with its type and an example value, and 3 sample rows.
It contains no secrets and is small, so you can attach it in the chat to let the loaders and models be matched to your real files.
Run from the manzil folder:  python backend/profile_data.py"""
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
out = []
for p in sorted(RAW.glob("*.csv")):
    try:
        with p.open("rb") as f: rows = sum(1 for _ in f) - 1
        d = pd.read_csv(p, nrows=3000, encoding="utf-8-sig", encoding_errors="ignore", on_bad_lines="skip", low_memory=False)
        out.append(f"\n=== {p.name}  ({rows} rows, {p.stat().st_size / 1e6:.1f} MB)")
        for c in d.columns:
            ex = d[c].dropna().astype(str).head(1).tolist(); ex = (ex[0][:60] if ex else "")
            out.append(f"  {c!s:40} {str(d[c].dtype):10} nulls={int(d[c].isna().sum()):5}  e.g. {ex}")
        out.append("  sample rows:")
        for r in d.head(3).astype(str).itertuples(index=False): out.append("   | " + " | ".join(v[:25] for v in r)[:400])
    except Exception as e:
        out.append(f"\n=== {p.name}  could not be read: {e!r}")
text = "\n".join(out); (ROOT / "data_profile.txt").write_text(text, encoding="utf-8"); print(text); print(f"\nSaved {ROOT / 'data_profile.txt'}  - attach this file in the chat.")
