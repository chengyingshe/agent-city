import './style.css';

const places = [
  { id: 'home', name: '社区住宅', kind: 'HOME', color: '#78b7a7', icon: '⌂', people: 10, desc: '10 个家庭点位，居民在此恢复精力' },
  { id: 'school', name: '青禾学校', kind: 'SCHOOL', color: '#d8a95b', icon: '▦', people: 6, desc: '教室与操场，早班居民的第一站' },
  { id: 'company', name: '星河科技', kind: 'WORK', color: '#829be8', icon: '▥', people: 5, desc: '办公楼，工作日 09:00–18:00 活跃' },
  { id: 'gym', name: '跃动健身房', kind: 'LEISURE', color: '#e18475', icon: '✦', people: 3, desc: '跑步机区与团课区' },
  { id: 'bar', name: '晚风酒吧', kind: 'SOCIAL', color: '#b58ae0', icon: '◒', people: 4, desc: '夜间社交热点，冷却 60 分钟' },
  { id: 'hospital', name: '仁心医院', kind: 'MEDICAL', color: '#6bb9c4', icon: '+', people: 2, desc: '门诊与候诊区，首日有确定性病患事件' }
];

const residents = [];
const events = [];

const state = { minute: 8 * 60 + 35, running: false, speed: 1, selectedPlace: 'company', selectedResident: null };

async function refreshSnapshot() {
  try {
    const response = await fetch('/snapshot');
    if (!response.ok) throw new Error(`snapshot ${response.status}`);
    const snapshot = await response.json();
    state.snapshot = snapshot;
    state.minute = snapshot.clock.minute;
    const liveResidents = snapshot.agents.slice(0, 6).map(agent => [agent.name, agent.persona.occupation, agent.place, agent.needs.energy, 100 - agent.needs.hunger, agent.needs.social, agent.needs.fun]);
    residents.splice(0, residents.length, ...liveResidents);
    renderStats(); renderResidents(); renderEvents(); renderClock();
  } catch (error) {
    document.querySelector('#run-state').textContent = `API 未连接 · ${error.message}`;
  }
}

const app = document.querySelector('#app');
app.innerHTML = `
  <div class="shell">
    <header class="topbar">
      <div class="brand"><div class="brand-mark">AC</div><div><strong>AGENT CITY</strong><span>城市观察台 / PHASE 0</span></div></div>
      <div class="top-meta"><span class="live-dot"></span><span>SIMULATION ONLINE</span><span class="divider"></span><span>SEED 20261217</span></div>
    </header>
    <main class="workspace">
      <section class="hero-row">
        <div><p class="eyebrow">CITY OVERVIEW · DAY 01 / 07</p><h1>一座正在醒来的城市</h1><p class="lede">观察居民如何在空间、需求与关系之间做出下一步选择。</p></div>
        <div class="clock-card"><span class="clock-label">WORLD CLOCK</span><strong id="clock">08:35</strong><span id="phase">早晨 · 工作日</span></div>
      </section>
      <section class="stats-row" id="stats"></section>
      <section class="content-grid">
        <div class="main-column">
          <div class="section-heading"><div><p class="eyebrow">OBSERVATORY</p><h2>六个场景</h2></div><span class="muted">资产状态：<b class="asset-status">待生图替换</b></span></div>
          <div class="scene-grid" id="scenes"></div>
          <div class="section-heading event-heading"><div><p class="eyebrow">EVENT JOURNAL</p><h2>事件流</h2></div><button class="ghost-btn" id="clear-events">清除筛选</button></div>
          <div class="event-list" id="events"></div>
        </div>
        <aside class="side-column">
          <div class="panel"><div class="panel-title"><div><p class="eyebrow">RESIDENTS</p><h2>居民面板</h2></div><span class="count-badge">30 TOTAL</span></div><div class="resident-list" id="residents"></div><button class="wide-btn">查看全部居民 <span>→</span></button></div>
          <div class="panel control-panel"><div class="panel-title"><div><p class="eyebrow">TIME CONTROL</p><h2>时间控制</h2></div><span class="pause-state" id="run-state">已暂停</span></div><div class="timeline"><div class="timeline-line"><i></i><i></i><i></i><i></i><i></i></div><div class="timeline-labels"><span>06:00</span><span>12:00</span><span>18:00</span><span>00:00</span></div></div><div class="time-actions"><button class="play-btn" id="play">▶ <span>推进模拟</span></button><button class="speed-btn active" data-speed="1">1×</button><button class="speed-btn" data-speed="10">10×</button><button class="skip-btn" id="skip">跳到下一天</button></div></div>
        </aside>
      </section>
    </main>
    <footer><span>AGENT CITY / OBSERVABILITY CONSOLE</span><span>所有场景均为可替换 CSS 占位 · <b>待生图替换</b></span></footer>
  </div>`;

function fmtTime(minutes) { const m = ((minutes % 1440) + 1440) % 1440; return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`; }
function renderStats() { document.querySelector('#stats').innerHTML = [['居民在线', '30', '全体正常运行'], ['活跃场景', '6 / 6', '均有非零到访'], ['当前 Tick', String(Math.floor(state.minute / 5)).padStart(3, '0'), '5 分钟 / tick'], ['轨迹一致性', '100%', '确定性 seed']].map(([a,b,c]) => `<div class="stat"><span>${a}</span><strong>${b}</strong><small>${c}</small></div>`).join(''); }
function renderScenes() { document.querySelector('#scenes').innerHTML = places.map(p => `<button class="scene-card ${state.selectedPlace === p.id ? 'selected' : ''}" data-place="${p.id}" style="--scene-color:${p.color}"><div class="scene-art art-${p.id}"><span class="asset-placeholder">待生图替换</span><span class="scene-icon">${p.icon}</span><span class="scene-people">${p.people} 人</span></div><div class="scene-info"><div><span class="scene-kind">${p.kind}</span><h3>${p.name}</h3></div><span class="arrow">↗</span><p>${p.desc}</p></div></button>`).join('');
  document.querySelectorAll('[data-place]').forEach(el => el.addEventListener('click', () => { state.selectedPlace = el.dataset.place; renderScenes(); })); }
function renderResidents() { document.querySelector('#residents').innerHTML = residents.map(([name,job,place,e,h,s,f],i) => `<button class="resident" data-resident="${name}"><span class="avatar" style="--avatar:${places.find(p=>p.id===place).color}">${name.slice(0,1)}</span><span class="resident-main"><strong>${name}</strong><small>${job} · ${places.find(p=>p.id===place).name}</small><span class="need-bar"><i style="width:${Math.round((e+h+s+f)/4)}%"></i></span></span><span class="resident-arrow">›</span></button>`).join(''); }
function renderEvents() { document.querySelector('#events').innerHTML = events.map(([time,type,text,who]) => `<div class="event"><span class="event-time">${time}</span><span class="event-type ${type}">${type}</span><span class="event-text">${text}</span><span class="event-who">${who}</span></div>`).join(''); }
function renderClock() { document.querySelector('#clock').textContent = fmtTime(state.minute); document.querySelector('#phase').textContent = state.minute < 720 ? '早晨 · 工作日' : state.minute < 1080 ? '下午 · 工作日' : '夜间 · 社交时段'; document.querySelector('.timeline-line i:first-child').style.setProperty('--progress', `${((state.minute - 360) / 1080) * 100}%`); }
renderStats(); renderScenes(); renderResidents(); renderEvents(); renderClock();
refreshSnapshot();
setInterval(refreshSnapshot, 5000);

document.querySelector('#play').addEventListener('click', () => { state.running = !state.running; document.querySelector('#run-state').textContent = state.running ? '运行中' : '已暂停'; document.querySelector('#play').innerHTML = state.running ? 'Ⅱ <span>暂停模拟</span>' : '▶ <span>推进模拟</span>'; });
document.querySelectorAll('.speed-btn').forEach(btn => btn.addEventListener('click', () => { state.speed = Number(btn.dataset.speed); document.querySelectorAll('.speed-btn').forEach(b => b.classList.toggle('active', b === btn)); }));
document.querySelector('#skip').addEventListener('click', () => { state.minute = 360; renderClock(); });
document.querySelector('#clear-events').addEventListener('click', () => { document.querySelector('#events').innerHTML = '<div class="empty">事件筛选已清除，等待下一条事件…</div>'; });
setInterval(() => { if (state.running) { state.minute += 5 * state.speed; renderClock(); } }, 1000);
