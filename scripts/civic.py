"""Independent civic feeds; preserve the last successful snapshot on outages."""
import csv, io, json, math, zipfile, unicodedata
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from scripts.collect import fetch, OUT, atomic
AFAD="https://servisnet.afad.gov.tr/apigateway/deprem/apiv2/event/filter"
IZ="https://openapi.izmir.bel.tr/api/"
DAM="https://acikveriwapi.izmir.bel.tr/AcikVeriIzsuApi/DamWaterStatus"
CKAN="https://acikveri.bizizmir.com/api/3/action/datastore_search"
GTFS="https://www.eshot.gov.tr/gtfs/bus-eshot-gtfs.zip"
def norm(k):
    return "".join(x for x in unicodedata.normalize("NFD",str(k).lower().replace("ı","i")) if x.isalnum() and not unicodedata.combining(x))
def num(x):
    try:
        n=float(str(x).replace(",","."))
        return n if math.isfinite(n) else None
    except (ValueError,TypeError): return None
def get(r,*keys):
    m={norm(k):v for k,v in r.items()}
    return next((m[norm(k)] for k in keys if norm(k) in m),None)
def records(x):
    if isinstance(x,list): return [r for r in x if isinstance(r,dict)]
    if isinstance(x,dict):
        for v in x.values():
            if isinstance(v,list): return records(v)
    raise ValueError("unexpected response")
def point(r):
    a=num(get(r,"Enlem","Latitude","lat"));b=num(get(r,"Boylam","Longitude","lon","lng"))
    if a is None or b is None:
        raw=str(get(r,"Koordinat") or "")
        import re
        m=re.findall(r"-?\d+\.\d+",raw)
        if len(m)==2:a,b=map(float,m)
    if a is not None and b is not None:
        if 25<a<40 and 35<b<43 and not (35<a<43 and 25<b<45):a,b=b,a
        if 35<a<43 and 25<b<45:return [a,b]
    return None
def parking():
    out=[]
    for r in records(fetch(IZ+"ibb/izum/otoparklar")):
        if not out: print("parking fields",list(r),flush=True)
        free=num(get(r,"Bos","BosAdet","BosSayisi","BosKapasite","BosAracSayisi","BosYerSayisi","BosArac","BosYer","BosParkYeri","BosParkSayisi"))
        occupied=num(get(r,"Dolu","DoluAdet","DoluSayisi","DoluKapasite","DoluAracSayisi","DoluArac","DoluYerSayisi"))
        cap=num(get(r,"Kapasite","ToplamKapasite","Toplam","ToplamAdet","OtoparkKapasitesi"))
        if cap is None and free is not None and occupied is not None: cap=free+occupied
        if free is None and cap is not None and occupied is not None: free=cap-occupied
        if free is not None and cap is not None and not 0<=free<=cap:free=cap=None
        name=get(r,"OtoparkAdi","OtoparkAd","Adi","Ad","Otopark","Name")
        if name:out.append({"name":str(name),"free":free,"capacity":cap,"point":point(r)})
    if not out: raise ValueError("no named parking records")
    return out
def rail():
    out=[]
    for r in records(fetch(IZ+"izban/istasyonlar")):
        name=get(r,"IstasyonAdi","Ad","Name")
        cap=num(get(r,"Kapasite"));free=num(get(r,"BisikletSayisi"))
        if cap is not None and free is not None and not 0<=free<=cap:free=None
        if name:out.append({"name":str(name),"free":free,"capacity":cap,"point":point(r)})
    if not out:raise ValueError("no station records")
    return out
def dams():
    out=[]
    try: raw=records(fetch(DAM))
    except Exception:
        raw=fetch(CKAN,{"resource_id":"5c2ad5b0-f681-45a6-b72c-170791ea8f50","limit":100})["result"]["records"]
    for r in raw:
        name=get(r,"BarajKuyuAdi");v=num(get(r,"DolulukOrani"))
        if name and v is not None and 0<=v<=100:out.append({"name":str(name),"percent":v,"date":get(r,"DurumTarihi"),"point":point(r)})
    if not out:raise ValueError("no dam levels")
    return out
def traffic_izmir():
    raw=fetch(CKAN,{"resource_id":"a3bd880f-dfc6-4f65-bbfd-5fcc998268c3","limit":100,"sort":"TARIH desc"})["result"]["records"]
    day=max(str(get(r,"TARIH"))[:10] for r in raw)
    out=[]
    for r in raw:
        v=num(get(r,"HIZ"))
        if str(get(r,"TARIH"))[:10]==day and v is not None and 0<=v<=150:
            out.append({"name":str(get(r,"BASLAMA"))+" → "+str(get(r,"BITIS")),"speed":v,"date":day,"hour":str(get(r,"SAAT"))})
    if not out:raise ValueError("no valid road speeds")
    return out
def afad():
    now=datetime.now(timezone.utc)
    raw=records(fetch(AFAD,{"start":(now-timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S"),"end":now.strftime("%Y-%m-%d %H:%M:%S"),"limit":1000}))
    out=[]
    for r in raw:
        lat=num(get(r,"latitude"));lon=num(get(r,"longitude"));mag=num(get(r,"magnitude"));dep=num(get(r,"depth"))
        try:
            t=datetime.fromisoformat(str(get(r,"date")).replace("Z","+00:00"))
            if t.tzinfo is None:t=t.replace(tzinfo=timezone.utc)
        except ValueError:continue
        if None not in (lat,lon,mag,dep) and 25<lon<45 and 35<lat<43 and now-timedelta(days=7)<=t<=now:
            out.append([lon,lat,mag,int(t.timestamp()*1000),dep])
    if not out and raw:raise ValueError("no valid AFAD records")
    return out
def gtfs():
    with urlopen(Request(GTFS,headers={"User-Agent":"AcikSehir/1.0"}),timeout=45) as r:
        content=r.read(60*1024*1024+1)
    if len(content)>60*1024*1024:raise ValueError("GTFS too large")
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        def rows(name):
            entry=next(x for x in z.namelist() if x.rsplit("/",1)[-1]==name)
            with z.open(entry) as f:return list(csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig")))
        result={key:len(rows(name)) for key,name in [("stops","stops.txt"),("routes","routes.txt"),("trips","trips.txt")]}
        if not all(result.values()):raise ValueError("empty GTFS")
        try:result["service_end"]=max(r["end_date"] for r in rows("calendar.txt"))
        except (StopIteration,ValueError,KeyError):pass
        return result
def collect():
    path=OUT/"civic.json"
    try:old=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):old={}
    now=datetime.now(timezone.utc)
    def run(job):
        key,source,url,fn=job
        prev=old.get(key,{})
        if key=="gtfs" and prev.get("checked_at") and now-datetime.fromisoformat(prev["checked_at"])<timedelta(days=1):return key,prev
        base=dict(prev,source=source,url=url,checked_at=now.isoformat())
        try:
            data=fn();base.update(ok=True,data=data,fetched_at=now.isoformat());base.pop("error",None)
        except Exception as e:base.update(ok=False,error=str(e)[:160])
        print("civic",key,base["ok"],len(base.get("data",[])),flush=True)
        return key,base
    jobs=[("afad","AFAD",AFAD,afad),("parking","İzmir BB / İZUM",IZ+"ibb/izum/otoparklar",parking),("rail","İzmir BB / İZBAN",IZ+"izban/istasyonlar",rail),("dam","İZSU",DAM,dams),("traffic_izmir","İZUM / Ana arterler",CKAN+"?resource_id=a3bd880f-dfc6-4f65-bbfd-5fcc998268c3",traffic_izmir),("gtfs","ESHOT GTFS",GTFS,gtfs)]
    with ThreadPoolExecutor(max_workers=5) as pool: data=dict(pool.map(run,jobs))
    atomic(path,json.dumps(data,ensure_ascii=False,indent=2))
    return data
