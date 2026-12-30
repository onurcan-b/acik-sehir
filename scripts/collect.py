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
PROVINCES = [{"id":"adana","name":"Adana","lat":37.00167,"lon":35.32889,"population":2283609,"density":165,"year":2025},{"id":"adiyaman","name":"Adıyaman","lat":37.76441,"lon":38.27629,"population":617821,"density":84,"year":2025},{"id":"afyonkarahisar","name":"Afyonkarahisar","lat":38.75778,"lon":30.53861,"population":751808,"density":54,"year":2025},{"id":"agri","name":"Ağrı","lat":39.71861,"lon":43.05083,"population":491489,"density":44,"year":2025},{"id":"amasya","name":"Amasya","lat":40.6524,"lon":35.8288,"population":342242,"density":61,"year":2025},{"id":"ankara","name":"Ankara","lat":39.9199,"lon":32.8543,"population":5910320,"density":231,"year":2025},{"id":"antalya","name":"Antalya","lat":36.90812,"lon":30.69556,"population":2777677,"density":138,"year":2025},{"id":"artvin","name":"Artvin","lat":41.18333,"lon":41.81806,"population":167531,"density":23,"year":2025},{"id":"aydin","name":"Aydın","lat":37.8481,"lon":27.8453,"population":1172107,"density":144,"year":2025},{"id":"balikesir","name":"Balıkesir","lat":39.6472,"lon":27.8881,"population":1284517,"density":88,"year":2025},{"id":"bilecik","name":"Bilecik","lat":40.14306,"lon":29.97917,"population":228995,"density":55,"year":2025},{"id":"bingol","name":"Bingöl","lat":38.88611,"lon":40.50167,"population":282299,"density":35,"year":2025},{"id":"bitlis","name":"Bitlis","lat":38.4,"lon":42.10833,"population":360423,"density":43,"year":2025},{"id":"bolu","name":"Bolu","lat":40.67917,"lon":31.55833,"population":327173,"density":39,"year":2025},{"id":"burdur","name":"Burdur","lat":37.7203,"lon":30.2908,"population":277226,"density":39,"year":2025},{"id":"bursa","name":"Bursa","lat":40.1972,"lon":29.0622,"population":3263011,"density":302,"year":2025},{"id":"canakkale","name":"Çanakkale","lat":40.1555,"lon":26.4127,"population":573976,"density":58,"year":2025},{"id":"cankiri","name":"Çankırı","lat":40.5986,"lon":33.6192,"population":200549,"density":26,"year":2025},{"id":"corum","name":"Çorum","lat":40.5522,"lon":34.9539,"population":519590,"density":42,"year":2025},{"id":"denizli","name":"Denizli","lat":37.84,"lon":29.07,"population":1060975,"density":87,"year":2025},{"id":"diyarbakir","name":"Diyarbakır","lat":37.9136,"lon":40.2172,"population":1852356,"density":122,"year":2025},{"id":"edirne","name":"Edirne","lat":41.6769,"lon":26.5556,"population":422438,"density":69,"year":2025},{"id":"elazig","name":"Elazığ","lat":38.675,"lon":39.222,"population":605678,"density":65,"year":2025},{"id":"erzincan","name":"Erzincan","lat":39.747,"lon":39.491,"population":239625,"density":20,"year":2025},{"id":"erzurum","name":"Erzurum","lat":39.9086,"lon":41.2769,"population":736877,"density":29,"year":2025},{"id":"eskisehir","name":"Eskişehir","lat":39.7714,"lon":30.5183,"population":927956,"density":66,"year":2025},{"id":"gaziantep","name":"Gaziantep","lat":37.0594,"lon":37.3825,"population":2222415,"density":327,"year":2025},{"id":"giresun","name":"Giresun","lat":40.917,"lon":38.3874,"population":455074,"density":65,"year":2025},{"id":"gumushane","name":"Gümüşhane","lat":40.45972,"lon":39.47778,"population":138807,"density":21,"year":2025},{"id":"hakkari","name":"Hakkari","lat":37.57444,"lon":43.74083,"population":279681,"density":39,"year":2025},{"id":"hatay","name":"Hatay","lat":36.2025,"lon":36.1606,"population":1577531,"density":286,"year":2025},{"id":"isparta","name":"Isparta","lat":37.76472,"lon":30.55667,"population":445303,"density":50,"year":2025},{"id":"mersin","name":"Mersin","lat":36.8,"lon":34.6333,"population":1956428,"density":122,"year":2025},{"id":"istanbul","name":"İstanbul","lat":41.0136,"lon":28.955,"population":15754053,"density":2885,"year":2025},{"id":"izmir","name":"İzmir","lat":38.4244,"lon":27.1322,"population":4504185,"density":376,"year":2025},{"id":"kars","name":"Kars","lat":40.6078,"lon":43.0958,"population":268991,"density":26,"year":2025},{"id":"kastamonu","name":"Kastamonu","lat":41.3887,"lon":33.7827,"population":379934,"density":29,"year":2025},{"id":"kayseri","name":"Kayseri","lat":38.7205,"lon":35.4826,"population":1458991,"density":86,"year":2025},{"id":"kirklareli","name":"Kırklareli","lat":41.7333,"lon":27.2167,"population":379595,"density":59,"year":2025},{"id":"kirsehir","name":"Kırşehir","lat":39.1425,"lon":34.1709,"population":242777,"density":37,"year":2025},{"id":"kocaeli","name":"Kocaeli","lat":40.765278,"lon":29.940833,"population":2161171,"density":636,"year":2025},{"id":"konya","name":"Konya","lat":37.87444,"lon":32.49306,"population":2343409,"density":57,"year":2025},{"id":"kutahya","name":"Kütahya","lat":39.4242,"lon":29.9833,"population":570478,"density":49,"year":2025},{"id":"malatya","name":"Malatya","lat":38.3502,"lon":38.3167,"population":755854,"density":62,"year":2025},{"id":"manisa","name":"Manisa","lat":38.6144,"lon":27.4292,"population":1477756,"density":111,"year":2025},{"id":"kahramanmaras","name":"Kahramanmaraş","lat":37.5753,"lon":36.9228,"population":1146278,"density":81,"year":2025},{"id":"mardin","name":"Mardin","lat":37.31306,"lon":40.735,"population":903576,"density":103,"year":2025},{"id":"mugla","name":"Muğla","lat":37.217,"lon":28.367,"population":1099547,"density":87,"year":2025},{"id":"mus","name":"Muş","lat":38.7333,"lon":41.4911,"population":389127,"density":47,"year":2025},{"id":"nevsehir","name":"Nevşehir","lat":38.625,"lon":34.7122,"population":320150,"density":58,"year":2025},{"id":"nigde","name":"Niğde","lat":37.91583,"lon":34.69361,"population":374492,"density":52,"year":2025},{"id":"ordu","name":"Ordu","lat":40.983,"lon":37.883,"population":768087,"density":131,"year":2025},{"id":"rize","name":"Rize","lat":41.02472,"lon":40.52222,"population":346947,"density":90,"year":2025},{"id":"sakarya","name":"Sakarya","lat":40.783,"lon":30.4,"population":1123693,"density":233,"year":2025},{"id":"samsun","name":"Samsun","lat":41.2903,"lon":36.3336,"population":1392403,"density":143,"year":2025},{"id":"siirt","name":"Siirt","lat":37.925,"lon":41.9458,"population":332369,"density":58,"year":2025},{"id":"sinop","name":"Sinop","lat":42.02667,"lon":35.15111,"population":225848,"density":39,"year":2025},{"id":"sivas","name":"Sivas","lat":39.75056,"lon":37.015,"population":631401,"density":22,"year":2025},{"id":"tekirdag","name":"Tekirdağ","lat":40.9778,"lon":27.5183,"population":1208441,"density":195,"year":2025},{"id":"tokat","name":"Tokat","lat":40.3223,"lon":36.5582,"population":614141,"density":61,"year":2025},{"id":"trabzon","name":"Trabzon","lat":41.005,"lon":39.7225,"population":823323,"density":178,"year":2025},{"id":"tunceli","name":"Tunceli","lat":39.1064,"lon":39.5472,"population":85083,"density":11,"year":2025},{"id":"sanliurfa","name":"Şanlıurfa","lat":37.15833,"lon":38.79167,"population":2265800,"density":118,"year":2025},{"id":"usak","name":"Uşak","lat":38.67778,"lon":29.40417,"population":374405,"density":67,"year":2025},{"id":"van","name":"Van","lat":38.49417,"lon":43.38,"population":1112013,"density":53,"year":2025},{"id":"yozgat","name":"Yozgat","lat":39.82083,"lon":34.80833,"population":413208,"density":30,"year":2025},{"id":"zonguldak","name":"Zonguldak","lat":41.45639,"lon":31.79861,"population":585203,"density":175,"year":2025},{"id":"aksaray","name":"Aksaray","lat":38.37417,"lon":34.02889,"population":441136,"density":58,"year":2025},{"id":"bayburt","name":"Bayburt","lat":40.2597,"lon":40.2278,"population":82836,"density":22,"year":2025},{"id":"karaman","name":"Karaman","lat":37.1819,"lon":33.2181,"population":262355,"density":30,"year":2025},{"id":"kirikkale","name":"Kırıkkale","lat":39.84,"lon":33.50528,"population":282830,"density":59,"year":2025},{"id":"batman","name":"Batman","lat":37.887,"lon":41.132,"population":662626,"density":148,"year":2025},{"id":"sirnak","name":"Şırnak","lat":37.52,"lon":42.459,"population":573666,"density":81,"year":2025},{"id":"bartin","name":"Bartın","lat":41.63444,"lon":32.3375,"population":206663,"density":89,"year":2025},{"id":"ardahan","name":"Ardahan","lat":41.11111,"lon":42.70222,"population":90392,"density":18,"year":2025},{"id":"igdir","name":"Iğdır","lat":39.92083,"lon":44.04444,"population":205071,"density":56,"year":2025},{"id":"yalova","name":"Yalova","lat":40.65502,"lon":29.27693,"population":311635,"density":390,"year":2025},{"id":"karabuk","name":"Karabük","lat":41.20488,"lon":32.62768,"population":249614,"density":60,"year":2025},{"id":"kilis","name":"Kilis","lat":36.717,"lon":37.117,"population":157363,"density":111,"year":2025},{"id":"osmaniye","name":"Osmaniye","lat":37.075,"lon":36.25,"population":564123,"density":170,"year":2025},{"id":"duzce","name":"Düzce","lat":40.8417,"lon":31.1583,"population":415622,"density":167,"year":2025}]
CITIES = {p["id"]: (p["lat"],p["lon"]) for p in PROVINCES}
WEATHER = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_direction_10m,uv_index,visibility"
AIR = "pm2_5,pm10,nitrogen_dioxide,european_aqi"
TRAFFIC = "https://api.ibb.gov.tr/tkmservices/api/TrafficData/v1/TrafficIndexHistory/48/H"
TRAFFIC_LIVE = "https://api.ibb.gov.tr/tkmservices/api/TrafficData/v1/TrafficIndex_Sc1_Cont"
FIELDS = ["city", "hour_utc", "metric", "value", "unit", "source", "collected_at_utc"]
UNITS = {"visibility":"m", "temperature_2m":"°C", "relative_humidity_2m":"%", "precipitation":"mm",
         "wind_speed_10m":"km/h", "pm2_5":"μg/m³", "pm10":"μg/m³",
         "nitrogen_dioxide":"μg/m³", "european_aqi":"index", "traffic_index":"index", "wind_direction_10m":"°", "uv_index":"index"}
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
    return parse_model(city,kind,now,data)
def parse_model(city,kind,now,data):
    metrics = WEATHER if kind=="weather" else AIR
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
    def parse(payload):
        if isinstance(payload,dict) and "TrafficIndex" in payload:
            payload=[payload]
        if not isinstance(payload,list): raise ValueError("expected IBB observations")
        result=[]
        for row in payload:
            if not isinstance(row,dict): continue
            value=row.get("TrafficIndex")
            if valid(value) and 0<=value<=100 and row.get("TrafficIndexDate"):
                t=hour(row["TrafficIndexDate"],TR)
                if now-timedelta(days=2)<=t<=hour(iso(now)):
                    result.append(observation("istanbul",t,"traffic_index",value,"ibb-traffic",now))
        if not result: raise ValueError("no recent timestamped IBB observations")
        return result
    try:
        return parse(requester(TRAFFIC))
    except Exception as history_error:
        try:
            return parse(requester(TRAFFIC_LIVE))
        except Exception as live_error:
            raise ValueError(f"IBB history: {history_error}; live: {live_error}") from live_error
def atomic(path, content):
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(content,encoding="utf-8")
    temp.replace(path)
def key(r):
    return r["city"],r["hour_utc"],r["metric"],r["source"]
def aggregate(metric,values):
    if metric=="wind_direction_10m":
        y=mean(math.sin(math.radians(v)) for v in values);x=mean(math.cos(math.radians(v)) for v in values)
        return round(math.degrees(math.atan2(y,x))%360,3) if math.hypot(x,y)>1e-8 else None
    return round(sum(values) if metric=="precipitation" else max(values) if metric=="uv_index" else mean(values),3)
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
    import io, gzip
    # Active window stays small; older observations are saved by UTC month.
    cutoff=now-timedelta(days=14)
    expired={}
    for r in records:
        if datetime.fromisoformat(r["hour_utc"])<cutoff: expired.setdefault(r["hour_utc"][:7],[]).append(r)
    for month,old in expired.items():
        path=out/"archive"/(month+".csv.gz");path.parent.mkdir(exist_ok=True)
        historic={}
        if path.exists():
            with gzip.open(path,"rt",encoding="utf-8",newline="") as f:historic={key(r):r for r in csv.DictReader(f)}
        for r in old:historic.setdefault(key(r),r)
        tmp=io.StringIO();w=csv.DictWriter(tmp,fieldnames=FIELDS,lineterminator="\n");w.writeheader();w.writerows(sorted(historic.values(),key=key))
        temp=path.with_suffix(".tmp");temp.write_bytes(gzip.compress(tmp.getvalue().encode(),mtime=0));temp.replace(path)
    records=[r for r in records if datetime.fromisoformat(r["hour_utc"])>=cutoff]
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
            "hour_count":len(v),"value":aggregate(m,v)}
           for (c,d,m,s),v in sorted(groups.items())]
    atomic(out/"daily.json",json.dumps(daily,ensure_ascii=False,indent=2))
    per_city={c:[] for c in CITIES};newest={}
    for r in recent:
        per_city.setdefault(r["city"],[]).append(r);newest[(r["city"],r["metric"],r["source"])]=r
    (out/"cities").mkdir(exist_ok=True)
    for c,series in per_city.items(): atomic(out/"cities"/(c+".json"),json.dumps(series,ensure_ascii=False,separators=(",",":")))
    atomic(out/"latest.json",json.dumps({"generated_at_utc":iso(now),"total_observations":len(records),"sources":status,"recent":list(newest.values())},ensure_ascii=False,separators=(",",":")))
def main():
    now=datetime.now(timezone.utc)
    rows=[];status=[]
    from concurrent.futures import ThreadPoolExecutor
    items=list(CITIES.items())
    jobs=[(items[i:i+10],kind) for i in range(0,len(items),10) for kind in ("weather","air")]
    def execute(job):
        batch,kind=job
        base="https://api.open-meteo.com/v1/forecast" if kind=="weather" else "https://air-quality-api.open-meteo.com/v1/air-quality"
        metrics=WEATHER if kind=="weather" else AIR
        try:
            data=fetch(base,{"latitude":",".join(str(p[0]) for _,p in batch),"longitude":",".join(str(p[1]) for _,p in batch),"hourly":metrics,"timezone":"UTC","past_days":2,"forecast_days":1})
            if isinstance(data,dict):data=[data]
            if len(data)!=len(batch):raise ValueError("unexpected batch length")
        except Exception as e:
            return [([],{"city":city,"source":kind,"ok":False,"error":str(e)[:180]}) for city,_ in batch]
        result=[]
        for (city,_),payload in zip(batch,data):
            try:
                new=parse_model(city,kind,now,payload);result.append((new,{"city":city,"source":kind,"ok":True,"rows":len(new)}))
            except Exception as e:result.append(([],{"city":city,"source":kind,"ok":False,"error":str(e)[:180]}))
        return result
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(execute,jobs):
            for new,state in batch:rows.extend(new);status.append(state);print(state,flush=True)
    try:
        new=traffic_rows(now);rows.extend(new);status.append({"city":"istanbul","source":"traffic","ok":True,"rows":len(new)})
    except Exception as e:status.append({"city":"istanbul","source":"traffic","ok":False,"error":str(e)[:180]})
    if not rows: raise SystemExit("No live data; refusing to publish an empty update")
    write_outputs(rows,status,now)
if __name__=="__main__": main()
