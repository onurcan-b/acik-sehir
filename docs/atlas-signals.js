let signals={}, scoreHistory={}, reference={};
const quakeMarkers=new Map();
function paintQuakes(t){
 if(!groups.eq)return;
 const end=Date.parse(t), minimum=Number($('quakeMin').value);
 const visible=new Set();
 if($('eq').checked)for(const q of quakeList){
  const age=(end-q[3])/3600000;
  if(age<0||age>168||q[2]<minimum)continue;
  visible.add(q);
  const marker=quakeMarkers.get(q)||L.circleMarker([q[1],q[0]],{radius:Math.max(3,q[2]*2.7),color:'#cf502b',weight:1.4})
    .bindPopup('M '+q[2]+' · '+q[4]+' km · '+date(q[3])+' · '+quakeSource).addTo(groups.eq);
  quakeMarkers.set(q,marker);
  marker.setStyle({opacity:.9-.6*age/168,fillOpacity:.48-.35*age/168});
  marker.getElement()?.classList.toggle('quake-pulse',age<1);
 }
 for(const [q,marker] of quakeMarkers)if(!visible.has(q)){groups.eq.removeLayer(marker);quakeMarkers.delete(q)}
}
function scoreTrend(card,id,key,t){
 const index=['pulseScore',...CityScores.themes].indexOf(key);
 const end=Date.parse(t);
 if(!Number.isFinite(end))return;
 const days=[], signatures=[], reconstructed=[];
 for(let day=6;day>=0;day--){
  const stamp=new Date(end-day*86400000).toISOString().replace('.000Z','+00:00');
  const record=scoreHistory[stamp];
  days.push(record?.[id]?.[index]??null);
  signatures.push(record?.[id]?.[8]?.[index]??null);
  reconstructed.push(Boolean(record?.reconstructed));
 }
 const delta=days[5]!=null&&days[6]!=null&&signatures[5]&&signatures[5]===signatures[6]?days[6]-days[5]:null;
 card.append(el('small','',delta==null?'24 sa · karşılaştırılabilir kayıt yok':'24 sa · '+(delta>0?'+':'')+fmt(delta,1)+' puan'));
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('viewBox','0 0 104 26');svg.setAttribute('width','104');svg.setAttribute('height','26');
 svg.setAttribute('aria-label','Son 7 gün, aynı saat · '+days.map(v=>v==null?'eksik':fmt(v)).join(', '));
 svg.setAttribute('role','img');
 const xy=(i,v)=>[4+16*i,24-v*.22];
 for(let i=0;i<7;i++)if(days[i]!=null){
  const [x,y]=xy(i,days[i]);
  if(i&&days[i-1]!=null){const line=document.createElementNS(svg.namespaceURI,'line');
   const [px,py]=xy(i-1,days[i-1]);for(const [k,v] of Object.entries({x1:px,y1:py,x2:x,y2:y,stroke:'currentColor'}))line.setAttribute(k,v);svg.append(line)}
  const dot=document.createElementNS(svg.namespaceURI,'circle');dot.setAttribute('cx',x);dot.setAttribute('cy',y);dot.setAttribute('r','2');dot.setAttribute('fill',reconstructed[i]?'none':'currentColor');dot.setAttribute('stroke','currentColor');svg.append(dot);
 }
 card.append(svg);
 if(days.some((v,i)=>v!=null&&reconstructed[i]))card.append(el('small','','Boş nokta · geriye dönük hesaplama'));
}
function operationalCards(root,id){
 const p=profiles[id],place=id==='tr'?'Türkiye':p.name;
 const road=signals.roads;
 if(road?.data){
  const rows=road.data.filter(r=>!p||r[0].toLocaleLowerCase('tr').startsWith(p.name.toLocaleLowerCase('tr')+' '));
  root.append(card('KGM · kapalı yol kayıtları',String(rows.length),place+' · bakım şubesine göre · '+date(road.fetched_at)));
 }
 const alerts=signals.warnings;
 if(alerts?.data){
  const plate=Object.keys(d.cities).indexOf(id)+1;
  const items=alerts.data.filter(a=>Date.parse(a.end)>=Date.now()&&Date.parse(a.begin)<=Date.now()&&(!p||Object.values(a.towns).flat().some(n=>Math.floor((n-90000)/100)===plate)));
  root.append(card('MGM · etkin uyarı bülteni',String(items.length),place+' · '+date(alerts.fetched_at)));
 }
 if(id==='izmir'&&signals.events?.data){
  const active=signals.events.data.filter(e=>Date.parse(e.EtkinlikBitisTarihi+'+03:00')>=Date.now());
  root.append(card('Belediye etkinlik takvimi',active.length+' kayıt',active.map(e=>e.Adi).join(' · ')+' · '+date(signals.events.fetched_at)));
 }
}

