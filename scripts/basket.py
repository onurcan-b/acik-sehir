"""Fetch the experimental Açık Sepet daily market-price index; retain last valid data."""
import csv
import io
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parents[1] / "docs" / "data" / "basket.json"
URL = "https://raw.githubusercontent.com/onurcan-b/acik-sepet/HEAD/data/v0.4/index.csv"
SOURCE = "https://github.com/onurcan-b/acik-sepet/blob/main/data/v0.4/index.csv"

def parse(text):
    rows, baselines = [], set()
    for r in csv.DictReader(io.StringIO(text)):
        d = date.fromisoformat(r["date"])
        value, coverage = float(r["index"]), float(r["coverage"])
        if not (math.isfinite(value) and value > 0 and 0 <= coverage <= 1):
            raise ValueError("Invalid index or coverage")
        if rows and d.isoformat() <= rows[-1]["date"]:
            raise ValueError("Duplicate or unordered dates")
        baselines.add(date.fromisoformat(r["baseline_date"]).isoformat())
        rows.append({"date": d.isoformat(), "index": value, "coverage": coverage})
    if not rows or len(baselines) != 1:
        raise ValueError("Empty series or inconsistent baseline")
    return baselines.pop(), rows

def collect():
    previous = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    checked = datetime.now(timezone.utc).isoformat()
    result = {k:v for k,v in previous.items() if k != "checked_at"}
    try:
        with urlopen(Request(URL, headers={"User-Agent": "AcikSehir/1.0"}), timeout=15) as response:
            payload = response.read(500001)
        if len(payload) > 500000:
            raise ValueError("Index response too large")
        baseline, rows = parse(payload.decode("utf-8-sig"))
        if previous.get("rows") and rows[-1]["date"] < previous["rows"][-1]["date"]:
            raise ValueError("Refusing shorter publication")
        result = {"source": SOURCE, "baseline_date": baseline, "rows": rows, "ok": True}
    except Exception as e:
        result.update(ok=False, error=str(e)[:200], source=SOURCE)
        print("Açık Sepet:", e)
    # Check hourly, avoid commits with only a changing timestamp within the same day.
    old_payload = {k:v for k,v in previous.items() if k != "checked_at"}
    if result != old_payload or previous.get("checked_at", "")[:10] != checked[:10]:
        result["checked_at"] = checked
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
        tmp.replace(OUT)

if __name__ == "__main__":
    collect()
