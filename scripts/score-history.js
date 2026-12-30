const fs = require('node:fs');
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
const rows={};
for(const id of [...Object.keys(profiles),'tr']){
  rows[id]=[model.overall(id,stamp),...scoring.themes.map(theme=>model.score(id,theme,stamp))]
    .map(score=>Number.isFinite(score)?Number(score.toFixed(3)):null);
}
history[stamp]??=rows;
for(const t of Object.keys(history))if(time-Date.parse(t)>30*86400000)delete history[t];
fs.writeFileSync(dir+'score-history.json',JSON.stringify(history));

