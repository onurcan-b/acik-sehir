"""Periodic, keyless provincial indicators. Keep last validated snapshot on outages."""
import csv
import html
import io
import json
import re
import subprocess
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlencode
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parents[1] / 'docs' / 'data'
MONTHS = ['ocak','subat','mart','nisan','mayis','haziran','temmuz','agustos','eylul','ekim','kasim','aralik']
HEALTH_HOME = 'https://sbsgm.saglik.gov.tr/'
HEALTH_FALLBACK = HEALTH_HOME + 'TR-114956/saglik-istatistikleri-yilligi-2024-yayinlanmistir.html'
MEB_HOME = 'https://sgb.meb.gov.tr/web/istatistik2.html'
MEB_FALLBACK = 'https://sgb.meb.gov.tr/istatistik_2026/resmi_istatistik2.html'
RENT_PDF = 'https://www.tcmb.gov.tr/wps/wcm/connect/8bbac42a-c854-4c58-8b0c-e7e55c35ec2d/KFE.pdf?MOD=AJPERES'
BETAM = 'https://betam.bahcesehir.edu.tr/'
LABOR_CSV = 'https://europemapped.com/data/tr-issizlik-orani/illere-gore.csv'


def slug(s):
    return ''.join(c for c in unicodedata.normalize('NFD', str(s).lower().replace('ı','i')) if 'a'<=c<='z')


def get(url, timeout=40, limit=45_000_000):
    with urlopen(Request(url, headers={'User-Agent':'AcikSehir/1.0 (public statistics; github.com/onurcan-b/acik-sehir)'}), timeout=timeout) as response:
        data = response.read(limit+1)
    if len(data)>limit: raise ValueError('Response too large')
    return data


def get_text(url):
    return get(url).decode('utf-8-sig',errors='replace')


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.link=None
    def handle_starttag(self, tag, attrs):
        if tag=='a': self.link=[dict(attrs).get('href',''),'']
    def handle_data(self, data):
        if self.link is not None: self.link[1]+=data
    def handle_endtag(self, tag):
        if tag=='a' and self.link is not None:
            self.links.append(self.link); self.link=None


def links(source, body):
    parser=Links(); parser.feed(body)
    return [(urljoin(source, href), text.strip()) for href,text in parser.links if href]


def pdf_text(url):
    data=get(url,timeout=65)
    if not data.startswith(b'%PDF'): raise ValueError('Not a PDF')
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'source.pdf'; f.write_bytes(data)
        return subprocess.check_output(['pdftotext','-layout',str(f),'-'],timeout=60).decode('utf-8')


def number(v):
    return float(v.replace('.','').replace(',','.'))


def validated(rows, ids, national=True):
    expected=set(ids)|({'tr'} if national else set())
    if set(rows)!=expected: raise ValueError(f'Coverage mismatch: missing {expected-set(rows)} extra {set(rows)-expected}')
    return rows


def health_parse(text, ids):
    known=set(ids)|{'turkiye'}
    names=[]; values=[]; periods=set()
    for page in text.split('\f'):
        m=re.search(r'Tablo\s+\d+\.\d+\.\s+İllere Göre Bazı Sağlık Göstergeleri,\s*(20\d\d)',page)
        if not m or not all(k in page for k in ['Hastane','Nitelikli','Hekimliği']):continue
        periods.add(m[1])
        for line in page.splitlines():
            tokens=list(re.finditer(r'(?<!\S)\d[\d.,]*(?!\S)',line))
            # The annual table wraps a few province labels to the adjacent line.
            label=slug(line.strip().split()[0]) if line.strip() else ''
            if label in known: names.append('tr' if label=='turkiye' else label)
            if len(tokens)==9:
                values.append([number(x[0]) for x in tokens])
    if len(names)!=82 or len(values)!=82 or len(periods)!=1 or len(set(names))!=82:
        raise ValueError(f'Health layout changed: {len(names)} names, {len(values)} rows')
    rows={i:{'hospitals':int(v[0]),'hospital_beds':int(v[1]),'beds_per_10k':v[2],'icu_beds_per_10k':v[6],'family_doctor_load':int(v[8])} for i,v in zip(names,values)}
    validated(rows,ids)
    # Cross-check the national control totals and every rate.
    if sum(v['hospitals'] for i,v in rows.items() if i!='tr')!=rows['tr']['hospitals'] or sum(v['hospital_beds'] for i,v in rows.items() if i!='tr')!=rows['tr']['hospital_beds']:
        raise ValueError('Health totals do not reconcile')
    if not all(0<v['beds_per_10k']<200 and 0<v['icu_beds_per_10k']<v['beds_per_10k'] and v['family_doctor_load']>0 for v in rows.values()):raise ValueError('Invalid health value')
    return periods.pop(),rows


def health(ids):
    candidates=[]
    for url,label in links(HEALTH_HOME,get_text(HEALTH_HOME)):
        m=re.search(r'Sağlık İstatistikleri Yıllığı (20\d\d)\s+Yayım?lanmıştır',label,re.I)
        if m:candidates.append((int(m[1]),url))
    candidates.append((2024,HEALTH_FALLBACK))
    year,url=max(candidates)
    files=[u for u,t in links(url,get_text(url)) if 'Türkçe' in t and 'Yıllığı' in t and '.pdf' in u.lower()]
    if not files:raise ValueError('Health yearbook PDF not found')
    period,rows=health_parse(pdf_text(files[0]),ids)
    if int(period)!=year:raise ValueError('Unexpected yearbook period')
    return period,rows,url,files[0]


def school_parse(text,ids):
    period=re.search(r"\b(20\d{2})\s*/\s*['’]?(\d{2})(?:\s|\b)",text)
    if not period:raise ValueError('School year missing')
    rows={}
    for line in text.splitlines():
        m=re.match(r'^\s*(?:TR[A-Z0-9]{3}\s+([\w.ÇĞİÖŞÜÂçğıöşüâ]+)|TR Türkiye)\s+([\d\s-]+)$',line)
        if not m:continue
        i=slug(m[1]) if m[1] else 'tr'
        i={'akarahisar':'afyonkarahisar','kmaras':'kahramanmaras','lsparta':'isparta'}.get(i,i)
        nums=m[2].split()
        if len(nums)!=25 or i not in set(ids)|{'tr'}:continue
        if i in rows:raise ValueError('Duplicate school row')
        v=[int(x) if x!='-' else None for x in nums]
        rows[i]={'primary_students_per_school':v[0],'middle_students_per_school':v[1],'primary_students_per_teacher':v[4],'middle_students_per_teacher':v[5],'basic_students_per_classroom':v[8],'high_students_per_teacher':v[11],'high_students_per_classroom':v[12]}
    validated(rows,ids)
    if not all(0<v['basic_students_per_classroom']<100 and 0<v['primary_students_per_teacher']<100 for v in rows.values()):raise ValueError('Invalid school ratios')
    return period[1]+'-20'+period[2],rows


def school_counts_parse(text,ids):
    rows={}
    for line in text.splitlines():
        m=re.match(r'^\s*(?:TR[A-Z0-9]{3}\s+([\w.ÇĞİÖŞÜÂçğıöşüâ]+)|TR Türkiye)\s+Toplam\s+(\d+(?: \d{3})*)\s{2,}',line)
        if not m:continue
        i=slug(m[1]) if m[1] else 'tr'
        i={'akarahisar':'afyonkarahisar','kmaras':'kahramanmaras','lsparta':'isparta'}.get(i,i)
        if i not in set(ids)|{'tr'} or i in rows:raise ValueError('Unexpected school count row')
        rows[i]=int(m[2].replace(' ',''))
    validated(rows,ids)
    if sum(v for i,v in rows.items() if i!='tr')!=rows['tr']:raise ValueError('School counts do not reconcile')
    return rows


def schools(ids):
    # Discover the current edition from MEB's maintained catalogue, rather than a hard-coded PDF.
    catalog=get_text(MEB_HOME)
    current=[u for u,t in links(MEB_HOME,catalog) if 'Yayını İncele' in t]
    editions=[]
    for news in current[:1]:
        body=get_text(news)
        editions.extend(u for u,t in links(news,body) if 'resmi_istatistik' in u and '/istatistik' in u)
        editions.extend(urljoin(news,u) for u in re.findall(r'<iframe[^>]+src="([^"]*resmi_istatistik[^"]+)"',body,re.I))
    editions.append(MEB_FALLBACK)
    url=editions[0]
    page=get_text(url)
    m=re.search(r'number:\s*"1\.12"[^{}]*?url\s*:\s*"([^"]+\.xls[x]?)"',page)
    if not m:raise ValueError('MEB table 1.12 not discovered')
    pdf=urljoin(url,re.sub(r'\.xlsx?$','.pdf',m[1]))
    period,rows=school_parse(pdf_text(pdf),ids)
    listed=re.search(r'Örgün Eğitim (20\d\d)[/-](20\d\d)',html.unescape(page))
    if listed and period!=listed[1]+'-'+listed[2]:raise ValueError('School period mismatch')
    urls=[]
    for table in ('2.5.a','2.5.b'):
        m=re.search(r'number:\s*"'+re.escape(table)+r'"[^{}]*?url\s*:\s*"([^"]+\.xls[x]?)"',page)
        if not m:raise ValueError('MEB school count table missing: '+table)
        urls.append(urljoin(url,re.sub(r'\.xlsx?$','.pdf',m[1])))
    with ThreadPoolExecutor(max_workers=2) as pool:
        counts=list(pool.map(lambda u:school_counts_parse(pdf_text(u),ids),urls))
    for i,r in rows.items():
        r.update(primary_schools=counts[0][i],middle_schools=counts[1][i],basic_schools=counts[0][i]+counts[1][i])
    return period,rows,url,pdf


def labor_parse(text,ids):
    allrows=list(csv.DictReader(io.StringIO(text)))
    period=max(r['period'] for r in allrows if r['series']=='provincial' and r['age']=='15+' and r['adjustment']=='annual')
    rows={}
    for r in allrows:
        if r['period']!=period or r['series']!='provincial' or r['age']!='15+' or r['adjustment']!='annual':continue
        i='tr' if r['geo_code']=='TR' else slug(r['area_name'])
        if i in rows:raise ValueError('Duplicate labor row')
        v={k:round(float(r[col]),1) for k,col in [('unemployment','rate'),('employment','employmentRate'),('participation','participationRate'),('unemployment_low','rateLower'),('unemployment_high','rateUpper')]}
        if not 0<=v['unemployment_low']<=v['unemployment']<=v['unemployment_high']<=100 or not 0<=v['employment']<=v['participation']<=100:raise ValueError('Invalid labor value')
        v['labor_caution']=r['rateFlag']=='caution'
        rows[i]=v
    return period,validated(rows,ids)


def labor(ids):
    period,rows=labor_parse(get_text(LABOR_CSV),ids)
    return period,rows,'https://europemapped.com/tr/issizlik-orani/illere-gore',LABOR_CSV


def rent_regions_parse(text,ids):
    cover=text.split('\f')[0]
    period=re.search(r'([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(20\d\d)',cover)
    if not period or slug(period[1]) not in MONTHS:raise ValueError('Rent index period missing')
    period=period[2]+'-'+str(MONTHS.index(slug(period[1]))+1).zfill(2)
    page=next((p for p in text.split('\f') if re.search(r'Grafik\s+8:',p) and 'Yeni Kiracı Kira Endeksi' in p),None)
    if not page:raise ValueError('Regional rent chart missing')
    chart=re.split(r'Grafik\s+8:',page,maxsplit=1)[1]
    # Match the published regional label(s) and chart value, including multi-line labels.
    known=set(ids)|{'turkiye'}
    rows={}; pending=[]; val=None
    def flush():
        nonlocal pending,val
        if not pending or val is None:return
        label=', '.join(x[1] for x in pending)
        for i,_ in pending:
            i='tr' if i=='turkiye' else i
            if i in rows:raise ValueError('Duplicate rent region member')
            rows[i]={'rent_inflation_yoy':val,'rent_region':label}
        pending=[];val=None
    for line in chart.splitlines():
        raw=line.strip()
        if not raw:
            flush();continue
        parts=re.split(r'\s{2,}',raw)
        found=[]
        for word in re.split(r',\s*|\s+',parts[0]):
            i=slug(word)
            if i in known:found.append((i,word.strip(',')))
        nums=re.findall(r'(?<!\d)-?\d+,\d+(?!\d)',raw)
        if len(nums)>1:continue # axis ticks
        if found:
            if val is not None and pending and not raw[0].isdigit():
                # Wrapped labels follow a number on its own line; otherwise a new label starts.
                if len(parts)>1 and nums:flush()
            pending.extend(found)
        if len(nums)==1:
            if val is not None:flush()
            val=number(nums[0])
    flush()
    validated(rows,ids)
    if not all(-100<v['rent_inflation_yoy']<500 for v in rows.values()):raise ValueError('Invalid rent growth')
    if len(set(v['rent_region'] for v in rows.values()))!=20:raise ValueError('Regional grouping changed')
    return period,rows


def rent_regions(ids):
    p,rows=rent_regions_parse(pdf_text(RENT_PDF),ids)
    return p,rows,'https://www.tcmb.gov.tr/',RENT_PDF


def betam_parse(post):
    text=html.unescape(re.sub(r'<[^>]+>',' ',post['content']['rendered']))
    sentences=re.split(r'(?<!\d)[.!?]\s+|\.(?=\s+[A-ZÇĞİÖŞÜ])',text)
    rows={}
    for s in sentences:
        if not all(x in slug(s) for x in ('istanbul','ankara','izmir','tl','kirafiyat')):
            # Some reports say "kiralık konut ilan m2 fiyatı" instead.
            if not all(x in slug(s) for x in ('istanbul','ankara','izmir','tl','fiyat')):continue
        for i,pat in [('tr',r'ülke genelinde|Türkiye genelinde'),('istanbul','İstanbul'),('ankara','Ankara'),('izmir','İzmir')]:
            m=re.search('(?:'+pat+r')[^\d]{0,20}(\d[\d.,]*)\s*TL',s,re.I)
            if m:rows[i]={'rent_per_m2':number(m[1])}
        if len(rows)==4:break
        rows={}
    if set(rows)!={'tr','istanbul','ankara','izmir'} or not all(10<v['rent_per_m2']<5000 for v in rows.values()):raise ValueError('BETAM rent summary changed')
    published=datetime.fromisoformat(post['date'])
    period=(published.replace(day=1)-timedelta(days=1)).strftime('%Y-%m')
    return period,rows


def rent_levels(ids):
    search=BETAM+'wp-json/wp/v2/search?'+urlencode({'search':'kiralık konut piyasası','per_page':20})
    hits=json.loads(get_text(search))
    for hit in hits:
        if 'sahibindexkiralikkonutpiyasasigorunumu' not in slug(hit['title']):continue
        post=json.loads(get_text(BETAM+'wp-json/wp/v2/posts/'+str(hit['id'])))
        period,rows=betam_parse(post)
        return period,rows,post['link'],post['link']
    raise ValueError('BETAM report not discovered')


SOURCES={
 'labor':(labor,7,'TÜİK / Europe Mapped','annual'),
 'health':(health,7,'Sağlık Bakanlığı','annual'),
 'schools':(schools,7,'Millî Eğitim Bakanlığı','annual'),
 'rent_regions':(rent_regions,1,'TCMB Yeni Kiracı Kira Endeksi','monthly'),
 'rent_levels':(rent_levels,1,'BETAM / sahibindex','monthly'),
}


def collect(force=False):
    path=OUT/'social.json'
    ids={p['id'] for p in json.loads((OUT/'provinces.json').read_text())}
    old=json.loads(path.read_text()) if path.exists() else {}
    now=datetime.now(timezone.utc)
    def run(item):
        key,(fn,days,name,cadence)=item
        prev=old.get(key,{})
        if not force and prev.get('checked_at'):
            interval=timedelta(days=days) if prev.get('ok') else timedelta(hours=6)
            if now-datetime.fromisoformat(prev['checked_at'])<interval:return key,prev
        base=dict(prev,name=name,cadence=cadence,check_days=days,checked_at=now.isoformat())
        try:
            period,rows,source,download=fn(ids)
            if prev.get('period','')>period:raise ValueError('Refusing older publication')
            base.update(period=period,rows=rows,source=source,download=download,ok=True)
            if prev.get('period')!=period or prev.get('rows')!=rows:base['fetched_at']=now.isoformat()
            base.pop('error',None)
        except Exception as e:
            base.update(ok=False,error=str(e)[:200])
        print('social',key,base['ok'],base.get('period'),len(base.get('rows',{})),base.get('error',''),flush=True)
        return key,base
    with ThreadPoolExecutor(max_workers=5) as pool:
        result=dict(pool.map(run,SOURCES.items()))
    if result!=old:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        tmp.replace(path)
    return result


if __name__=='__main__':
    import sys
    collect('--force' in sys.argv)
