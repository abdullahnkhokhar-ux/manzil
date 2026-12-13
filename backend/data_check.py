"""Lists every file in data/raw, flags subfolders, and shows CSV columns without loading big files."""
from pathlib import Path
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

def check():
    items, warnings = [], []
    for p in sorted(RAW.rglob("*")):
        if p.name == ".gitkeep" or any(part.startswith(".") for part in p.relative_to(RAW).parts): continue
        if p.is_dir():
            warnings.append(f"Subfolder found: {p.relative_to(RAW)} - move its files into data/raw")
            continue
        info = {"file": p.name, "size_mb": round(p.stat().st_size / 1e6, 2), "columns": None}
        if p.suffix.lower() == ".csv":
            with p.open("r", encoding="utf-8", errors="ignore") as f:
                info["columns"] = f.readline().strip().split(",")
        if p.parent != RAW:
            warnings.append(f"{p.name} is not directly in data/raw")
        items.append(info)
    if not items: warnings.append("data/raw is empty - add your datasets")
    return {"files": items, "warnings": warnings}

if __name__ == "__main__":
    r = check()
    for i in r["files"]:
        print(f'{i["file"]:45} {i["size_mb"]:>9} MB  {(i["columns"] or [])[:6]}')
    for w in r["warnings"]: print("WARNING:", w)
