"""Refresh national indicators while retaining the last valid source snapshot."""
import argparse
import csv
import io
import json
import math
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parents[1] / "docs/data/national.json"
EMBER = "https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_monthly_lower.csv"
EVDS = "https://evds3.tcmb.gov.tr/igmevdsmis-dis/"
CARD_SERIES = "TP.KKHARTUT.KT1"
CARD_CSV = "https://finansmeydani.com/veri/kart-harcamalari.csv"
MONTHS = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
FUELS = {"Coal": "coal", "Gas": "gas", "Hydro": "hydro", "Wind": "wind", "Solar": "solar",
         "Bioenergy": "bioenergy", "Other renewables": "otherRenewables", "Other fossil": "otherFossil"}


def download(url, headers=None):
    with urlopen(Request(url, headers=headers or {}), timeout=55) as response:
        payload = response.read(64_000_001)
    if len(payload) > 64_000_000:
        raise ValueError("Source response exceeds limit")
    return payload.decode("utf-8-sig")


def number(raw):
    if raw in (None, ""):
        return None
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("Non-finite source value")
    return value


def electricity():
    rows = {}
    labels = {"Demand": "demand", "Total generation": "generation", "Renewables": "renewables", **FUELS}
    for row in csv.DictReader(io.StringIO(download(EMBER), newline="")):
        if row["ISO 3 code"] != "TUR" or row["Electricity source"] not in labels:
            continue
        period = date.fromisoformat(row["Date"])
        if period.day != 1 or period > date.today():
            continue
        entry = rows.setdefault(period.isoformat(), {"period": period.isoformat()})
        source = row["Electricity source"]
        field = "Share of generation (%)" if source == "Renewables" else "Generation (TWh)"
        value = number(row[field])
        if value is not None:
            entry[labels[source]] = value
        if source == "Demand":
            entry["demandYoY"] = number(row["Generation YoY change (%)"])
        if source == "Total generation":
            entry["intensity"] = number(row["Emissions intensity (gCO2e/kWh)"])
    return [entry for _, entry in sorted(rows.items())
            if entry.get("generation", 0) > 0 and entry.get("demand", 0) > 0][-36:]


def cards(key):
    end = date.today()
    start = end - timedelta(days=365)
    query = f"series={CARD_SERIES}&startDate={start:%d-%m-%Y}&endDate={end:%d-%m-%Y}&type=json"
    values = {}
    for row in json.loads(download(EVDS + query, {"key": key}))["items"]:
        value = number(row[CARD_SERIES.replace(".", "_")])
        if value is not None and value > 0:
            period = datetime.strptime(row["Tarih"], "%d-%m-%Y").date()
            if period <= end:
                values[period.isoformat()] = value / 1_000_000
    return [{"period": period, "spending": value} for period, value in sorted(values.items())]


def public_cards():
    rows = {}
    headers = {"User-Agent": "AcikSehir/1.0 (github.com/onurcan-b/acik-sehir)", "Accept": "text/csv"}
    for row in csv.DictReader(io.StringIO(download(CARD_CSV, headers))):
        day, month, year = row["Hafta"].split()
        period = date(int(year), MONTHS.index(month) + 1, int(day))
        value = number(row["Milyar TL"])
        if row["Kaynak"] != "TCMB" or period > date.today() or value is None or value <= 0:
            continue
        rows[period.isoformat()] = {"period": period.isoformat(), "spending": value}
    return [entry for _, entry in sorted(rows.items())][-60:]


def update(state, name, loader, now, force, provider=None):
    source = state.setdefault(name, {})
    checked = source.get("checked")
    interval = timedelta(hours=24 if source.get("status") == "ok" else 6)
    if not force and checked and source.get("provider") == provider and now - datetime.fromisoformat(checked) < interval:
        return
    try:
        rows = loader()
        if len(rows) < 12:
            raise ValueError("Insufficient source history")
        previous = source.get("rows", [])
        if previous and rows[-1]["period"] < previous[-1]["period"]:
            raise ValueError("Source returned older data")
        source.update(rows=rows, status="ok", successful=now.isoformat())
        if provider:
            source["provider"] = provider
    except (OSError, ValueError, KeyError) as error:
        source["status"] = "unavailable"
        print(f"{name}: source refresh failed ({type(error).__name__})")
    source["checked"] = now.isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    now = datetime.now(timezone.utc).replace(microsecond=0)
    update(state, "electricity", electricity, now, args.force)
    key = os.getenv("EVDS_API_KEY")
    if key:
        update(state, "cards", lambda: cards(key), now, args.force, "evds")
    else:
        update(state, "cards", public_cards, now, args.force, "finansmeydani")
    content = json.dumps(state, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temporary = OUT.with_suffix(".tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(OUT)


if __name__ == "__main__":
    main()
