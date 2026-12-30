"""Public operational feeds. Preserve the last successful observation on outages."""
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from html.parser import HTMLParser
from scripts.live import OUT, TR, get

AFAD = "https://servisnet.afad.gov.tr/apigateway/deprem/apiv2/event/filter"
MGM = "https://servis.mgm.gov.tr/web/meteoalarm/today"
KGM = "https://www.kgm.gov.tr/Sayfalar/KGM/SiteTr/YolDanisma/TrafigeKapaliYollar.aspx"
EVENTS = "https://openapi.izmir.bel.tr/api/ibb/kultursanat/etkinlikler"


def earthquakes(now):
    end = now.astimezone(TR)
    events = {}
    for offset in range(7):
        stop = end - timedelta(days=offset)
        start = stop - timedelta(days=1)
        query = urlencode(dict(start=start.strftime("%Y-%m-%d %H:%M:%S"),
                               end=stop.strftime("%Y-%m-%d %H:%M:%S"), format="json"))
        for row in json.loads(get(AFAD + "?" + query)):
            lon, lat = float(row["longitude"]), float(row["latitude"])
            if 25 < lon < 45 and 35 < lat < 43:
                stamp = datetime.fromisoformat(row["date"])
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=TR)
                events[row["eventID"]] = [lon, lat, float(row["magnitude"]),
                                          round(stamp.timestamp()*1000), float(row["depth"])]
    return sorted(events.values(), key=lambda event: event[3])


class RoadTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cells = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cells = []
        if tag == "td":
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.cells.append(" ".join(" ".join(self.cell).split()))
            self.cell = None
        if tag == "tr" and len(self.cells) >= 10 and self.cells[0].isdigit():
            self.rows.append(self.cells[2:7])


def roads():
    table = RoadTable()
    table.feed(get(KGM))
    if not table.rows:
        raise ValueError("KGM tablosu boş veya biçim değişti")
    return table.rows


def collect():
    path = OUT / "signals.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    now = datetime.now(timezone.utc)
    for key, url, fetch in [
        ("afad", AFAD, lambda: earthquakes(now)),
        ("warnings", MGM, lambda: json.loads(get(MGM, headers={"Origin":"https://www.mgm.gov.tr"}))),
        ("roads", KGM, roads),
        ("events", EVENTS, lambda: json.loads(get(EVENTS)))
    ]:
        entry = state.setdefault(key, {})
        entry.update(source=url, checked_at=now.isoformat())
        try:
            rows = fetch()
            if not isinstance(rows, list):
                raise ValueError("Beklenmeyen veri")
            entry.update(data=rows, ok=True, fetched_at=now.isoformat())
            entry.pop("error", None)
        except Exception as exc:
            entry.update(ok=False, error=str(exc)[:160])
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


if __name__ == "__main__":
    collect()

