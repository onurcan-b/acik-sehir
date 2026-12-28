import json, math
from datetime import datetime, timezone, timedelta
from scripts.collect import OUT, fetch, atomic, TR, PROVINCES

stations = dict(zip(['istanbul','izmir','ankara','antalya','adana','samsun','trabzon','diyarbakir','erzurum','van'], 'LTFM LTBJ LTAC LTAI LTDB LTFH LTCG LTCC LTCE LTCI'.split()))
points = dict(zip(stations,[(41.01,28.98),(38.42,27.14),(39.93,32.86),(36.89,30.71),(37,35.32),(41.29,36.33),(41,39.72),(37.91,40.23),(39.9,41.27),(38.49,43.38)]))
names = dict(zip(stations,'İstanbul İzmir Ankara Antalya Adana Samsun Trabzon Diyarbakır Erzurum Van'.split()))
now=datetime.now(timezone.utc)
data=json.loads((OUT/'latest.json').read_text())
d={'cities':points,'names':names,'airports':{},'quakes':[],'errors':[],'time':now.isoformat()}
try:
    reports=fetch('https://aviationweather.gov/api/data/metar',{'ids':','.join(stations.values()),'format':'json'})
    for r in reports:
        if r['icaoId'] in stations.values() and isinstance(r.get('temp'),(int,float)) and abs(now.timestamp()-r['obsTime'])<10800:
            d['airports'][r['icaoId']]={'temp':r['temp'],'time':r['obsTime'],'lat':r['lat'],'lon':r['lon']}
    if not d['airports']: raise ValueError('empty')
except Exception as e:
    print(e);d['errors'].append('METAR')
try:
    feed=fetch('https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_week.geojson')
    for f in feed['features']:
        x,y,z=f['geometry']['coordinates'];p=f['properties']
        if 25<x<45 and 35<y<43 and p['mag'] is not None:
            d['quakes'].append([x,y,p['mag'],p['time'],z])
except Exception as e:
    print(e);d['errors'].append('USGS')
print('METAR',len(d['airports']),'USGS',len(d['quakes']))
d['stations']=stations
d['profiles']={p['id']:p for p in json.loads((OUT/'provinces.json').read_text(encoding='utf-8'))}
d['cities']={p['id']:[p['lat'],p['lon']] for p in d['profiles'].values()}
d['names']={p['id']:p['name'] for p in d['profiles'].values()}
from scripts.civic import collect
d['civic']=collect()
d['latest']={}
for r in data['recent']:
    d['latest'].setdefault(r['city'],{})[r['metric']]={k:r[k] for k in ('value','unit','hour_utc')}
atomic(OUT/'atlas.json',json.dumps(d,ensure_ascii=False,indent=2))
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="340" viewBox="0 0 1000 340" font-family="DejaVu Sans,sans-serif" fill="#ecf6fa"><rect width="1000" height="340" rx="18" fill="#102636"/>']
def label(x,y,t,size=16,color='#ecf6fa'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{t}</text>')
label(35,47,'AÇIK ŞEHİR   /   SON 48 SAAT',22)
label(710,47,now.astimezone(TR).strftime('%d.%m.%Y   %H:%M TRT'),17)
for i,(m,title,u) in enumerate([('temperature_2m','Sıcaklık','°C'),('pm2_5','PM2.5','µg/m³')]):
    x=40+i*485
    label(x,94,title,22)
    series=[[r for r in json.loads((OUT/'cities'/f'{c}.json').read_text(encoding='utf-8')) if r['metric']==m][-48:] for c in ('istanbul','izmir')]
    vals=[r['value'] for s in series for r in s]
    if not vals: continue
    for j in range(4):
        y=120+40*j
        svg.append(f'<path d="M{x} {y}h425" stroke="#304958"/>')
    for j,(s,color) in enumerate(zip(series,['#5fe2c9','#ffb76a'])):
        if not s: continue
        path=''
        for k,r in enumerate(s):
            t=datetime.fromisoformat(r['hour_utc'])
            a=x+425*(1-(now-t).total_seconds()/172800)
            b=240-120*(r['value']-min(vals))/max(.01,max(vals)-min(vals))
            path+=('M' if k==0 or (t-prev).total_seconds()>3600 else 'L')+f'{a:.1f} {b:.1f}'
            prev=t
        svg.append(f'<path d="{path}" stroke="{color}" stroke-width="3" fill="none"/>')
        label(x+215*j,278,names[s[-1]['city']]+'  '+str(s[-1]['value'])+' '+u,16,color)
label(40,316,'Open-Meteo · Copernicus CAMS   /   Şehir merkezi model değerleri',14,'#adc3cd')
atomic(OUT/'overview.svg',''.join(svg)+'</svg>')


# Cache open administrative geometry and retain 30 days of compact map frames.
import csv, urllib.request, unicodedata
geom=OUT/'borders.json'
if not geom.exists():
    base='https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/gbOpen/TUR/ADM1/geoBoundaries-TUR-ADM1'
    def read_geo(suffix):
        with urllib.request.urlopen(base+suffix,timeout=45) as response:
            return json.load(response)
    geo=read_geo('_simplified.geojson')
    def slug(s):
        return ''.join(c for c in unicodedata.normalize('NFD',s.lower().replace('ı','i')) if 'a'<=c<='z')
    ids=set(d['profiles'])
    def inside(ring,x,y):
        return sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0] for a,b in zip(ring,ring[1:]))%2
    for f in geo['features']:
        prop=f['properties']
        key=slug(prop.get('shapeName',''))
        if key not in ids:
            polys=f['geometry']['coordinates']
            if f['geometry']['type']=='Polygon':polys=[polys]
            matches=[i for i in ids if any(inside(poly[0],d['profiles'][i]['lon'],d['profiles'][i]['lat']) for poly in polys)]
            if len(matches)==1:key=matches[0]
            else:
                code=prop.get('shapeISO','')[-2:]
                if code.isdigit() and 1<=int(code)<=81:key=PROVINCES[int(code)-1]['id']
        if key not in ids:raise ValueError((prop,ids))
        ids.remove(key)
        f['properties']={'id':key}
    assert not ids and len(geo['features'])==81
    atomic(geom,json.dumps(geo,separators=(',',':')))
    print('Matched 81 provinces')
history=OUT/'frames.json'
frames=json.loads(history.read_text()) if history.exists() else {}
with (OUT/'panel.csv').open(encoding='utf-8-sig') as file:
    for row in csv.DictReader(file):
        t=row.pop('hour_utc');i=row.pop('city')
        frames.setdefault(t,{})[i]={k:float(v) for k,v in row.items() if v}
frames={t:frames[t] for t in sorted(frames) if now-timedelta(days=30)<=datetime.fromisoformat(t)<=now}
atomic(history,json.dumps(frames,separators=(',',':'),allow_nan=False))
