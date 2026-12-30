"""Independent, keyless live sources. Never turn unpublished data into a zero."""
import csv, io, json, math, unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median, mean
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parents[1] / "docs" / "data"
TR = ZoneInfo("Europe/Istanbul")
FUEL = "https://guncelakaryakitfiyatlari.com/veri/iller.csv"
PHARM = "https://eczaneadresi.com/api/public/v1/duty-pharmacies"
AIR = "https://sim.csb.gov.tr/Services/GetAirQualityStations?type=0"
FIRE = "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Europe_24h.csv"
WATER = "https://openapi.izmir.bel.tr/api/izsu/arizakaynaklisukesintileri"

def get(url, data=None, headers=None):
    req = Request(url, data=None if data is None else urlencode(data).encode(), headers={"User-Agent":"AcikSehir (github.com/onurcan-b/acik-sehir)", **(headers or {})})
    with urlopen(req, timeout=12) as res:
        return res.read().decode("utf-8-sig")

def slug(s):
    return "".join(c for c in unicodedata.normalize("NFKD",str(s).lower().replace("ı","i")) if not unicodedata.combining(c)).strip()

def ts(s, tz=timezone.utc):
    d = datetime.fromisoformat(s.replace("Z","+00:00"))
    return d.replace(tzinfo=tz) if d.tzinfo is None else d

def finite(x):
    try:
        n = float(x)
        return n if math.isfinite(n) and n >= 0 else None
    except (ValueError,TypeError):
        return None

def fuel(text, ids):
    vals = defaultdict(list)
    for r in csv.DictReader(io.StringIO(text)):
        city = "istanbul" if r["il_kodu"] in ("341","342") else slug(r["il"])
        if city not in ids: continue
        prices = {k:finite(r[c]) for k,c in [("fuel_petrol","benzin_tl"),("fuel_diesel","motorin_tl"),("fuel_lpg","lpg_tl")]}
        if not all(x is not None and x>0 for x in prices.values()): continue
        datetime.fromisoformat(r["yururluk"])
        vals[city].append((prices,r["yururluk"]))
    if set(vals)!=set(ids) or len(vals["istanbul"])!=2 or any(len(v)!=1 for k,v in vals.items() if k!="istanbul"):
        raise ValueError("incomplete or duplicate province prices")
    rows={i:{**{k:round(mean(r[0][k] for r in v),2) for k in v[0][0]}, "period":min(r[1] for r in v)} for i,v in vals.items()}
    return rows, min(r["period"] for r in rows.values())

def pharmacy(payload, day, pop):
    if payload.get("date") != day or payload.get("published") is not True: return None
    total=payload.get("total")
    if type(total) is not int or total<0 or payload.get("status") not in ("ok","official_empty"): return None
    if payload["status"]=="official_empty" and total!=0: return None
    return {"duty_pharmacies":total,"duty_pharmacies_per_100k":round(total*100000/pop,2),"period":day,"observed_at":payload.get("dataSource",{}).get("fetchedAt")}

def pharmacies(profiles, now, old):
    day=now.astimezone(TR).date().isoformat()
    rows={i:r for i,r in old.items() if r.get("period")==day}
    missing=[i for i in profiles if i not in rows]
    def one(i):
        try: return i,pharmacy(json.loads(get(PHARM+"?"+urlencode({"city":i,"limit":1}))),day,profiles[i]["population"])
        except Exception: return i,None
    with ThreadPoolExecutor(max_workers=4) as ex:
        # Probe major cities before a full sweep; avoid hammering the API before daily publication.
        probe=[i for i in ("istanbul","ankara","izmir","bursa","antalya") if i in missing]
        for i,r in ex.map(one,probe):
            if r is not None: rows[i]=r
        if rows:
            for i,r in ex.map(one,[i for i in missing if i not in probe]):
                if r is not None: rows[i]=r
    if "izmir" in profiles and "izmir" not in rows:
        try:
            url = "https://openapi.izmir.bel.tr/api/ibb/nobetcieczaneler"
            published = json.loads(get(url))
            names = {(r["Adi"],r.get("Adres")) for r in published if r["Tarih"][:10] == day}
            if names:
                rows["izmir"] = {"period":day,"observed_at":now.isoformat(),"source":url,
                                 "duty_pharmacies":len(names),"duty_pharmacies_per_100k":round(100000*len(names)/profiles["izmir"]["population"],2)}
        except (OSError,ValueError,TypeError,KeyError):
            pass
    if not rows: raise ValueError("daily official lists pending or unavailable")
    return rows,day

def air(payload, ids, now):
    vals=defaultdict(lambda:defaultdict(list)); dates=defaultdict(list)
    for s in payload["objects"]:
        city=slug(s.get("City_Title",""))
        if city not in ids: continue
        v=s.get("Values") or {}
        try: t=ts(v.get("Date") or s["LastDataDate"],TR)
        except (ValueError,TypeError,KeyError): continue
        if not now-timedelta(hours=6)<=t<=now+timedelta(minutes=10): continue
        for key,source in [("observed_pm25","PM25"),("observed_pm10","PM10"),("observed_no2","NO2")]:
            x=finite(v.get(source))
            if x is not None:
                vals[city][key].append(x); dates[city].append(t)
    rows={i:{**{k:round(median(v),2) for k,v in data.items()},**{k+"_stations":len(v) for k,v in data.items()},"period":max(dates[i]).isoformat()} for i,data in vals.items()}
    if "izmir" in profiles and "izmir" not in rows:
        try:
            url = "https://openapi.izmir.bel.tr/api/ibb/nobetcieczaneler"
            published = json.loads(get(url))
            names = {(r["Adi"],r.get("Adres")) for r in published if r["Tarih"][:10] == day}
            if names:
                rows["izmir"] = {"period":day,"observed_at":now.isoformat(),"source":url,
                                 "duty_pharmacies":len(names),"duty_pharmacies_per_100k":round(100000*len(names)/profiles["izmir"]["population"],2)}
        except (OSError,ValueError,TypeError,KeyError):
            pass
    if not rows: raise ValueError("no fresh station measurements")
    return rows,max(r["period"] for r in rows.values())

def inside_ring(x,y,ring):
    inside=False
    for a,b in zip(ring,ring[1:]+ring[:1]):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]: inside=not inside
    return inside

def fire(text, features, now):
    regions=[]
    for f in features:
        g=f["geometry"]; polys=[g["coordinates"]] if g["type"]=="Polygon" else g["coordinates"]
        for poly in polys:
            xx,yy=zip(*[(p[0],p[1]) for p in poly[0]])
            regions.append((f["properties"]["id"],(min(xx),min(yy),max(xx),max(yy)),poly))
    rows={f["properties"]["id"]:{"thermal_anomalies":0} for f in features}
    seen=set(); times=[]
    for r in csv.DictReader(io.StringIO(text)):
        t=ts(r["acq_date"]+"T"+r["acq_time"].zfill(4)[:2]+":"+r["acq_time"].zfill(4)[2:]+":00")
        times.append(t)
        if not now-timedelta(hours=24)<=t<=now or r["confidence"].lower() not in ("nominal","high"): continue
        x,y=float(r["longitude"]),float(r["latitude"])
        key=(x,y,t)
        if key in seen: continue
        seen.add(key)
        for i,(l,b,rr,top),poly in regions:
            if l<=x<=rr and b<=y<=top and inside_ring(x,y,poly[0]) and not any(inside_ring(x,y,h) for h in poly[1:]):
                rows[i]["thermal_anomalies"]+=1; break
    if not times or not now-timedelta(hours=18)<=max(times)<=now+timedelta(minutes=10):
        raise ValueError("satellite feed stale or empty")
    for r in rows.values(): r["period"]=max(times).isoformat()
    return rows,max(times).isoformat()

def water(payload, now):
    if not isinstance(payload,list) or any(not isinstance(r,dict) or not any(k.lower() in ("ilceadi","kesintiid","ilce") for k in r) for r in payload):
        raise ValueError("unexpected water outage response")
    return {"izmir":{"water_outages":len(payload),"period":now.isoformat()}},now.isoformat()

def main():
    profiles={p["id"]:p for p in json.loads((OUT/"provinces.json").read_text(encoding="utf-8"))}
    features=json.loads((OUT/"borders.json").read_text(encoding="utf-8"))["features"]
    path=OUT/"live.json"; state=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    now=datetime.now(timezone.utc)
    sources=[
        ("fuel","Güncel Akaryakıt Fiyatları",FUEL,24,3,lambda old:fuel(get(FUEL),profiles)),
        ("pharmacy","Eczane Adresi · TİTCK","https://eczaneadresi.com/api-docs",24,3,lambda old:pharmacies(profiles,now,old)),
        ("measured_air","UHKİA · istasyon ölçümleri","https://sim.csb.gov.tr/Services/AirQuality",1,3,lambda old:air(json.loads(get(AIR,{"Location":"","Date":""},{"Referer":"https://sim.csb.gov.tr/Services/AirQuality","Origin":"https://sim.csb.gov.tr","X-Requested-With":"XMLHttpRequest","Accept":"application/json"})),profiles,now)),
        ("thermal","NASA FIRMS · NOAA-20 VIIRS", "https://firms.modaps.eosdis.nasa.gov/",3,3,lambda old:fire(get(FIRE),features,now)),
        ("water","İZSU · arıza kaynaklı su kesintileri",WATER,1,3,lambda old:water(json.loads(get(WATER)),now))]
    def run(spec):
        key,name,source,cadence,retry,fn=spec
        prev=state.get(key,{}); check=prev.get("checked_at")
        delay=cadence if prev.get("ok") else retry
        if key=="pharmacy" and prev.get("period")!=now.astimezone(TR).date().isoformat() and prev.get("ok"): delay=0
        if check and now-ts(check)<timedelta(hours=delay): return key,prev
        result={**prev,"name":name,"source":source,"cadence_hours":cadence,"checked_at":now.isoformat()}
        try:
            rows,period=fn(prev.get("rows",{}))
            complete=key!="pharmacy" or len(rows)==len(profiles)
            result.update(rows=rows,period=period,fetched_at=now.isoformat(),ok=complete)
            result.pop("error",None)
            if not complete: result["error"]="Partial daily coverage; retry scheduled"
        except Exception as e:
            result.update(ok=False,error=str(e)[:160])
        print(key,"OK" if result.get("ok") else result.get("error"),len(result.get("rows",{})),flush=True)
        return key,result
    with ThreadPoolExecutor(max_workers=5) as executor:
        state=dict(executor.map(run,sources))
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(path)

if __name__=="__main__": main()
