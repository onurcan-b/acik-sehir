/* Açık Şehir v3 — transparent, shared scoring registry. */
(function(root,factory){const api=factory();if(typeof module==='object')module.exports=api;else root.CityScores=api})(typeof globalThis==='object'?globalThis:this,()=>{
 'use strict';
 const VERSION='4.0';
 const themes=['environment','comfort','living','structural','mobility','culture','safety'];
 const names={environment:'Çevre',comfort:'Dışarı çıkma konforu',living:'Yaşanabilirlik',structural:'Yapısal koşullar',mobility:'Ulaşım',culture:'Kültür ve sosyal yaşam',safety:'Güvenlik ve afet · pilot'};
 const civicKeys={cinema_screens:'cinema',cinema_per_100k:'cinema',theatre_halls:'theatre',theatre_per_100k:'theatre',library_visits:'library',library_per_1000:'library',road_deaths:'safety',road_injuries:'safety',road_deaths_per_100k:'safety',road_injuries_per_100k:'safety',osm_bus_stops:'osm',osm_rail_stops:'osm',osm_bicycle_parking:'osm',osm_park_nodes:'osm',osm_bus_stops_per_100k:'osm',osm_rail_stops_per_100k:'osm',osm_bicycle_parking_per_100k:'osm',osm_park_nodes_per_100k:'osm'};
 const clip=n=>Math.min(1,Math.max(0,n)), mean=a=>a.reduce((s,n)=>s+n,0)/a.length;
 // [raw key, weighting within theme, normalization]. Percentiles use all 81 provinces;
 // direct functions use fixed pilot thresholds, so hourly changes retain absolute meaning.
 const down=max=>x=>100*(1-clip(x/max)),target=(centre,span)=>x=>100*(1-clip(Math.abs(x-centre)/span));
 const temperatureRanges=Object.freeze({cool:Object.freeze([15,19]),balanced:Object.freeze([19,23]),warm:Object.freeze([23,27])});
 const temperatureScore=(x,preset='balanced')=>{const [lo,hi]=temperatureRanges[preset]||temperatureRanges.balanced;return 100*(1-clip(Math.max(lo-x,x-hi,0)/25))};
 const specs={
  environment:[['pm2_5',.5,down(50)],['pm10',.25,down(100)],['nitrogen_dioxide',.25,down(100)]],
  comfort:[['temperature_2m',.4,temperatureScore],['relative_humidity_2m',.15,target(50,50)],['wind_speed_10m',.15,down(50)],['precipitation',.2,down(4)],['uv_index',.1,down(10)]],
  living:[['unemployment',.2,-1],['employment',.2,1],['gdp_per_capita',.3,1],['rent_inflation_yoy',.3,down(60)]],
  structural:[['beds_per_10k',.15,1],['icu_beds_per_10k',.1,1],['family_doctor_load',.25,-1],['basic_students_per_classroom',.2,-1],['primary_students_per_teacher',.1,-1],['middle_students_per_teacher',.1,-1],['high_students_per_classroom',.1,-1]],
  mobility:[['osm_bus_stops_per_100k',.5,1],['osm_rail_stops_per_100k',.3,1],['osm_bicycle_parking_per_100k',.2,1]],
  culture:[['cinema_per_100k',1/3,1],['theatre_per_100k',1/3,1],['library_per_1000',1/3,1]],
  safety:[['road_deaths_per_100k',.6,-1],['road_injuries_per_100k',.4,-1]]
 };
 const socialKeys={unemployment:'labor',employment:'labor',beds_per_10k:'health',icu_beds_per_10k:'health',family_doctor_load:'health',basic_students_per_classroom:'schools',primary_students_per_teacher:'schools',middle_students_per_teacher:'schools',high_students_per_classroom:'schools',rent_inflation_yoy:'rent_regions'};
 function create({profiles,social,civic,frames,reference={},signals={},live={},basketPenalty=()=>null}){
  const ids=Object.keys(profiles),cache=new Map();
  function raw(id,key,t){if(civicKeys[key])return civic[civicKeys[key]]?.rows?.[id]?.[key]??null;
   if(socialKeys[key])return social[socialKeys[key]]?.rows?.[id]?.[key]??null;
   if(key==='gdp_per_capita')return profiles[id]?.gdp_per_capita??null;
   return frames[t]?.[id]?.[key]??null}
  function rank(id,key,direction){
   const label=key+':'+direction;
   if(!cache.has(label)){
    const vals=ids.map(i=>[i,raw(i,key)*direction]).filter(([i,n])=>Number.isFinite(raw(i,key))&&Number.isFinite(n));
    const r={};
    if(reference[key]?.length){
     const baseline=reference[key].map(v=>direction*v);
     for(const [i,x] of vals)r[i]=100*baseline.reduce((sum,y)=>sum+(y<x?1:y===x?.5:0),0)/baseline.length;
     cache.set(label,r);
     return r[id]??null;
    }
    if(vals.length>1)for(const [i,x] of vals)r[i]=100*vals.reduce((s,[j,y])=>s+(j===i?0:y<x?1:y===x?.5:0),0)/(vals.length-1);
    cache.set(label,r);
   }
   return cache.get(label)[id]??null;
  }
  // Missing static metrics disable that entire theme uniformly, not selectively per province.
  const active=themes.filter(theme=>theme==='environment'||theme==='comfort'||specs[theme].every(([key])=>ids.every(i=>Number.isFinite(raw(i,key)))));
  const last=Object.keys(frames).sort().at(-1);
  const plates=Object.fromEntries(ids.map((id,i)=>[id,i+1]));
  const osm=civic.osm?.rows||{};
  const complete=key=>ids.every(i=>Number.isFinite(osm[i]?.[key]));
  const healthKey='osm_health_nodes_per_100k',cultureKey='osm_culture_nodes_per_100k';
  const healthReady=complete(healthKey),cultureReady=complete(cultureKey);
  function supplement(id,theme,t){
   if(theme==='structural'&&healthReady)return [healthKey,osm[id][healthKey],x=>100*x/(x+10)];
   if(theme==='culture'&&cultureReady)return [cultureKey,osm[id][cultureKey],x=>100*x/(x+3)];
   const visibility=frames[t]?.[id]?.visibility;
   if(theme==='mobility'&&Number.isFinite(visibility))return ['visibility',visibility,x=>100*clip(x/5000)];
   if(t!==last)return null;
   const fuel=live.fuel;
   if(theme==='living'&&fuel?.ok&&Date.parse(t)-Date.parse(fuel.period)<8*86400000&&Date.parse(t)>=Date.parse(fuel.period)){
    const value=fuel.rows?.[id]?.fuel_petrol;
    if(Number.isFinite(value))return ['fuel_petrol',value,x=>100*clip(1-(x-60)/60)];
   }
   const warnings=signals.warnings;
   if(theme==='safety'&&warnings?.ok&&Math.abs(Date.parse(warnings.fetched_at)-Date.parse(t))<7200000){
    let level=0;
    for(const a of warnings.data)if(Date.parse(a.begin)<=Date.parse(t)&&Date.parse(a.end)>=Date.parse(t))
     ['yellow','orange','red'].forEach((color,i)=>{if(a.towns[color].some(n=>Math.floor((n-90000)/100)===plates[id]))level=Math.max(level,i+1)});
    return ['warning_level',level,x=>100*(1-x/3)];
   }
   return null;
  }
  function breakdown(id,theme,t,preset='balanced'){
   if(!specs[theme])return [];
   const parts=specs[theme].map(([key,weight,normalize])=>{let value=raw(id,key,t);return {key,weight,value,score:Number.isFinite(value)?typeof normalize==='function'?(key==='temperature_2m'?temperatureScore(value,preset):normalize(value)):rank(id,key,normalize):null}});
   const extra=supplement(id,theme,t);
   if(extra){
    for(const part of parts)part.weight*=.85;
    parts.push({key:extra[0],value:extra[1],score:extra[2](extra[1]),weight:.15});
   }
   return parts;
  }
  function score(id,theme,t,preset='balanced'){
   if(!active.includes(theme))return null;
   if(id==='tr'){const values=ids.map(i=>score(i,theme,t,preset)).filter(Number.isFinite);return values.length?mean(values):null}
   const parts=breakdown(id,theme,t,preset);
   if(!parts.length||!parts.every(p=>Number.isFinite(p.score)))return null;
   const base=parts.reduce((s,p)=>s+p.weight*p.score,0);
   return Math.min(100,Math.max(0,base-(theme==='living'?(basketPenalty(t)??0):0)));
  }
  function overall(id,t,weights,preset='balanced'){
   if(id==='tr'){const values=ids.map(i=>overall(i,t,weights,preset)).filter(Number.isFinite);return values.length?mean(values):null}
   const selected=active.map(k=>[k,weights?Math.max(0,weights[k]||0):1]).filter(([,w])=>w>0);
   if(!selected.length)return null;
   const a=selected.map(([k,w])=>[score(id,k,t,preset),w]);
   if(!a.every(([v])=>Number.isFinite(v)))return null;
   return a.reduce((s,[v,w])=>s+v*w,0)/a.reduce((s,[,w])=>s+w,0);
  }
  return {active,score,overall,breakdown,raw};
 }
 return {VERSION,themes,names,specs,civicKeys,temperatureRanges,temperatureScore,create};
});
