"""Collect hourly city data; preserve gaps and source provenance."""
import csv
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "data"
TR = ZoneInfo("Europe/Istanbul")
CITIES = {"istanbul": (41.0082, 28.9784), "izmir": (38.4237, 27.1428)}
WEATHER = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m"
AIR = "pm2_5,pm10,nitrogen_dioxide,european_aqi"
TRAFFIC = "https://api.ibb.gov.tr/tkmservices/api/TrafficData/v1/TrafficIndexHistory/48/H"
FIELDS = ["city", "hour_utc", "metric", "value", "unit", "source", "collected_at_utc"]
UNITS = {"temperature_2m":"°C", "relative_humidity_2m":"%", "precipitation":"mm",
         "wind_speed_10m":"km/h", "pm2_5":"μg/m³", "pm10":"μg/m³",
         "nitrogen_dioxide":"μg/m³", "european_aqi":"index", "traffic_index":"index"}
def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
def fetch(url, params=None):
    if params: url += "?" + urlencode(params)
    req = Request(url, headers={"User-Agent":"AcikSehir/0.1 (github.com/onurcan-b/acik-sehir)", "Accept":"application/json"})
    with urlopen(req, timeout=30) as resp:
        return json.load(resp)
def hour(value, tz=timezone.utc):
    dt = datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None: dt = dt.replace(tzinfo=tz)
    return dt.astimezone(timezone.utc).replace(minute=0,second=0,microsecond=0)
def valid(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def observation(city,t,metric,value,source,now):
    return dict(zip(FIELDS,[city,iso(t),metric,value,UNITS[metric],source,iso(now)]))
def model_rows(city, coords, kind, now, requester=fetch):
    base = "https://api.open-meteo.com/v1/forecast" if kind=="weather" else "https://air-quality-api.open-meteo.com/v1/air-quality"
    metrics = WEATHER if kind=="weather" else AIR
    data = requester(base, {"latitude":coords[0],"longitude":coords[1],"hourly":metrics,"timezone":"UTC","past_days":2,"forecast_days":1})
    source = "open-meteo-weather" if kind=="weather" else "open-meteo-cams"
    series = data["hourly"]; times = series["time"]
    rows = []
    for metric in metrics.split(","):
        values = series[metric]
        if len(values)!=len(times): raise ValueError("unexpected series length")
        for t,x in zip(times,values):
            timestamp=hour(t)
            if now-timedelta(days=2)<=timestamp<=hour(iso(now)) and valid(x):
                rows.append(observation(city,timestamp,metric,x,source,now))
    if not rows: raise ValueError("empty series")
    return rows
def traffic_rows(now, requester=fetch):
    payload = requester(TRAFFIC)
    if not isinstance(payload,list): raise ValueError("expected IBB list")
    result=[]
    for row in payload:
        value=row.get("TrafficIndex")
        if valid(value) and 0<=value<=100:
            t=hour(row["TrafficIndexDate"],TR)
            if now-timedelta(days=2)<=t<=hour(iso(now)):
                result.append(observation("istanbul",t,"traffic_index",value,"ibb-traffic",now))
    if not result: raise ValueError("no recent IBB observations")
    return result
def atomic(path, content):
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(content,encoding="utf-8")
    temp.replace(path)
def key(r):
    return r["city"],r["hour_utc"],r["metric"],r["source"]
def write_outputs(rows, status, now, out=OUT):
    out.mkdir(parents=True,exist_ok=True)
    file=out/"hourly.csv"
    merged={}
    if file.exists():
        with file.open(encoding="utf-8",newline="") as f:
            for r in csv.DictReader(f):
                r["value"]=float(r["value"])
                merged[key(r)]=r
    for r in rows: merged.setdefault(key(r),r) # preserve first collected model vintage
    records=sorted(merged.values(),key=key)
    import io
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=FIELDS,lineterminator="\n")
    writer.writeheader();writer.writerows(records)
    atomic(file,buf.getvalue())
    # Research-friendly wide panel, joining by city and UTC hour.
    panel={}
    for r in records:
        panel.setdefault((r["city"],r["hour_utc"]),{})[r["metric"]]=r["value"]
    wide=io.StringIO()
    columns=["city","hour_utc",*UNITS]
    wide_writer=csv.DictWriter(wide,fieldnames=columns,lineterminator="\n")
    wide_writer.writeheader()
    for (city,t),metrics in sorted(panel.items()):
        wide_writer.writerow({"city":city,"hour_utc":t,**metrics})
    atomic(out/"panel.csv",wide.getvalue())
    recent=[r for r in records if datetime.fromisoformat(r["hour_utc"])>=now-timedelta(days=14)]
    groups={}
    for r in records:
        day=datetime.fromisoformat(r["hour_utc"]).astimezone(TR).date().isoformat()
        groups.setdefault((r["city"],day,r["metric"],r["source"]),[]).append(r["value"])
    daily=[{"city":c,"date":d,"metric":m,"source":s,"unit":UNITS[m],
            "hour_count":len(v),"value":round(sum(v) if m=="precipitation" else mean(v),3)}
           for (c,d,m,s),v in sorted(groups.items())]
    atomic(out/"daily.json",json.dumps(daily,ensure_ascii=False,indent=2))
    atomic(out/"latest.json",json.dumps({"generated_at_utc":iso(now),"total_observations":len(records),"sources":status,"recent":recent},ensure_ascii=False,separators=(",",":")))
def main():
    now=datetime.now(timezone.utc)
    rows=[];status=[]
    jobs=[(city,kind,lambda c=city,p=coords,k=kind:model_rows(c,p,k,now))
          for city,coords in CITIES.items() for kind in ("weather","air")]
    jobs.append(("istanbul","traffic",lambda:traffic_rows(now)))
    for city,kind,run in jobs:
        try:
            new=run();rows.extend(new);status.append({"city":city,"source":kind,"ok":True,"rows":len(new)})
        except Exception as exc:
            status.append({"city":city,"source":kind,"ok":False,"error":type(exc).__name__+": "+str(exc)[:180]})
        print(status[-1],flush=True)
    if not rows: raise SystemExit("No live data; refusing to publish an empty update")
    write_outputs(rows,status,now)
    # Both model sources must work for both cities; IBB is independently monitored.
    if any(not s["ok"] and s["source"]!="traffic" for s in status):
        raise SystemExit("Required model source failed")
if __name__=="__main__": main()
