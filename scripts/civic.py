"""Weekly refresh of public provincial culture, safety and mapped mobility data."""
import csv
import io
import json
import re
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parents[1] / "docs" / "data"
VA = "https://veriatlasi.com/kultur-sanat/"
FM = "https://finansmeydani.com/veri/illere-gore-trafik-kazalari"
OSM = "https://download.geofabrik.de/europe/turkey-latest.osm.pbf"
USER_AGENT = "AcikSehir/3.0 (github.com/onurcan-b/acik-sehir)"
SOURCES = {
    "cinema": ("TÜİK / Veri Atlası · Sinema", VA+"sinema-salonu-sayisi", "annual"),
    "theatre": ("TÜİK / Veri Atlası · Tiyatro", VA+"tiyatro-salonu-sayisi", "annual"),
    "library": ("TÜİK / Veri Atlası · Halk kütüphanesi", VA+"halk-kutuphanesi-kullanici-sayisi", "annual"),
    "safety": ("TÜİK / Finans Meydanı · Trafik kazaları", FM, "annual"),
    "osm": ("OpenStreetMap / Geofabrik · Haritalanmış tesisler", "https://download.geofabrik.de/europe/turkey/", "weekly"),
}

def slug(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower().replace("ı","i")) if "a"<=c<="z")

def get(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=30) as r:
        data=r.read(3_000_001)
    if len(data)>3_000_000: raise ValueError("Unexpected response size")
    return data.decode("utf-8-sig")

class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables=[]; self.table=None; self.row=None; self.cell=None; self.caption=False
    def handle_starttag(self,tag,attrs):
        if tag=="table": self.table={"label":dict(attrs).get("aria-label",""),"rows":[]}
        elif self.table is not None:
            if tag=="caption": self.caption=True
            elif tag=="tr": self.row=[]
            elif tag in ("td","th") and self.row is not None: self.cell=[]
    def handle_data(self,data):
        if self.table is not None:
            if self.caption: self.table["label"]+=data
            elif self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if self.table is None: return
        if tag=="caption": self.caption=False
        elif tag in ("td","th") and self.cell is not None:
            self.row.append("".join(self.cell).strip()); self.cell=None
        elif tag=="tr" and self.row is not None: self.table["rows"].append(self.row); self.row=None
        elif tag=="table": self.tables.append(self.table); self.table=None

def culture_parse(body,ids):
    parser=TableParser(); parser.feed(body); rows={}; periods=set()
    for table in parser.tables:
        if not table["label"].startswith("İllere göre"): continue
        period=re.search(r"20\d{2}(?:/\d{2})?",table["label"])
        if not period: continue
        periods.add(period.group())
        for row in table["rows"]:
            if len(row)<3 or slug(row[1]) not in ids: continue
            key=slug(row[1]); val=row[2].replace(".","").replace(" ","")
            if key in rows or not val.isdigit(): raise ValueError("Invalid province count")
            rows[key]=int(val)
    if set(rows)!=ids or len(periods)!=1: raise ValueError("Incomplete provincial table")
    return periods.pop(),rows

def accident_parse(body,ids):
    rows={}
    for r in csv.DictReader(io.StringIO(body)):
        key=slug(r["İl"])
        if key not in ids or key in rows: raise ValueError("Invalid provincial accident row")
        rows[key]={"road_deaths":int(r["Ölü"]), "road_injuries":int(r["Yaralı"]),
                   "road_deaths_per_100k":float(r["100 bin kişide ölü"])}
        if min(rows[key].values())<0: raise ValueError("Negative count")
    if set(rows)!=ids: raise ValueError("Incomplete accident coverage")
    return rows

def enrich_counts(rows, profiles, key, rate, scale):
    total_pop=sum(p["population"] for p in profiles.values())
    result={i:{key:n,rate:round(n*scale/profiles[i]["population"],4)} for i,n in rows.items()}
    total=sum(rows.values()); result["tr"]={key:total,rate:round(total*scale/total_pop,4)}
    return result

def culture(key,profiles):
    period,rows=culture_parse(get(SOURCES[key][1]),set(profiles))
    fields={"cinema":("cinema_screens","cinema_per_100k",100000),
            "theatre":("theatre_halls","theatre_per_100k",100000),
            "library":("library_visits","library_per_1000",1000)}
    return period,enrich_counts(rows,profiles,*fields[key])

def safety(profiles):
    page=get(FM); m=re.search(r"(20\d{2}) yılında trafik kazalarında",page)
    if not m: raise ValueError("Publication year not found")
    rows=accident_parse(get(FM+".csv"),set(profiles))
    injury=enrich_counts({i:r["road_injuries"] for i,r in rows.items()},profiles,"road_injuries","road_injuries_per_100k",100000)
    death=enrich_counts({i:r["road_deaths"] for i,r in rows.items()},profiles,"road_deaths","road_deaths_per_100k",100000)
    result={i:{**death[i],**injury[i]} for i in death}
    return m.group(1),result

def osm(profiles):
    # Bulk public extract, not repeated Overpass requests. Count tagged nodes only;
    # named places/ways may be absent, and a mapped node is not service frequency.
    import osmium
    from shapely.geometry import shape, Point
    from shapely import make_valid
    from shapely.strtree import STRtree
    features=json.loads((OUT/"borders.json").read_text(encoding="utf-8"))["features"]
    ids=[f["properties"]["id"] for f in features]
    if set(ids)!=set(profiles): raise ValueError("Boundary mismatch")
    geoms=[make_valid(shape(f["geometry"])) for f in features]
    tree=STRtree(geoms); metrics=("osm_bus_stops","osm_rail_stops","osm_bicycle_parking","osm_park_nodes","osm_health_nodes","osm_culture_nodes")
    counts={i:{m:0 for m in metrics} for i in ids}
    class Handler(osmium.SimpleHandler):
        def node(self,n):
            tags=n.tags; keys=[]
            if tags.get("highway")=="bus_stop" or (tags.get("public_transport")=="platform" and tags.get("bus")=="yes"):
                keys.append("osm_bus_stops")
            if tags.get("railway") in ("station","halt","tram_stop"):
                keys.append("osm_rail_stops")
            if tags.get("amenity")=="bicycle_parking": keys.append("osm_bicycle_parking")
            if tags.get("leisure")=="park": keys.append("osm_park_nodes")
            if tags.get("amenity") in ("clinic","doctors","hospital","pharmacy"): keys.append("osm_health_nodes")
            if tags.get("amenity") in ("theatre","arts_centre","cinema","library") or tags.get("tourism") in ("museum","gallery"): keys.append("osm_culture_nodes")
            if not keys or not n.location.valid(): return
            p=Point(n.location.lon,n.location.lat)
            found=tree.query(p,predicate="covered_by")
            if len(found)==0: return
            i=ids[int(min(found))]
            for k in keys: counts[i][k]+=1
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/"turkey.osm.pbf"
        with urlopen(Request(OSM,headers={"User-Agent":USER_AGENT}),timeout=90) as r, target.open("wb") as file:
            size=0
            while chunk:=r.read(1024*1024):
                size+=len(chunk)
                if size>2_000_000_000: raise ValueError("OSM extract too large")
                file.write(chunk)
        if size<10_000_000: raise ValueError("OSM extract incomplete")
        Handler().apply_file(str(target),locations=False,filters=[osmium.filter.EntityFilter(osmium.osm.NODE),osmium.filter.KeyFilter("highway","public_transport","railway","amenity","leisure","tourism")])
        # Header date is the extract timestamp if provided; otherwise label download date.
        reader=osmium.io.Reader(str(target)); header=reader.header()
        stamp=header.get("osmosis_replication_timestamp"); reader.close()
    if sum(r["osm_bus_stops"] for r in counts.values())<1000: raise ValueError("Unexpectedly sparse OSM extract")
    result={i:{} for i in [*ids,"tr"]}
    for m in metrics:
        agg=enrich_counts({i:r[m] for i,r in counts.items()},profiles,m,m+"_per_100k",100000)
        for i,v in agg.items(): result[i].update(v)
    return (stamp or datetime.now(timezone.utc).isoformat())[:10],result

def due(prev,now):
    if prev.get("ok") and "osm_bus_stops" in prev.get("rows",{}).get("tr",{}) and "osm_health_nodes" not in prev["rows"]["tr"]: return True
    if not prev.get("checked_at"): return True
    return now-datetime.fromisoformat(prev["checked_at"])>=timedelta(days=7 if prev.get("ok") else 1)

def collect(skip_osm=False):
    path=OUT/"civic.json"
    old=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    profiles={p["id"]:p for p in json.loads((OUT/"provinces.json").read_text(encoding="utf-8"))}
    now=datetime.now(timezone.utc)
    def run(item):
        key,(name,source,cadence)=item; prev=old.get(key,{})
        if (key=="osm" and skip_osm) or not due(prev,now): return key,prev
        base=dict(prev,name=name,source=source,cadence=cadence,checked_at=now.isoformat())
        try:
            period,rows=(safety(profiles) if key=="safety" else osm(profiles) if key=="osm" else culture(key,profiles))
            if set(rows)!=set(profiles)|{"tr"} or prev.get("period","")>period: raise ValueError("Incomplete or older data")
            base.update(period=period,rows=rows,ok=True); base.pop("error",None)
            if prev.get("period")!=period or prev.get("rows")!=rows: base["fetched_at"]=now.isoformat()
        except Exception as e:
            base.update(ok=False,error=str(e)[:200])
        print("civic",key,base.get("ok"),base.get("period"),len(base.get("rows",{})),base.get("error",""),flush=True)
        return key,base
    with ThreadPoolExecutor(max_workers=5) as pool: result=dict(pool.map(run,SOURCES.items()))
    if result!=old:
        tmp=path.with_suffix(".tmp"); tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8"); tmp.replace(path)
    return result

if __name__=="__main__":
    import sys
    if "--needs-osm" in sys.argv:
        path=OUT/"civic.json"; old=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        print("yes" if due(old.get("osm",{}),datetime.now(timezone.utc)) else "no")
    else: collect("--skip-osm" in sys.argv)
