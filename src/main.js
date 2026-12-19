import './style.css';
import { escapeHTML as esc, time, group, readCity, nextDay } from './observer.js';

const names = { home:'社区住宅',school:'青禾学校',company:'星河公司',gym:'跃动健身房',bar:'晚风酒吧',hospital:'仁心医院',factory:'工厂',cafe:'咖啡馆',park:'公园',supermarket:'超市',library:'图书馆',station:'车站' };
const needs = {energy:'精力',hunger:'饥饿',fun:'娱乐',social:'社交',health:'健康',money:'资金'};
const labels = { sleep:'睡眠', sleeping:'睡眠', eat:'用餐', work:'工作', study:'学习', care:'就诊', exercise:'锻炼', social:'社交', commute:'通勤', visit:'到访', encounter:'相遇', chat:'交谈', queue:'排队', shop:'购物', relax:'休息', cognition_fallback:'认知降级' };
const occupations = {student:'学生',teacher:'教师',engineer:'工程师',doctor:'医生',bartender:'调酒师',operator:'生产操作员',technician:'技术员',designer:'设计师',accountant:'会计',sales:'销售',clerk:'店员'};
const traitLabels = {curious:'好奇',social:'外向',steady:'稳重',kind:'友善',focused:'专注',creative:'有创造力'};
const label = value => esc(labels[value] ?? value);
const prototypeFor = occupation => ({student:'student',teacher:'teacher',engineer:'engineer',doctor:'doctor',bartender:'bartender',operator:'factory-worker',technician:'factory-worker',designer:'office-worker',accountant:'clerk',sales:'clerk'}[occupation] || 'senior');
const $ = id => document.getElementById(id);
let city, journal, places, selected, resident, running=false, speed=1, busy=false, eventFilter='all';
document.title='Agent City · 城市观察台';
$('app').innerHTML=`
<header><h1><i>AC</i> 城市观察台</h1><span id="status" role="status">连接中…</span></header>
<div class="controls"><strong id="clock">--:--</strong><span id="stamp"></span><div>
<button id="play">▶ 运行</button><button id="step">单步</button><button id="speed">1×</button><button id="skip">跳到次日</button></div></div>
<main hidden id="dashboard"><section><h2>城市总览 <small id="summary"></small></h2>
<div id="scenes"></div><article><h2 id="sceneTitle"></h2><div id="map"><div id="spots"></div></div><div id="queue"></div></article>
<article><h2>事件流 <small>最新优先</small></h2><div class="event-tools"><select id="eventFilter" aria-label="事件筛选"><option value="all">全部事件</option><option value="dialogue">对话</option><option value="cognition_fallback">认知降级</option><option value="entry">到访</option><option value="encounter">相遇</option></select></div><div class="dialogue-feed" id="dialogues"></div><div class="scroll" id="events"></div></article></section>
<aside><article><h2>居民面板</h2><select aria-label="选择居民" id="residents"></select><div id="profile"></div></article>
<article><h2>认知与成本</h2><div id="metrics"></div></article>
<article><h2>邀请传播链</h2><div class="scroll" id="chains"></div></article></aside></main>`;

function scene() {
  const place=places[selected];
  $('sceneTitle').innerHTML=`${esc(names[selected] || selected)} · ${place.people.length} 人 <small>实时 v2 场景地图</small>`;
  $('map').style.backgroundImage=`linear-gradient(90deg,#07131bcc,#07131a22),url('/assets/maps/${selected}-map-v2.jpg')`;
  $('map').style.backgroundSize='cover';
   $('spots').innerHTML=place.spots.filter((s,i)=>i%2===0 || s.people.length>0).map(s=>`<span style="left:${100*s.x}%;top:${100*s.y}%" title="${esc(s.id)}">${s.people.length}/${s.capacity}</span>`).join('');
   const present = new Set();
   const activeClusters = new Set();
   for(const spot of place.spots) {
     const visiblePeople=spot.people.length>8 ? spot.people.slice(0,7) : spot.people;
     visiblePeople.forEach((agent,index)=>{
    const key='avatar-'+agent.id;
    present.add(key);
    let pin=$(key);
    if(!pin){
      pin=document.createElement('button');
      pin.className='avatar'; pin.id=key; pin.dataset.agent=agent.id;
       pin.textContent=''; pin.title=`${agent.name} · ${label(agent.currently || 'visit')}`;
       const prototype=prototypeFor(agent.persona?.occupation);
       pin.style.backgroundImage=`url('/assets/characters/${prototype}/${agent.currently === 'sleeping' ? 'activity' : 'walk-s'}.jpg')`;
       pin.style.backgroundSize='300% 300%';
       pin.style.backgroundPosition=`${(agent.id%3)*50}% ${Math.floor(agent.id%9/3)*50}%`;
      $('map').append(pin);
    }
    const columns=Math.ceil(Math.sqrt(spot.people.length));
    const x=(index%columns-(columns-1)/2)*22;
    const y=Math.floor(index/columns)*22;
    pin.style.left=`clamp(12px,calc(${spot.x*100}% + ${x}px),100% - 12px)`;
    pin.style.top=`clamp(12px,calc(${spot.y*100}% + ${y}px),100% - 12px)`;
     pin.classList.toggle('active',agent.id===resident);
     pin.dataset.activity=agent.currently || '';
     pin.setAttribute('aria-label',`${agent.name}，${label(agent.currently || 'visit')}`);
     let bubble=document.getElementById(`${key}-bubble`);
     if(!bubble){ bubble=document.createElement('span'); bubble.id=`${key}-bubble`; bubble.className='speech'; $('map').append(bubble); }
     bubble.textContent=conversationFor(agent.id)?.text || label(agent.currently || 'visit');
     bubble.style.left=pin.style.left; bubble.style.top=pin.style.top;
     bubble.style.transform=`translate(-50%, calc(-190% - ${index * 18}px))`;
     });
     if(spot.people.length>visiblePeople.length){
       const clusterId=`cluster-${selected}-${spot.id}`;
       activeClusters.add(clusterId);
       let cluster=document.getElementById(clusterId);
       if(!cluster){ cluster=document.createElement('button'); cluster.id=clusterId; cluster.className='cluster'; cluster.type='button'; $('map').append(cluster); }
       cluster.textContent=`+${spot.people.length-visiblePeople.length}`;
       cluster.title=`${spot.people.length-visiblePeople.length} 位居民已聚合`;
       cluster.style.left=`${spot.x*100}%`; cluster.style.top=`calc(${spot.y*100}% + 24px)`;
     }
   }
   for(const pin of document.querySelectorAll('.avatar')) if(!present.has(pin.id)){ pin.remove(); document.getElementById(`${pin.id}-bubble`)?.remove(); }
   for(const cluster of document.querySelectorAll('.cluster')) if(!activeClusters.has(cluster.id)) cluster.remove();
  $('queue').innerHTML=`排队 ${place.queue.length} 人 `+place.queue.map(a=>`<button data-agent="${esc(a.id)}">${esc(a.name)}</button>`).join('');
}
function profile() {
  const a=city.agents.find(a=>a.id===resident);
  if(!a) return;
  $('residents').value=a.id;
   const dialogues=dialoguesFor(a.id);
   const relations=relationRows(a.id);
   $('profile').innerHTML=`<p><strong>${esc(a.name)}</strong> · ${esc(occupations[a.persona.occupation] || a.persona.occupation)} · ${esc(a.persona.age)} 岁</p><p class="traits">${(a.persona.traits||[]).map(t=>`<span>${esc(traitLabels[t] || t)}</span>`).join('') || '<em>暂无特征记录</em>'}</p>
  <button data-place="${esc(a.place)}">${esc(names[a.place] || a.place)} ↗</button> ${a.spot?label(a.currently):'排队'}
   ${Object.entries(a.needs).map(([k,v])=>`<div class="need">${esc(needs[k] || k)}<meter min="0" max="100" value="${Number(v)}"></meter>${Number(v).toFixed(1)}</div>`).join('')}
    <h3>记忆摘要</h3><div class="memory-list">${(a.memory_summary||[]).map(m=>`<p>${esc(m)}</p>`).join('') || '<em>暂无记忆摘要</em>'}</div>
    <h3>关系</h3><div class="relations">${relations.map(({id,value,count})=>`<span>居民 ${esc(id)} · ${Number(value).toFixed(2)}${count?` · ${count} 次对话`:''}</span>`).join('') || '<em>暂无关系记录</em>'}</div>
   <h3>今日计划 <small>v${esc(a.plan_version||0)}</small></h3><div class="schedule">${(a.schedule||[]).slice(0,8).map(s=>`<span>${time(s.start)} ${label(s.activity)} · ${esc(names[s.place]||s.place)}</span>`).join('')}</div>
    <h3>最近对话</h3><div class="memory-list">${dialogues.slice(-3).map(c=>`<p>${esc(c.text||c.content||c.description||'')}</p>`).join('') || '<em>暂无对话记录</em>'}</div>
  <details ${$('profile').querySelector('details')?.open?'open':''}><summary>日程安排</summary>${a.schedule.map(s=>`<p>${time(s.start)} – ${time(s.end)}　${label(s.activity)} · ${esc(names[s.place]||s.place)}</p>`).join('')}</details>`;
}
function render() {
  const {agents,clock,metrics:m}=city;
  places=group(city);
  if(!places[selected]) selected=agents[0]?.place || Object.keys(places)[0];
  resident ??= agents[0]?.id;
  $('dashboard').hidden=false;
  $('clock').textContent=time(clock.minute);
  $('stamp').textContent=`第 ${1+Math.floor(clock.tick/288)} 天 · Tick ${clock.tick} · Seed ${city.seed}`;
  $('summary').textContent=`${agents.length} 人 / ${Object.keys(places).length} 场景 · 热度按人数与容量之比`;
  $('scenes').innerHTML=Object.entries(places).map(([id,p])=>{
    const heat=Math.round(100*p.people.length/p.capacity);
    return `<button class="scene-card ${selected===id?'active':''}" data-place="${esc(id)}"><b>${esc(names[id] || id)}</b><small>${heat}%</small><strong>${p.people.length} <small>人</small></strong><div style="width:${Math.min(100,heat)}%"></div></button>`;
  }).join('');
  const options=agents.map(a=>`<option value="${esc(a.id)}">#${esc(a.id)}　${esc(a.name)}</option>`).join('');
  if($('residents').innerHTML!==options) $('residents').innerHTML=options;
  profile(); scene();
   $('metrics').innerHTML=[['L1 批次',m.batches],['降级次数',m.fallbacks],['L2 对话',m.dialogues],['成本单位',m.cost_units],['LLM',city.provider?.enabled?city.provider.model:'Demo fallback']].map(([k,v])=>`<div>${k}<strong>${esc(v)}</strong></div>`).join('');
  $('chains').innerHTML=m.chains.slice().reverse().map(c=>`<div class="row">T${esc(c.tick)} <b>#${esc(c.from)} → #${esc(c.to)}</b> 第 ${esc(c.depth)} 层</div>`).join('') || '暂无邀请传播';
    const filtered=journal.filter(eventMatches);
    $('dialogues').innerHTML=dialoguesFor().slice(-8).reverse().map(e=>`<div class="dialogue-item"><b>T${esc(e.tick)} · #${esc((e.agent_ids||[]).join(' ↔ #'))}</b><span>${esc(e.text||e.description||'')}</span></div>`).join('') || '<em>暂无对话记录</em>';
   $('events').innerHTML=filtered.slice().reverse().map(e=>`<details><summary>T${esc(e.tick)}　${label(e.type)}　${e.agent_id!=null?'#'+esc(e.agent_id):''} ${esc(names[e.place] || e.place || '')}</summary><p>${esc(e.description||'')}</p><code>${esc(JSON.stringify(e))}</code></details>`).join('') || '暂无事件';
}
 function dialogueEvents(){ return journal.filter(e=>e.type==='dialogue' || e.level==='L2'); }
 function dialoguesFor(id){ return dialogueEvents().filter(e=>id==null || (e.agent_ids||[]).includes(id) || e.agent_id===id || e.sender===id); }
 function conversationFor(id){ return dialoguesFor(id).slice(-1)[0]; }
 function relationRows(id){
   const agent=city.agents.find(a=>a.id===id);
   const rows=new Map(Object.entries(agent?.relations||{}).map(([key,value])=>[Number(key),{id:Number(key),value:Number(value),count:0}]));
   for(const d of dialoguesFor(id)) for(const other of (d.agent_ids||[])) if(other!==id){ const row=rows.get(other)||{id:other,value:0,count:0}; row.count+=1; row.value=Math.max(row.value,Math.min(1,row.count/5)); rows.set(other,row); }
   return [...rows.values()].sort((a,b)=>b.value-a.value || b.count-a.count).slice(0,8);
 }
 function eventMatches(event){
   if(eventFilter==='all') return true;
   if(eventFilter==='dialogue') return event.type==='dialogue' || event.level==='L2';
   if(eventFilter==='cognition_fallback') return event.type==='cognition_fallback';
   if(eventFilter==='entry') return event.action==='arrival' || event.type==='arrival' || event.type==='entry';
   return event.type===eventFilter;
 }
function controls(){
   $('play').textContent=running?'Ⅱ 运行中 · 点击暂停':'▶ 开始运行';
  $('play').disabled=!city;
  $('step').disabled=$('skip').disabled=busy||running||!city;
}
async function refresh(ticks=0) {
  if(busy) return;
  busy=true; controls();
  try {
    const data=await readCity(ticks);
    city=data.snapshot; journal=data.events;
    render(); $('status').textContent='● 已同步';
  } catch(error) {
    running=false; $('status').textContent=`连接异常，自动重试 · ${error.message}`;
  } finally { busy=false; controls(); }
}
$('app').onclick=e=>{
  const target=e.target.closest('button'); if(!target) return;
  if(target.dataset.agent){ resident=Number(target.dataset.agent); profile(); scene(); }
  if(target.dataset.place){ selected=target.dataset.place; render(); }
};
$('residents').onchange=e=>{ resident=Number(e.target.value); selected=city.agents.find(a=>a.id===resident).place; render(); };
$('play').onclick=()=>{ running=!running; controls(); };
$('step').onclick=()=>refresh(1);
$('skip').onclick=()=>refresh(nextDay(city.clock.tick));
$('speed').onclick=()=>{ speed=speed===1?10:1; $('speed').textContent=speed+'×'; };
 $('eventFilter').onchange=e=>{ eventFilter=e.target.value; render(); };
refresh();
setInterval(()=>{ if(running) refresh(speed); },1000);
setInterval(()=>{ if(!running) refresh(); },4000);
