const fs = require('node:fs');
const {createHash}=require('node:crypto');
const scoring = require('../docs/scores.js');
const dir = 'docs/data/';
const read = name => JSON.parse(fs.readFileSync(dir + name + '.json', 'utf8'));
const profiles = Object.fromEntries(read('provinces').map(p => [p.id, p]));
const social = read('social'), civic = read('civic'), frames = read('frames');
const basket = Object.fromEntries(read('basket').rows.map(row => [row.date,row]));
const stamp = Object.keys(frames).sort().at(-1);
const time = Date.parse(stamp);
function basketPenalty(t) {
  for(let lag=0; lag<=2; lag++){
    const [now,prev,older]=[0,30,60].map(days=>basket[new Date(Date.parse(t)+10800000-(days+lag)*86400000).toISOString().slice(0,10)]);
    if(!now)continue;
    if(!prev||!older||Math.min(now.coverage,prev.coverage,older.coverage)<.7)return null;
    const rate=100*(now.index/prev.index-1), prior=100*(prev.index/older.index-1);
    return Math.min(10,2*Math.max(0,Math.min(rate,rate-prior)));
  }
  return null;
}
const reference=read('score-reference');
const model=scoring.create({profiles,social,civic,frames,reference,signals:read("signals"),live:read("live"),basketPenalty});
const history=fs.existsSync(dir+'score-history.json')?read('score-history'):{};
const ids=Object.keys(profiles);
const published=(source,t)=>Date.parse(source?.fetched_at)<=Date.parse(t);
const eligible=(theme,t)=>{
  if(theme==='living')return ['labor','rent_regions'].every(k=>published(social[k],t))&&basketPenalty(t)!=null;
  if(theme==='structural')return ['health','schools'].every(k=>published(social[k],t));
  if(theme==='culture')return ['cinema','theatre','library'].every(k=>published(civic[k],t));
  if(theme==='mobility')return published(civic.osm,t);
  if(theme==='safety')return published(civic.safety,t);
  return true;
};
const archiveModels=new Map();
function historicalModel(t){
  const hasOsm=published(civic.osm,t);
  if(!archiveModels.has(hasOsm)){
    archiveModels.set(hasOsm,scoring.create({
      profiles,social,civic:hasOsm?civic:{...civic,osm:{}},frames,reference,basketPenalty
    }));
  }
  return archiveModels.get(hasOsm);
}
const round=score=>Number.isFinite(score)?Number(score.toFixed(3)):null;
function snapshot(t,archived){
  const source=archived?historicalModel(t):model;
  const themes=scoring.themes;
  const rows={};
  for(const id of ids){
    const inputs=themes.map(theme=>{
      if(!source.active.includes(theme)||(archived&&!eligible(theme,t)))return null;
      const parts=source.breakdown(id,theme,t);
      return parts.every(p=>Number.isFinite(p.score))?parts.map(p=>p.key+':'+p.weight).join(','):null;
    });
    const values=themes.map((theme,i)=>inputs[i]?round(source.score(id,theme,t)):null);
    const complete=source.active.every(theme=>inputs[themes.indexOf(theme)]);
    const composite=complete&&(!archived||themes.every(theme=>eligible(theme,t)))?round(source.overall(id,t)):null;
    rows[id]=[composite,...values,[composite==null?null:inputs.join('|'),...inputs]];
  }
  const scores=Array.from({length:8},(_,i)=>{
    const values=ids.map(id=>rows[id][i]).filter(Number.isFinite);
    return values.length?round(values.reduce((sum,v)=>sum+v,0)/values.length):null;
  });
  const signatures=Array.from({length:8},(_,i)=>{
    const covered=ids.filter(id=>rows[id][i]!=null);
    return covered.length?createHash('sha256').update(JSON.stringify(covered.map(id=>[id,rows[id][8][i]]))).digest('hex').slice(0,20):null;
  });
  rows.tr=[...scores,signatures];
  if(archived)rows.reconstructed=true;
  return rows;
}
for(const t of Object.keys(frames).sort()){
  if(time-Date.parse(t)<=30*86400000&&!(t in history))history[t]=snapshot(t,t!==stamp);
}
for(const t of Object.keys(history))if(time-Date.parse(t)>30*86400000)delete history[t];
fs.writeFileSync(dir+'score-history.json',JSON.stringify(history));

