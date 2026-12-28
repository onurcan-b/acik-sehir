const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs');
const {create,themes,specs,civicKeys}=require('../docs/scores.js');
const read=p=>fs.readFileSync(p,'utf8'),json=p=>JSON.parse(read(p));
const profiles=Object.fromEntries(json('docs/data/provinces.json').map(p=>[p.id,p]));
const social=json('docs/data/social.json'),civic=json('docs/data/civic.json'),basket=json('docs/data/basket.json');
const t='2026-12-28T13:00:00Z',weather={pm2_5:10,pm10:20,nitrogen_dioxide:15,temperature_2m:20,relative_humidity_2m:50,wind_speed_10m:5,precipitation:0,uv_index:1};
const frames={[t]:Object.fromEntries(Object.keys(profiles).map(i=>[i,weather]))};
test('province source coverage and national controls',()=>{
 for(const key of ['cinema','theatre','library','safety'])assert.equal(Object.keys(civic[key].rows).length,82,key);
 for(const [key,val] of [['cinema','cinema_screens'],['theatre','theatre_halls'],['library','library_visits'],['safety','road_deaths']]){
  assert.equal(civic[key].rows.tr[val],Object.entries(civic[key].rows).filter(([id])=>id!=='tr').reduce((s,[,v])=>s+v[val],0));
 }
 if(civic.osm?.period)assert.equal(Object.keys(civic.osm.rows).length,82);
});
test('all seven themes, disjoint inputs and weights',()=>{
 assert.equal(themes.length,7);
 const keys=themes.flatMap(k=>specs[k].map(a=>a[0]));
 assert.equal(new Set(keys).size,keys.length);
 for(const k of themes)assert(Math.abs(specs[k].reduce((s,a)=>s+a[1],0)-1)<1e-10);
 const model=create({profiles,social,civic,frames});
 assert(model.active.length>=6);
 if(civic.osm?.period)assert.equal(model.active.length,7);
 const values=model.active.map(k=>model.score('izmir',k,t));assert(values.every(Number.isFinite));
 assert(Math.abs(model.overall('izmir',t)-values.reduce((s,n)=>s+n,0)/values.length)<1e-10);
 assert.equal(model.overall('izmir',t),model.overall('izmir',t,Object.fromEntries(themes.map(k=>[k,1]))));
 assert.equal(model.overall('izmir',t,{culture:100}),model.score('izmir','culture',t));
 assert(Object.keys(profiles).every(i=>Number.isFinite(model.overall(i,t))));
});
test('missing source uniformly excluded, missing hourly metric not zero',()=>{
 const model=create({profiles,social,civic:{...civic,osm:{}},frames});
 assert(!model.active.includes('mobility'));assert.equal(model.score('izmir','mobility',t),null);
 assert(Number.isFinite(model.overall('izmir',t)));
 const missing=create({profiles,social,civic,frames:{[t]:{izmir:{...weather,pm2_5:null}}}});
 assert.equal(missing.overall('izmir',t),null);
});
test('directions and common inflation penalty',()=>{
 const model=create({profiles,social,civic,frames}),penalized=create({profiles,social,civic,frames,basketPenalty:()=>5});
 assert.equal(penalized.score('izmir','living',t),Math.max(0,model.score('izmir','living',t)-5));
 assert.equal(penalized.score('izmir','structural',t),model.score('izmir','structural',t));
 const env=specs.environment[0][2],temp=specs.comfort[0][2];assert(env(10)>env(30));assert(temp(21)>temp(40));
});
test('existing Açık Sepet acceleration calculation',()=>{
 const h=read('docs/index.html'),a=h.indexOf('let basket={rows:[]}, basketDays={};'),b=h.indexOf('let fitWeights=',a);
 const code=h.slice(a,b).replace('let basket={rows:[]}, basketDays={};','let basket=data, basketDays=Object.fromEntries(data.rows.map(r=>[r.date,r]));');
 const x=new Function('data',code+';return {basketStats,basketAt,setDays:x=>{basketDays=x}}')(basket);
 const d='2026-12-28',days={[d]:{index:110,coverage:.9},'2026-11-28':{index:103,coverage:.9},'2026-10-29':{index:100,coverage:.9}};
 x.setDays(days);assert(x.basketStats(d).penalty>0);
 days[d].index=106;assert.equal(x.basketStats(d).penalty,0);
 days[d].index=110;days[d].coverage=.5;assert.equal(x.basketStats(d).penalty,null);
 assert.equal(x.basketAt('2027-01-03T13:00:00Z'),null);
});

test('temperature range is symmetric and personal preference does not mutate public score',()=>{
 const {temperatureScore}=require('../docs/scores.js');assert.equal(temperatureScore(19),100);assert.equal(temperatureScore(23),100);assert.equal(temperatureScore(14),80);assert.equal(temperatureScore(28),80);assert.equal(temperatureScore(48),0);assert.equal(temperatureScore(17,'cool'),100);assert.equal(temperatureScore(25,'warm'),100);
 const model=create({profiles,social,civic,frames});const baseline=model.overall('izmir',t);const weighted={comfort:1};assert.equal(model.overall('izmir',t,weighted,'balanced'),model.score('izmir','comfort',t));assert(model.overall('izmir',t,weighted,'balanced')>model.overall('izmir',t,weighted,'warm'));assert.equal(model.overall('izmir',t),baseline);assert(Number.isFinite(model.overall('tr',t,weighted,'cool')));
});
