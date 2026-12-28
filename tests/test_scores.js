const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs');
const read=p=>fs.readFileSync(p,'utf8'),json=p=>JSON.parse(read(p));
const h=read('docs/index.html');
const profiles=Object.fromEntries(json('docs/data/provinces.json').map(p=>[p.id,p]));
const social=json('docs/data/social.json'),data=json('docs/data/basket.json');
const slice=(a,b)=>h.slice(h.indexOf(a),h.indexOf(b,h.indexOf(a)));
const code=slice('let basket={rows:[]}, basketDays={};','function renderFit').replace('let basket={rows:[]}, basketDays={};','let basket=data, basketDays=Object.fromEntries(data.rows.map(r=>[r.date,r]));')+'\n'+slice('let social={};','function socialStamp').replace('let social={};','let social=socialData;')+'\n'+slice('function sample(','function stop()');
const calc=new Function('profiles','socialData','data',`const scores=['pulseScore','environment','comfort'],clip=n=>Math.min(1,Math.max(0,n)),annual=k=>false,frames={'2026-12-28T13:00:00Z':Object.fromEntries(Object.keys(profiles).map(i=>[i,{pm2_5:10,pm10:20,nitrogen_dioxide:15,temperature_2m:20,wind_speed_10m:5,precipitation:0,uv_index:1}]))};${code};return {valueAt,basketAt,setDays:x=>{basketDays=x},basketStats,fitComponents}`);
test('four themes, equal personal weights, national mean',()=>{
 const x=calc(profiles,social,data),t='2026-12-28T13:00:00Z',a=['living','structural','environment','comfort'].map(k=>x.valueAt('izmir',k,t));
 assert(a.every(Number.isFinite));
 assert.equal(x.valueAt('izmir','pulseScore',t),a.reduce((s,n)=>s+n,0)/4);
 assert.equal(x.valueAt('izmir','pulseScore',t),x.valueAt('izmir','personalFit',t));
 assert.equal(Object.keys(x.fitComponents(t)).length,81);
});
test('acceleration only and minimum coverage',()=>{
 const x=calc(profiles,social,data),d='2026-12-28',days={[d]:{index:110,coverage:.9},'2026-11-28':{index:103,coverage:.9},'2026-10-29':{index:100,coverage:.9}};
 x.setDays(days);assert(x.basketStats(d).penalty>0);
 days[d].index=106;assert.equal(x.basketStats(d).penalty,0);
 days[d].index=110;days[d].coverage=.5;assert.equal(x.basketStats(d).penalty,null);
 assert.equal(x.basketAt('2027-01-03T13:00:00Z'),null);
});
