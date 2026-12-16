/* KartNest Copilot UI — vanilla JS, no build step. Same REST API as before. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
let S = { token: sessionStorage.getItem('kn_token'), user: JSON.parse(sessionStorage.getItem('kn_user') || 'null'), view: 'overview', id: null, tickets: [], filter: 'all', q: '', audit: [], msg: '' };
let lastBtn = null, RT = 0, lastKey = '';
const agents = async () => S.agents || (S.agents = await api('/agents'));
const agentName = u => (S.agents?.find(a => a.username === u)?.name) || u;
const initials = n => n.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();
const whoSm = u => u ? `<span class="who-sm"><i>${esc(initials(agentName(u)))}</i>${esc(agentName(u))}</span>` : '<span class="mut">Unassigned</span>';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = t => t ? t.replace('T', ' ').replace('Z', '') : '';
const inr = n => '₹' + Number(n || 0).toLocaleString('en-IN');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const clip = (s, n) => s.length > n ? s.slice(0, n) + '…' : s;

/* ---------------------------------------------------------------- icons */
const IC = {
  ticket: '<path d="M3 9a2 2 0 0 0 0 6v3h18v-3a2 2 0 0 1 0-6V6H3z"/><path d="M14 6v12" stroke-dasharray="2 3"/>',
  alert: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.01"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"/>',
  moon: '<path d="M20 14A8 8 0 0 1 10 4a8 8 0 1 0 10 10z"/>',
  out: '<path d="M9 4H5v16h4M16 8l4 4-4 4M20 12H9"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  back: '<path d="M15 5l-7 7 7 7"/>',
  up: '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
  spark: '<path d="M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/>',
  check: '<path d="M5 12l5 5 9-10"/>',
  pulse: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  queue: '<path d="M4 6h16M4 12h16M4 18h10"/>',
  send: '<path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  link: '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>',
};
const ic = n => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${IC[n] || ''}</svg>`;
Object.assign(IC, { eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>', eyeoff: '<path d="M3 3l18 18M10.6 6.2A9.8 9.8 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3.2 3.9M6.6 6.6C3.7 8.4 2 12 2 12s4 7 10 7a9.6 9.6 0 0 0 4-.9M9.9 9.9a3 3 0 0 0 4.2 4.2"/>' });

/* ---------------------------------------------------------------- api + helpers */
async function api(path, opts = {}) {
  const h = { 'Authorization': 'Bearer ' + S.token };
  if (opts.json !== undefined) { h['Content-Type'] = 'application/json'; opts.body = JSON.stringify(opts.json); }
  const r = await fetch('/api' + path, { method: opts.method || (opts.body ? 'POST' : 'GET'), headers: h, body: opts.body });
  if (r.status === 401 && path !== '/login') { logout(); throw new Error('Session expired. Sign in again.'); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data));
  return data;
}
function logout() { sessionStorage.clear(); S.agents = null; S.token = null; S.user = null; S.view = 'tickets'; $('#layer').innerHTML = ''; document.body.classList.remove('nav-open'); render(); }
function go(view, id = null) { S.view = view; S.id = id; document.body.classList.remove('nav-open'); render(); window.scrollTo({ top: 0 }); }
function toast(m, kind = 'good') {
  const t = document.createElement('div'); t.className = 'toast ' + (kind === 'err' ? 'err' : 'good');
  t.innerHTML = (kind === 'err' ? ic('alert') : ic('check')) + `<span>${esc(m)}</span>`;
  $('#toasts').appendChild(t);
  setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 260); }, kind === 'err' ? 6000 : 3400);
}
const flash = m => /^Error/.test(m) ? toast(m.replace(/^Error:\s*/, ''), 'err') : toast(m);
async function act(fn) {
  const b = lastBtn && document.contains(lastBtn) ? lastBtn : null;
  if (b) b.classList.add('loading');
  try { await fn(); } catch (e) { toast(e.message, 'err'); } finally { if (b) b.classList.remove('loading'); }
}
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (b) lastBtn = b;
  const btn = e.target.closest('.btn'); if (btn && !btn.classList.contains('loading')) {
    const r = btn.getBoundingClientRect(), d = Math.max(r.width, r.height), s = document.createElement('span');
    s.className = 'ripple'; s.style.cssText = `width:${d}px;height:${d}px;left:${e.clientX - r.left - d / 2}px;top:${e.clientY - r.top - d / 2}px`;
    btn.appendChild(s); setTimeout(() => s.remove(), 600);
  }
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeLayer(); });

function commandPalette(){const L=$('#layer');L.innerHTML=`<div class="scrim"><div class="modal command-modal"><h3>Jump to</h3><input id="cmdq" placeholder="Search pages…" autocomplete="off"><div class="command-list">${[['overview','Overview'],['tickets','Tickets'],['incidents','Incidents'],['approvals','Approvals'],['audit','Audit log'],['tools','Import & status']].filter(x=>x[0]!=='approvals'&&x[0]!=='audit'||S.user.role==='manager').map(x=>`<button class="command-item" onclick="closeLayer();go('${x[0]}')">${x[1]}<span>↵</span></button>`).join('')}</div></div></div>`;$('#cmdq').focus();$('#cmdq').oninput=e=>{$$('.command-item').forEach(b=>b.hidden=!b.textContent.toLowerCase().includes(e.target.value.toLowerCase()))};$('.scrim',L).addEventListener('mousedown',e=>{if(e.target.classList.contains('scrim'))closeLayer()})}
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&S.token){e.preventDefault();commandPalette()}});


/* ---------------------------------------------------------------- overlays */
function closeLayer() { const l = $('#layer'); if (l) l.innerHTML = ''; }
function confirmBox({ title, text, ok = 'Confirm', danger = false }) {
  return new Promise(res => {
    const L = $('#layer');
    L.innerHTML = `<div class="scrim"><div class="modal" role="dialog" aria-modal="true"><h3>${esc(title)}</h3><p>${esc(text)}</p>
      <div class="row"><button class="btn sec" id="mc">Cancel</button><button class="btn ${danger ? 'warn' : ''}" id="mo">${esc(ok)}</button></div></div></div>`;
    const done = v => { L.innerHTML = ''; res(v); };
    $('#mc').onclick = () => done(false); $('#mo').onclick = () => done(true); $('#mo').focus();
    $('.scrim', L).addEventListener('mousedown', e => { if (e.target.classList.contains('scrim')) done(false); });
  });
}
function think(title) {
  const L = $('#layer');
  L.innerHTML = `<div class="scrim"><div class="think simple" role="status"><span class="spinner"></span><h3>${esc(title)}…</h3></div></div>`;
  return { async end() { L.innerHTML = ''; }, fail() { L.innerHTML = ''; } };
}
/* ---------------------------------------------------------------- shell */
const NAV = m => [['overview', 'Overview', 'pulse'], ['tickets', 'Tickets', 'ticket'], ['incidents', 'Incidents', 'alert'], ...(m ? [['approvals', 'Approvals', 'shield'], ['audit', 'Audit log', 'list']] : []), ['tools', 'Import & status', 'gear']];
const navKey = () => ({ ticket: 'tickets', incident: 'incidents' }[S.view] || S.view);
function theme() { return document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); }
function toggleTheme() {
  const t = theme() === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t;
  try { localStorage.setItem('kn_theme', t); } catch (e) { }
  const b = $('#themeBtn'); if (b) b.innerHTML = themeBtn();
}
const themeBtn = () => theme() === 'dark' ? ic('sun') + 'Light' : ic('moon') + 'Dark';
function ensureShell() {
  if ($('#view')) return;
  const m = S.user.role === 'manager', ini = S.user.name.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();
  $('#app').innerHTML = `<div class="shell"><aside class="rail"><div class="brand"><div class="logo"><svg viewBox="0 0 24 24"><path d="M2 13h5l3-8 4 15 3-9 2 2h3"/></svg></div><div><b>KartNest</b><span>Support copilot</span></div></div>
    <nav class="nav">${NAV(m).map(([k, l, i]) => `<button data-nav="${k}" onclick="go('${k}')">${ic(i)}${l}${k === 'approvals' ? '<span class="count" id="nb"></span>' : ''}</button>`).join('')}</nav>
    <div class="rail-foot"><div class="who"><div class="avatar">${esc(ini)}</div><div><b>${esc(S.user.name)}</b><span>${m ? 'Support Manager' : 'Support Agent'}</span></div></div>
    <div class="rail-btns"><button id="themeBtn" onclick="toggleTheme()">${themeBtn()}</button><button onclick="logout()">${ic('out')}Log out</button></div></div></aside>
    <main class="main"><button class="btn sec menu-btn" onclick="document.body.classList.toggle('nav-open')" aria-label="Open menu">${ic('menu')}Menu</button><div id="view"></div></main></div>`;
}
async function refreshBadge() {
  if (S.user?.role !== 'manager') return;
  try { const a = await api('/approvals'); const n = $('#nb'); if (n) n.textContent = a.length || ''; } catch (e) { }
}
const head = (title, sub, right = '') => `<div class="page-head"><div class="grow"><h2>${title}</h2>${sub ? `<p>${sub}</p>` : ''}</div>${right}</div>`;
const back = (to, label) => `<button class="crumb" onclick="go('${to}')">${ic('back')}${label}</button>`;
const skeleton = () => `<div class="sk" style="height:38px;width:240px;margin-bottom:22px"></div><div class="tiles">${'<div class="sk" style="height:76px"></div>'.repeat(4)}</div><div class="sk" style="height:320px"></div><p class="mut hint">Still loading. The first request after starting the server can take up to a minute while the search model loads.</p>`;

async function render() {
  const app = $('#app');
  if (!S.token) { app.innerHTML = loginView(); $('#u')?.focus(); return; }
  ensureShell();
  $$('[data-nav]').forEach(b => b.classList.toggle('on', b.dataset.nav === navKey()));
  const my = ++RT, key = S.view + ':' + S.id, same = key === lastKey, y = same ? window.scrollY : 0, v = $('#view');
  if (!same) v.innerHTML = skeleton();
  try {
    const fn = { overview: viewOverview, tickets: viewTickets, ticket: viewTicket, incidents: viewIncidents, incident: viewIncident, approvals: viewApprovals, audit: viewAudit, tools: viewTools }[S.view];
    const html = await fn(); if (my !== RT) return;
    v.innerHTML = html; lastKey = key;
    if (!same) { v.classList.remove('in'); void v.offsetWidth; v.classList.add('in'); }
    window.scrollTo({ top: y });
    $$('[data-count]').forEach(countUp);
    requestAnimationFrame(() => $$('.meter i[data-w]').forEach(e => e.style.width = e.dataset.w + '%'));
    refreshBadge();
  } catch (e) { if (my !== RT) return; v.innerHTML = head('Something went wrong', esc(e.message), `<button class="btn" onclick="render()">Try again</button>`); }
}
function countUp(el) {
  const to = +el.dataset.count, t0 = performance.now();
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || to === 0) { el.textContent = to; return; }
  const step = t => { const p = Math.min(1, (t - t0) / 700); el.textContent = Math.round(to * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

/* ---------------------------------------------------------------- login */
function loginView() {
  return `<div class="auth"><button type="button" class="btn sec sm auth-theme" onclick="toggleTheme();this.innerHTML=themeBtn()">${themeBtn()}</button>
    <div class="beat" aria-hidden="true"><svg viewBox="0 0 800 130" preserveAspectRatio="none"><path class="base" fill="none" stroke-width="2" d="M0 65H800"/><path class="line" fill="none" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" d="M0 65H180l20-6 14 6h40l16-52 22 104 20-76 14 24h60l18-14 12 14H520l20-8 14 8h60l16-34 22 68 18-34h110"/></svg></div>
    <section class="auth-intro"><h1>Resolve tickets faster. <span>Catch incidents earlier.</span></h1>
      <p>Policy-grounded recommendations for every ticket, and a live view of the incidents behind ticket surges. People make every final decision.</p></section>
    <div class="auth-card"><div class="auth-brand"><div class="logo"><svg viewBox="0 0 24 24"><path d="M2 13h5l3-8 4 15 3-9 2 2h3"/></svg></div><div><b>KartNest</b><span>Support &amp; Incident Copilot</span></div></div>
      <h2>Sign in</h2><p class="auth-sub">Enter your support account details to continue.</p>
      <form onsubmit="doLogin(event)" autocomplete="on"><label for="u">Username</label><input id="u" name="username" autocomplete="username" autocapitalize="none" spellcheck="false" required>
        <label for="p">Password</label><div class="pw"><input id="p" name="password" type="password" autocomplete="current-password" required><button type="button" id="pwb" onclick="togglePw()" aria-label="Show password">${ic('eye')}</button></div>
        <div class="err-msg" id="flash" role="alert"></div><button class="btn auth-btn">Sign in</button></form></div></div>`;
}
function togglePw() {
  const p = $('#p'), b = $('#pwb'), show = p.type === 'password';
  p.type = show ? 'text' : 'password'; b.innerHTML = ic(show ? 'eyeoff' : 'eye'); b.setAttribute('aria-label', show ? 'Hide password' : 'Show password'); p.focus();
}
async function doLogin(e) {
  e?.preventDefault(); const b = e?.submitter || lastBtn; b?.classList.add('loading');
  try {
    const d = await fetch('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: $('#u').value, password: $('#p').value }) });
    const j = await d.json().catch(() => ({})); if (!d.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'Sign-in failed');
    S.token = j.token; S.user = j; sessionStorage.setItem('kn_token', j.token); sessionStorage.setItem('kn_user', JSON.stringify(j)); S.view = 'overview'; lastKey = ''; $('#app').innerHTML = ''; render();
  } catch (err) { const f = $('#flash'); if (f) f.textContent = err.message; b?.classList.remove('loading'); const c = $('.auth-card'); if (c) { c.classList.remove('shake'); void c.offsetWidth; c.classList.add('shake'); } }
}

/* ---------------------------------------------------------------- tickets */
const priCls = p => p === 'P1' ? 'pri-high' : p === 'P2' ? 'pri-med' : 'pri-low';
const slaPct = s => ({ ok: 30, near_breach: 75, breached: 100, closed: 100 }[s] ?? 30);
const slaChip = s => `<span class="sla ${s === 'ok' ? 'ok' : s === 'closed' ? 'mut' : s}"><i style="--w:${slaPct(s)}%"></i>${s.replace('_', ' ')}</span>`;
/* Urgent first: open tickets by priority (P1 first), breached/near-breach SLA before ok, then newest. Closed tickets go last. */
const urgentFirst = list => [...list].sort((a, b) => (a.status === 'closed') - (b.status === 'closed') || String(a.priority).localeCompare(String(b.priority))
  || ({ breached: 0, near_breach: 1 }[a.sla.overall] ?? 2) - ({ breached: 0, near_breach: 1 }[b.sla.overall] ?? 2) || String(b.created_at).localeCompare(String(a.created_at)));
function filteredTickets() {
  const q = S.q.trim().toLowerCase();
  return urgentFirst(S.tickets).filter(t => {
    const f = S.filter;
    if (f === 'risk' && !['near_breach', 'breached'].includes(t.sla.overall)) return false;
    if (f === 'incident' && !t.banner) return false;
    if (f === 'manual' && !t.manual_queue) return false;
    if (f === 'mine' && t.assigned_agent !== S.user.username) return false;
    if (f === 'unassigned' && t.assigned_agent) return false;
    if (f.startsWith('agent:') && t.assigned_agent !== f.slice(6)) return false;
    if (!['all', 'risk', 'incident', 'manual', 'mine', 'unassigned'].includes(f) && !f.startsWith('agent:') && t.status !== f) return false;
    if (!q) return true;
    const hay = (t.ticket_id + ' ' + t.text + ' ' + t.intent + ' ' + (t.order_id || '')).toLowerCase();
    return hay.includes(q) || hay.replace(/[^a-z0-9]/g, '').includes(q.replace(/[^a-z0-9]/g, ''));   // "T10" also finds "T-1001"
  });
}
function ticketRows() {
  const rows = filteredTickets();
  if (!rows.length) return `<tr><td colspan="8"><div class="empty">${ic('search')}<div>No tickets match. Clear the search or pick another filter.</div></div></td></tr>`;
  return rows.map(t => `<tr class="click" onclick="go('ticket','${t.ticket_id}')"><td class="id">${t.ticket_id}</td><td>${esc(clip(t.text, 80))}
    ${t.banner ? `<div class="small bad" style="margin-top:3px">${t.banner.incident_id ? 'Incident #' + t.banner.incident_id + ' · ' + esc(t.banner.service) + ' · ' + esc(t.banner.status) : 'Deployment ' + esc(t.banner.deployment_id)}</div>` : ''}</td>
    <td>${esc(t.intent.replace(/_/g, ' '))}${t.manual_queue ? ' <span class="pill draft">manual queue</span>' : ''}</td><td><b class="${priCls(t.priority)}">${t.priority}</b></td><td>${esc(t.sentiment)}</td>
    <td>${slaChip(t.sla.overall)}</td><td><span class="pill">${esc(t.status)}</span></td><td>${whoSm(t.assigned_agent)}</td></tr>`).join('');
}
function chipBar() {
  const sts = [...new Set(S.tickets.map(t => t.status))];
  const c = [['all', 'All'], ['risk', 'SLA at risk'], ['incident', 'Linked to incident'], ['manual', 'Manual queue'], ...(S.user.role === 'agent' ? [['mine', 'Assigned to me']] : []), ['unassigned', 'Unassigned'], ...(S.user.role === 'manager' ? (S.agents || []).map(a => ['agent:' + a.username, a.name]) : []), ...sts.map(s => [s, s])];
  return c.map(([k, l]) => `<button class="chip ${S.filter === k ? 'on' : ''}" onclick="setFilter('${esc(k)}')">${esc(l)}</button>`).join('');
}
function setFilter(f) { S.filter = f; $('#chips').innerHTML = chipBar(); $('#rows').innerHTML = ticketRows(); }
function setQ(v) { S.q = v; $('#rows').innerHTML = ticketRows(); }
function lineSvg(values, color='var(--acc)', w=520, h=100) {
  const valid=values.map(v=>v==null?null:Number(v)); const nums=valid.filter(v=>v!==null&&Number.isFinite(v));
  if(nums.length<2) return '<div class="chart-empty">Not enough data yet.</div>';
  const min=Math.min(...nums), max=Math.max(...nums), span=max-min||1;
  const pts=valid.map((v,i)=>v===null?null:[10+i*(w-20)/Math.max(1,valid.length-1),h-10-((v-min)/span)*(h-22)]);
  let runs=[],run=[]; for(const pt of pts){if(pt)run.push(pt);else if(run.length){runs.push(run);run=[];}} if(run.length)runs.push(run);
  return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" class="dash-line"><path d="M10 ${h-10}H${w-10}" class="chart-base"/>${runs.map(r=>`<polyline points="${r.map(p=>p.join(',')).join(' ')}" fill="none" stroke="${color}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>`).join('')}</svg>`;
}
function serviceState(s, gap, now){const hb=s.heartbeat;if(!hb||Date.parse(now)-Date.parse(hb.timestamp)>gap*60000||hb.status!=='up')return 'silent';if((s.latest_error_rate_pct||0)>5)return 'degraded';return 'healthy';}
const tm = t => t ? fmt(t).slice(11, 16) : '';
const dm = t => t ? new Date(t).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }) : '';
const spanLabel = (a, b) => dm(a) === dm(b) ? `${dm(a)}, ${tm(a)} to ${tm(b)}` : `${dm(a)} ${tm(a)} to ${dm(b)} ${tm(b)}`;
function ovCharts() {
  const d = S.ov, sel = S.ovSel, list = sel ? d.services.filter(s => s.service === sel) : d.services;
  const stamps = d.services.flatMap(s => s.metrics.map(m => m.timestamp)).sort();
  const span = stamps.length > 1 ? spanLabel(stamps[0], stamps[stamps.length - 1]) : '';
  const chart = (key, label) => `<section class="glass-card"><div class="row between"><h3>${label}</h3><small class="mut">${span}</small></div>${list.map(s => `<div class="series${sel ? ' solo' : ''}"><label>${esc(s.service)}</label>${lineSvg(s.metrics.map(m => m[key]))}</div>`).join('') || '<p class="mut">No data to show yet.</p>'}</section>`;
  return chart('error_rate_pct', 'Error-rate history') + chart('latency_ms', 'Latency history');
}
function pickService(name) {
  S.ovSel = S.ovSel === name ? null : name;
  $$('.service-card').forEach(c => { const on = c.dataset.svc === S.ovSel; c.classList.toggle('on', on); c.setAttribute('aria-pressed', on); });
  $('#ovcharts').innerHTML = ovCharts();
  $('#ovclear')?.classList.toggle('ov-hide', !S.ovSel);
}
function openTickets(f) { S.filter = f; S.q = ''; go('tickets'); }
function ovToServices() { $('.dash-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
async function viewOverview(){
 const [d,ts,incs]=await Promise.all([api('/overview'),api('/tickets'),api('/incidents')]);
 S.ov = d; S.ovSel = null;
 const open=ts.filter(t=>t.status!=='closed').length, risk=ts.filter(t=>['near_breach','breached'].includes(t.sla.overall)).length, active=incs.filter(i=>i.status==='open').length;
 const kpi=(n,l,icon,cls,action)=>`<button type="button" class="dash-kpi ${cls}" onclick="${action}" aria-label="${l}: ${n}"><span>${ic(icon)}</span><div><b data-count="${n}">0</b><small>${l}</small></div><em class="kpi-go">${ic('back')}</em></button>`;
 const spark={healthy:'var(--grn)',degraded:'var(--amb)',silent:'var(--red)'};
 const cards=d.services.map(s=>{
   const state=serviceState(s,d.heartbeat_gap_minutes,d.clock_now), last=s.heartbeat?tm(s.heartbeat.timestamp):'';
   const foot=state==='silent'?(last?`No signal since ${last}`:'No signal'):(last?`Last signal ${last}`:'');
   return `<article class="glass-card service-card" role="button" tabindex="0" aria-pressed="false" data-svc="${esc(s.service)}" onclick="pickService(this.dataset.svc)" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();pickService(this.dataset.svc)}"><div class="row between"><b>${esc(s.service)}</b><span class="state ${state}">${state}</span></div><div class="service-stats"><div><small>Error rate</small><b>${s.latest_error_rate_pct==null?'—':s.latest_error_rate_pct+'%'}</b></div><div><small>Latency</small><b>${s.latest_latency_ms==null?'—':Math.round(s.latest_latency_ms)+' ms'}</b></div></div><div class="spark" title="Error rate, recorded points only">${lineSvg(s.metrics.map(m=>m.error_rate_pct),spark[state],240,46)}</div><small class="mut">${foot}</small></article>`;
 }).join('');
 const clk=d.clock_mode==='frozen'?`<span class="pill clock" title="The demo clock is frozen at seed time, so heartbeats never look stale between runs. Re-run python -m app.seed for a fresh scenario.">${ic('pulse')}Demo clock · ${dm(d.clock_now)}, ${tm(d.clock_now)}</span>`:'';
 return head('Overview','Tickets, incidents and service health at a glance.',clk)+
 `<div class="dash-kpis">${kpi(open,'Open tickets','ticket','',"openTickets('all')")}${kpi(active,'Open incidents','alert','red',"go('incidents')")}${kpi(risk,'SLA at risk','bolt','gold',"openTickets('risk')")}${kpi(d.services.length,'Monitored services','pulse','','ovToServices()')}</div>
 <section class="dash-section"><div class="section-title row between"><div><h3>Service health</h3><p class="mut">Select a service to focus the charts below.</p></div><button type="button" class="btn sec sm ov-hide" id="ovclear" onclick="pickService(S.ovSel)">Show all services</button></div><div class="service-grid">${cards||'<div class="glass-card">No services to show yet.</div>'}</div></section>
 <div class="dash-charts" id="ovcharts">${ovCharts()}</div>`;
}

async function viewTickets() {
  const ts = S.tickets = await api('/tickets'); await agents();
  const risk = ts.filter(t => ['near_breach', 'breached'].includes(t.sla.overall)).length, inc = ts.filter(t => t.banner).length, man = ts.filter(t => t.manual_queue).length, open = ts.filter(t => t.status !== 'closed').length;
  const tile = (cls, i, n, l) => `<div class="tile ${cls}"><div class="ico">${ic(i)}</div><div><b data-count="${n}">0</b><span>${l}</span></div></div>`;
  return head(S.user.role === 'manager' ? 'Ticket queue' : 'My queue', S.user.role === 'manager' ? 'Every customer request, with its SLA clock and any incident it belongs to.' : 'Your tickets plus the unassigned pool. Tickets assigned to other agents are not shown.') +
    `<div class="tiles">${tile('', 'queue', open, 'Open tickets')}${tile('t-red', 'bolt', risk, 'SLA at risk')}${tile('t-gold', 'link', inc, 'Linked to incidents')}${tile('t-warn', 'spark', man, 'Manual queue')}</div>
    <div class="card"><div class="row between" style="margin-bottom:14px"><div class="chips" id="chips">${chipBar()}</div><div class="search">${ic('search')}<input placeholder="Search tickets" value="${esc(S.q)}" oninput="setQ(this.value)" aria-label="Search tickets"></div></div>
    <div class="tbl-wrap"><table><thead><tr><th>ID</th><th>Message</th><th>Intent</th><th>Priority</th><th>Sentiment</th><th>SLA</th><th>Status</th><th>Assignee</th></tr></thead><tbody id="rows">${ticketRows()}</tbody></table></div></div>`;
}
function openHistory() {
  const { name, items } = S.hist || { items: [] };
  const open = h => !h.assigned_agent || h.assigned_agent === S.user.username || S.user.role === 'manager';
  const rows = items.map(h => `<tr><td class="id">${open(h) ? `<a href="#" onclick="closeLayer();go('ticket','${esc(h.ticket_id)}');return false">${esc(h.ticket_id)}</a>` : `<span title="Assigned to ${esc(agentName(h.assigned_agent))}">${esc(h.ticket_id)}</span>`}</td>
    <td class="id">${esc(h.order_id || '-')}</td><td>${esc(h.text)}</td><td><span class="pill">${esc(h.status)}</span></td><td>${esc(h.sentiment)}</td><td class="mono">${fmt(h.created_at)}</td></tr>`).join('');
  const L = $('#layer');
  L.innerHTML = `<div class="scrim"><div class="modal wide" role="dialog" aria-modal="true" aria-label="Customer history"><div class="row between"><h3>Customer history${name ? ' · ' + esc(name) : ''}</h3><button type="button" class="btn sec sm" id="hclose" onclick="closeLayer()" aria-label="Close">${ic('x')}</button></div>
    <p class="small mut">${items.length} earlier ticket${items.length === 1 ? '' : 's'}, newest first. Tickets assigned to other agents cannot be opened.</p>
    <div class="tbl-wrap"><table><thead><tr><th>Ticket</th><th>Order</th><th>Message</th><th>Status</th><th>Sentiment</th><th>Created</th></tr></thead><tbody>${rows || '<tr><td colspan="6"><div class="empty">No earlier tickets</div></td></tr>'}</tbody></table></div></div></div>`;
  $('.scrim', L).addEventListener('mousedown', e => { if (e.target.classList.contains('scrim')) closeLayer(); });
  $('#hclose').focus();
}

async function viewTicket() {
  const ag = await agents();
  const d = await api('/tickets/' + S.id), t = d.ticket, r = d.recommendation, m = S.user.role === 'manager', b = t.banner, o = d.order;
  S.hist = { name: d.customer?.name, items: d.history };
  const banner = b ? `<div class="banner"><b>${b.incident_id ? `Incident #${b.incident_id} · ${esc(b.service)} · ${esc(b.status)}` : 'Deployment-correlated: ' + esc(b.deployment_id)}</b>
     ${b.holding_message ? `<div style="margin-top:4px">Approved holding message: <i>${esc(b.holding_message)}</i></div>` : (b.incident_id ? '<div class="draft" style="margin-top:4px">Holding message is awaiting Support Manager approval.</div>' : '')}
     <div class="small mut" style="margin-top:4px">Evidence: ${esc(b.evidence || '')}</div>
     <div class="row"><button class="btn sec sm" onclick="unlink(${b.incident_id || 0},'${t.ticket_id}')">${ic('x')}Unlink (wrong match)</button>${b.incident_id ? `<button class="btn sec sm" onclick="go('incident',${b.incident_id})">Open incident</button>` : ''}</div></div>` : '';
  const fr = t.sla.first_response, rs = t.sla.resolution;
  return back('tickets', 'Ticket queue') + head(`<span class="mono" style="font-size:.6em;color:var(--mut);display:block;font-family:var(--f-mono);font-weight:500">${t.ticket_id}</span>${esc(clip(t.text, 60))}`, '', `<span class="pill ${t.priority === 'P1' ? 'bad' : ''}">${t.priority}</span><span class="pill">${esc(t.status)}</span>`) + banner +
  `<div class="grid"><div class="card"><h3>Customer message</h3><div class="bubble">${esc(t.text)}</div><div class="small mut">${esc(d.customer?.name)} · ${esc(t.channel)} · ${fmt(t.created_at)}</div>
    <dl class="kv small"><dt>Intent</dt><dd>${esc(t.intent.replace(/_/g, ' '))}${t.manual_queue ? ' <span class="pill draft">manual queue</span>' : ''}</dd><dt>Urgency</dt><dd>${esc(t.urgency)}</dd><dt>Sentiment</dt><dd>${esc(t.sentiment)}</dd><dt>Confidence</dt><dd>${t.confidence}</dd>
    <dt>First response</dt><dd><span class="${fr.state}">${fr.state.replace('_', ' ')}</span> <span class="mut">${fr.elapsed_min}/${fr.limit_min} min</span></dd><dt>Resolution</dt><dd><span class="${rs.state}">${rs.state.replace('_', ' ')}</span> <span class="mut">${rs.elapsed_min}/${rs.limit_min} min</span></dd></dl>
    ${assignBox(t, ag)}
    <div class="row" style="margin-top:14px"><button class="btn gold" onclick="analyze('${t.ticket_id}')">${ic('spark')}Run AI analysis</button><button class="btn sec" onclick="closeT('${t.ticket_id}')">Close ticket</button></div></div>
  <div class="card"><h3>Order</h3>${o ? `<dl class="kv"><dt>Order</dt><dd>${o.order_id}</dd><dt>Items</dt><dd>${esc(o.items.map(i => i.name).join(', '))}</dd><dt>Price</dt><dd>${inr(o.price)}</dd><dt>Category</dt><dd>${esc(o.category)}</dd><dt>Payment</dt><dd>${esc(o.payment_status)}</dd><dt>Delivery</dt><dd>${esc(o.delivery_status)}${o.delivery_date ? ' (' + fmt(o.delivery_date).slice(0, 10) + ')' : ''}</dd><dt>Warranty ends</dt><dd>${o.warranty_end_date ? fmt(o.warranty_end_date).slice(0, 10) : 'n/a'}</dd></dl>` : `<p class="bad">${t.order_id ? 'Order ' + esc(t.order_id) + ' not found' : 'No order linked'}</p>`}
    <h4>Customer history</h4>${d.history.length ? `<button type="button" class="btn sec sm" onclick="openHistory()" aria-haspopup="dialog">${ic('ticket')}View customer history <span class="pill">${d.history.length}</span></button>` : '<div class="small mut">No earlier tickets</div>'}</div></div>
  <div style="height:18px"></div>
  ${r ? recCard(r, t, d, m) : `<div class="card empty">${ic('spark')}<div>No recommendation yet. Run AI analysis to get a policy-grounded draft.</div></div>${manualRefundCard(t, o, m)}`}
  <div class="card"><h3>Activity</h3>${d.replies.map(x => `<div class="reply-item"><div class="small mut">${fmt(x.sent_at)} · ${esc(x.sent_by)}</div><pre>${esc(x.body)}</pre></div>`).join('') || '<div class="small mut">No replies sent yet.</div>'}
   ${d.refunds.map(x => `<div class="small ok" style="padding:3px 0">Refund ${inr(x.amount)} · ${esc(x.status)}</div>`).join('')}
   ${d.approvals.map(x => `<div class="small" style="padding:3px 0">${esc(x.kind)} approval: <b>${esc(x.status)}</b>${x.amount ? ' ' + inr(x.amount) : ''}${x.note ? ' · ' + esc(x.note) : ''}</div>`).join('')}</div>`;
}
function assignBox(t, ag) {
  const me = S.user.username, mgr = S.user.role === 'manager', cur = t.assigned_agent || '';
  const closed = t.status === 'closed', locked = closed || (!mgr && cur && cur !== me);
  const opts = ag.filter(a => mgr || a.username === me || a.username === cur);
  return `<div class="assign"><label for="asg" style="margin-top:0">Assigned to</label><div class="row"><select id="asg" class="field-inline" style="width:auto;min-width:180px" ${locked ? 'disabled' : ''}><option value="">Unassigned</option>${opts.map(a => `<option value="${esc(a.username)}" ${a.username === cur ? 'selected' : ''}>${esc(a.name)}</option>`).join('')}</select>
    ${locked ? `<span class="small mut">${closed ? 'Closed tickets cannot be reassigned.' : 'Only a Support Manager can reassign this ticket.'}</span>` : `<button class="btn sm" onclick="assign('${t.ticket_id}')">${ic('check')}Save</button>${!cur && !mgr ? `<button class="btn sec sm" onclick="assignMe('${t.ticket_id}')">Assign to me</button>` : ''}`}</div></div>`;
}
const assign = id => act(async () => { const v = $('#asg').value; const r = await api(`/tickets/${id}/assign`, { json: { agent: v || null } }); toast(r.assigned_agent ? 'Assigned to ' + agentName(r.assigned_agent) : 'Ticket is now unassigned'); render(); });
const assignMe = id => act(async () => { await api(`/tickets/${id}/assign`, { json: { agent: S.user.username } }); toast('Assigned to you'); render(); });
function recCard(r, t, d, m) {
  const verdict = r.decision === 'eligible' ? 'ok' : r.decision === 'not_eligible' ? 'bad' : 'draft';
  return `<div class="card"><div class="verdict"><h3 style="margin:0">AI recommendation</h3><span class="pill ai">${ic('spark').replace('class="i"', 'class="i" style="width:13px;height:13px"')}${esc(r.generated_by)}</span>
    <span class="pill ${verdict}">${esc(r.decision.replace(/_/g, ' '))}</span><span class="row small mut" style="gap:8px">confidence ${r.confidence} (${esc(r.confidence_label)})<span class="meter"><i data-w="${Math.round(Math.min(1, Math.max(0, r.confidence)) * 100)}"></i></span></span></div>
    ${r.generated_by === 'deterministic-fallback' ? '<div class="small mut">Deterministic fallback: rule checks and retrieved passages, not LLM-generated analysis.</div>' : ''}
    ${r.escalation.length ? `<div class="banner warn" style="margin-top:14px"><b>Escalate to Support Manager:</b> ${r.escalation.map(e => esc(e.code) + ' – ' + esc(e.reason)).join('; ')}<div class="row"><button class="btn warn sm" onclick="escalate('${t.ticket_id}')">${ic('bolt')}Escalate</button></div></div>` : ''}
    <h4>Reasoning</h4><ul class="clean">${r.reasoning.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
    ${r.missing.length ? `<p class="small draft"><b>Missing:</b> ${r.missing.map(esc).join('; ')}</p>` : ''}
    ${r.alternatives.length ? `<p class="small"><b>Alternatives allowed by policy:</b> ${r.alternatives.map(esc).join('; ')}</p>` : ''}
    <h4>Policy cited</h4>${r.citations.map(c => `<details class="cite"><summary><b>${esc(c.label)}</b> ${esc(c.title)}</summary><pre class="small">${esc(c.text)}</pre></details>`).join('')}
    ${r.needs_manager_approval ? '<p class="draft"><b>Manager approval is required before any refund is issued.</b></p>' : ''}
    ${r.reply_warning ? `<p class="bad">${esc(r.reply_warning)}</p>` : ''}
    <label for="reply">Draft reply <span class="mut">(edit before sending)</span></label><textarea id="reply" oninput="$('#cc').textContent=this.value.length+' characters'">${esc(r.draft_reply)}</textarea>
    <div class="row" style="margin-top:12px"><button class="btn" onclick="sendReply('${t.ticket_id}')">${ic('send')}Send reply</button>
    ${r.refund_amount || m ? `<input id="amt" type="number" class="field-inline" style="width:130px" value="${r.refund_amount || ''}" placeholder="Amount (₹)" aria-label="Refund amount"><button class="btn sec" onclick="refund('${t.ticket_id}')">Issue / request refund</button>` : ''}<span class="char" id="cc">${r.draft_reply.length} characters</span></div>
    <details class="more"><summary>Tool calls (${r.tool_calls.length}, via MCP) and retrieved passages</summary>
      ${r.tool_calls.map(c => `<div class="tool"><span class="${c.ok ? 'ok' : 'bad'}">${c.ok ? '✓' : '✗'}</span><span><b>${esc(c.tool)}</b> ${esc(JSON.stringify(c.args))}</span></div>`).join('')}
      ${r.retrieved_passages.map(p => `<div class="small mut">↳ ${esc(p.label)} (score ${p.score})</div>`).join('')}</details>
    <div class="small mut" style="margin-top:12px">${esc(r.disclaimer)}</div></div>`;
}
const analyze = id => act(async () => {
  const th = think('Analysing');
  try { await api(`/tickets/${id}/analyze`, { method: 'POST' }); await th.end(); } catch (e) { th.fail(); throw e; }
  toast('Analysis ready. Review the draft before sending.'); render();
});
const sendReply = id => act(async () => { await api(`/tickets/${id}/reply`, { json: { body: $('#reply').value } }); toast('Reply sent'); render(); });
const closeT = id => act(async () => { if (!await confirmBox({ title: 'Close this ticket?', text: `${id} will leave the open queue.`, ok: 'Close ticket' })) return; await api(`/tickets/${id}/close`, { method: 'POST' }); toast('Ticket closed'); render(); });
const escalate = id => act(async () => { await api(`/tickets/${id}/escalate`, { method: 'POST' }); toast('Escalation sent to the Support Manager'); render(); });
function manualRefundCard(t, o, isMgr) {
  if (!o) return '';
  return `<div class="card"><h3>Analysis not possible?</h3>
    <p class="small mut">If the AI analysis cannot run (for example the tool server is down), you can still ask for a refund. The eligibility checks will <b>not</b> have been run, so the request is labelled <span class="pill draft">No AI analysis</span> for the manager, who decides.${isMgr ? ' As a manager you can issue it directly.' : ''}</p>
    <label for="mnote">Why is this being requested without an analysis? <span class="mut">(required)</span></label>
    <textarea id="mnote" rows="3" placeholder="e.g. Tool server was down; customer sent photos of the damaged item and the order is within 7 days." oninput="$('#mnerr').textContent=''"></textarea>
    <div class="small bad" id="mnerr" role="alert"></div>
    <div class="row" style="margin-top:12px"><input id="mamt" type="number" class="field-inline" style="width:130px" placeholder="Amount (₹)" aria-label="Refund amount, manual request"><button class="btn sec" onclick="manualRefund('${t.ticket_id}')">${isMgr ? 'Issue refund without AI analysis' : 'Request refund without AI analysis'}</button></div></div>`;
}
const manualRefund = id => act(async () => {
  const a = parseFloat($('#mamt').value), note = $('#mnote').value.trim();
  if (note.length < 10) { $('#mnerr').textContent = 'Add a note (at least 10 characters) explaining why there is no AI analysis.'; $('#mnote').focus(); return; }
  if (!(a > 0)) throw new Error('Enter a refund amount first');
  const r = await api(`/tickets/${id}/refund`, { json: { amount: a, note, manual: true } });
  toast(r.status === 'issued' ? 'Refund issued (simulated), no AI analysis' : 'Sent to the Support Manager, labelled "No AI analysis"'); render();
});
const refund = id => act(async () => { const a = parseFloat($('#amt').value); if (!(a > 0)) throw new Error('Enter a refund amount first'); const r = await api(`/tickets/${id}/refund`, { json: { amount: a } }); toast(r.status === 'issued' ? 'Refund issued (simulated)' : 'Sent to the Support Manager for approval'); render(); });
const unlink = (iid, tid) => act(async () => { await api(`/incidents/${iid}/unlink/${tid}`, { method: 'POST' }); toast('Ticket unlinked'); render(); });

/* ---------------------------------------------------------------- incidents */
async function viewIncidents() {
  const is = await api('/incidents'), open = is.filter(i => i.status === 'open').length;
  return head('Incidents', `${open} open of ${is.length}. Ticket surges are matched to monitoring signals and deployments.`, `<button class="btn" onclick="detect()">${ic('pulse')}Run detection</button>`) +
    `<div class="card"><div class="tbl-wrap"><table><thead><tr><th>#</th><th>Service</th><th>Issue</th><th>Status</th><th>Started</th><th>Deployment</th><th>Impact</th><th>Alerts</th></tr></thead><tbody>
    ${is.length ? is.map(i => `<tr class="click" onclick="go('incident',${i.incident_id})"><td class="id">${i.incident_id}</td><td><b>${esc(i.service)}</b></td><td>${esc(i.issue.replace(/_/g, ' '))}</td>
    <td><span class="pill ${i.status === 'open' ? 'bad live' : 'ok'}"><i class="dot"></i>${esc(i.status)}</span></td><td>${fmt(i.started_at)}</td><td class="id">${esc(i.deployment_id || '—')}</td>
    <td>${i.impact.tickets} tickets · ${i.impact.orders} orders</td><td>${i.alert_count}</td></tr>`).join('') : `<tr><td colspan="8"><div class="empty">${ic('pulse')}<div>No incidents. Run detection to scan the latest metrics.</div></div></td></tr>`}</tbody></table></div></div>`;
}
const detect = () => act(async () => { const r = await api('/detect', { method: 'POST' }); const n = Object.entries(r).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${typeof v === 'object' ? JSON.stringify(v) : v}`).join(' · '); toast('Detection finished. ' + n); render(); });

async function viewIncident() {
  const i = await api('/incidents/' + S.id), s = i.summary, m = S.user.role === 'manager', res = i.status === 'resolved';
  return back('incidents', 'Incidents') + head(`${esc(i.service)}: ${esc(i.issue.replace(/_/g, ' '))}`, `Incident #${i.incident_id} · started ${fmt(i.started_at)} · ${i.alert_count} alerts collapsed`, `<span class="pill ${res ? 'ok' : 'bad live'}"><i class="dot"></i>${esc(i.status)}</span>`) +
  `<div class="tiles"><div class="tile t-red"><div class="ico">${ic('ticket')}</div><div><b data-count="${i.impact.tickets}">0</b><span>Tickets affected</span></div></div><div class="tile t-warn"><div class="ico">${ic('queue')}</div><div><b data-count="${i.impact.orders}">0</b><span>Orders affected</span></div></div><div class="tile"><div class="ico">${ic('bolt')}</div><div><b style="font-size:20px">${i.deployment ? esc(i.deployment.deployment_id) : 'None'}</b><span>${i.deployment ? esc(i.deployment.service + ' ' + i.deployment.version) : 'No deployment linked'}</span></div></div></div>
  <div class="grid"><div class="card"><h3>Evidence</h3><ul class="clean">${i.evidence.map(e => `<li>${esc(e)}</li>`).join('')}</ul>
    ${i.deployment ? `<p class="small mut">Deployed ${fmt(i.deployment.deployed_at)}</p>` : '<p class="small mut">No deployment linked, so a deployment cannot be named as the cause.</p>'}
    <div class="row" style="margin-top:12px"><button class="btn gold" onclick="summarize(${i.incident_id})">${ic('spark')}Generate AI summary</button></div></div>
  <div class="card"><div class="row between"><h3 style="margin:0">Holding message</h3><span class="pill ${i.message_status === 'approved' ? 'ok' : 'draft'}">${esc(i.message_status)}</span></div>
    ${m ? `<label for="hm">Message shown to agents</label><textarea id="hm" style="min-height:120px">${esc(i.holding_message)}</textarea><div class="row" style="margin-top:10px"><button class="btn" onclick="approveMsg(${i.incident_id})">${ic('check')}Approve &amp; publish to agents</button></div>
    <label for="rn">Resolution note</label><input id="rn" placeholder="What fixed it?"><div class="row" style="margin-top:10px"><button class="btn warn" onclick="resolveInc(${i.incident_id})" ${res ? 'disabled' : ''}>Resolve incident</button></div>`
      : `<div class="bubble">${esc(i.holding_message)}</div><div class="small mut">Only a Support Manager can approve this message or resolve the incident.</div>`}
    ${i.resolved_note ? `<p class="small ok">Resolved by ${esc(i.resolved_by)}: ${esc(i.resolved_note)}</p>` : ''}</div></div><div style="height:18px"></div>
  ${s ? summaryCard(s) : `<div class="card empty">${ic('spark')}<div>No AI summary yet. Generate one to get suspected cause, evidence and runbook steps.</div></div>`}
  <div class="card"><h3>Linked tickets (${i.tickets.length})</h3>${i.hidden_tickets ? `<p class="small mut" style="margin:-6px 0 10px">${i.hidden_tickets} more linked ticket${i.hidden_tickets > 1 ? 's are' : ' is'} assigned to other agents and not shown here. They are included in the impact numbers above.</p>` : ''}<div class="tbl-wrap"><table><thead><tr><th>Ticket</th><th>Order</th><th>Created</th><th></th></tr></thead><tbody>
    ${i.tickets.map(t => `<tr><td class="id"><a href="#" onclick="go('ticket','${t.ticket_id}');return false">${t.ticket_id}</a></td><td class="id">${t.order_id || ''}</td><td>${fmt(t.created_at)}</td>
    <td style="text-align:right"><button class="btn sec sm" onclick="unlink(${i.incident_id},'${t.ticket_id}')">Unlink</button></td></tr>`).join('') || `<tr><td colspan="4"><div class="empty">No linked tickets</div></td></tr>`}</tbody></table></div>
    ${i.tickets[0] ? `<div class="small mut">Why linked: ${esc(i.tickets[0].link_evidence)}</div>` : ''}</div>`;
}
function summaryCard(s) {
  return `<div class="card"><div class="verdict"><h3 style="margin:0">AI incident summary</h3><span class="pill ai">${esc(s.generated_by)}</span><span class="row small mut" style="gap:8px">confidence ${s.confidence} (${esc(s.confidence_label)})<span class="meter"><i data-w="${Math.round(Math.min(1, Math.max(0, s.confidence)) * 100)}"></i></span></span></div>
   ${s.generated_by === 'deterministic-fallback' ? '<div class="small mut">Deterministic fallback: structured facts and retrieved runbook passages, not LLM-generated analysis.</div>' : ''}
   ${s.narrative ? `<p>${esc(s.narrative)}</p>` : ''}
   <h4>Suspected cause</h4><p style="margin:0">${esc(s.suspected_cause)}</p><h4>Evidence</h4><ul class="clean">${s.evidence.map(e => `<li>${esc(e)}</li>`).join('')}</ul>
   <p class="small"><b>Affected:</b> ${s.affected.tickets} tickets · ${s.affected.orders} orders</p>
   ${s.missing_data.length ? `<div class="banner warn"><b>Data missing</b><div>${s.missing_data.map(esc).join('; ')}</div></div>` : ''}
   ${s.next_checks.length ? `<h4>Next checks needed</h4><ul class="clean">${s.next_checks.map(e => `<li>${esc(e)}</li>`).join('')}</ul>` : ''}
   <h4>Recommended runbook steps <span style="font-weight:400">${esc(s.runbook_note)}</span></h4><ol class="steps">${s.recommended_runbook_steps.map(x => `<li>${esc(x.step)} <span class="mut small">[${esc(x.citation)}]</span></li>`).join('')}</ol>
   ${s.past_incident_example ? `<details class="cite"><summary><b>${esc(s.past_incident_example.citation)}</b> <span class="mut small">past incident</span></summary><pre class="small">${esc(s.past_incident_example.text)}</pre></details>` : ''}
   <h4>Draft customer message <span class="pill draft">${esc(s.message_status)}</span></h4><div class="bubble">${esc(s.draft_customer_message)}</div>
   <details class="more"><summary>Tool calls (${s.tool_calls.length}, via MCP)</summary>${s.tool_calls.map(c => `<div class="tool"><span class="${c.ok ? 'ok' : 'bad'}">${c.ok ? '✓' : '✗'}</span><span><b>${esc(c.tool)}</b> ${esc(JSON.stringify(c.args))}</span></div>`).join('')}</details></div>`;
}
const summarize = id => act(async () => {
  const th = think('Summarising');
  try { await api(`/incidents/${id}/summarize`, { method: 'POST' }); await th.end(); } catch (e) { th.fail(); throw e; }
  toast('Summary ready'); render();
});
const approveMsg = id => act(async () => { await api(`/incidents/${id}/message/approve`, { json: { text: $('#hm').value } }); toast('Holding message approved'); render(); });
const resolveInc = id => act(async () => { if (!await confirmBox({ title: 'Resolve this incident?', text: 'Agents will stop seeing the incident banner on linked tickets.', ok: 'Resolve incident', danger: true })) return; await api(`/incidents/${id}/resolve`, { json: { note: $('#rn').value } }); toast('Incident resolved'); render(); });

/* ---------------------------------------------------------------- approvals / audit / tools */
async function viewApprovals() {
  const a = await api('/approvals');
  return head('Approvals', 'Refunds and escalations that need a Support Manager decision.') +
    `<div class="card">${a.length ? `<div class="tbl-wrap"><table><thead><tr><th>#</th><th>Kind</th><th>Ticket</th><th>Amount</th><th>Requested by</th><th></th></tr></thead><tbody>${a.map(x => `<tr><td class="id">${x.id}</td><td>${esc(x.kind)}${x.analysis_mode==='manual'?' <span class="pill draft" title="Requested without a saved AI analysis: the eligibility checks were not run.">No AI analysis</span>':''}${x.note&&x.kind==='refund'?`<div class="small mut">${esc(clip(x.note,120))}</div>`:''}</td>
   <td class="id"><a href="#" onclick="go('ticket','${x.ticket_id}');return false">${x.ticket_id}</a></td><td>${x.amount ? inr(x.amount) : '—'}</td><td>${esc(x.requested_by)}</td>
   <td><div class="row" style="justify-content:flex-end"><button class="btn sm" onclick="decide(${x.id},true)">${ic('check')}Approve</button><button class="btn warn sm" onclick="decide(${x.id},false)">Reject</button></div></td></tr>`).join('')}</tbody></table></div>` : `<div class="empty">${ic('shield')}<div>Nothing waiting for you.</div></div>`}</div>`;
}
const decide = (id, ok) => act(async () => {
  if (!ok && !await confirmBox({ title: 'Reject this request?', text: 'The agent will see it as rejected.', ok: 'Reject', danger: true })) return;
  await api(`/approvals/${id}/decide`, { json: { approve: ok, note: ok ? 'Approved' : 'Rejected' } }); toast(ok ? 'Approved' : 'Rejected'); render();
});
const auditRows = () => { const q = S.aq?.toLowerCase() || ''; const r = S.audit.filter(x => !q || JSON.stringify(x).toLowerCase().includes(q)); return r.length ? r.map(x => `<tr><td class="mono">${fmt(x.ts)}</td><td>${esc(x.actor)}</td><td><span class="pill">${esc(x.action)}</span></td><td class="mono">${esc(x.ref)}</td><td class="small mut">${esc(clip(x.detail || '', 140))}</td></tr>`).join('') : `<tr><td colspan="5"><div class="empty">No matching entries</div></td></tr>`; };
function setAq(v) { S.aq = v; $('#arows').innerHTML = auditRows(); }
async function viewAudit() {
  S.audit = await api('/audit');
  return head('Audit log', 'Every human action and AI run, in order.', `<div class="search">${ic('search')}<input placeholder="Filter log" value="${esc(S.aq || '')}" oninput="setAq(this.value)" aria-label="Filter audit log"></div>`) +
    `<div class="card"><div class="tbl-wrap"><table><thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Ref</th><th>Detail</th></tr></thead><tbody id="arows">${auditRows()}</tbody></table></div></div>`;
}
async function viewTools() {
  const st = await api('/status');
  return head('Import & status', 'Load data and test document search.') +
  `<div class="card"><h3>Knowledge documents</h3><p class="mut" style="margin-top:-6px">Policy and runbook files the copilot searches and cites. Supported: Markdown, text, Word (.docx) and PDF.</p>
   ${st.documents.length ? `<div class="tbl-wrap"><table style="min-width:420px"><thead><tr><th>File</th><th>Format</th><th>Size</th><th>Indexed</th></tr></thead><tbody>${st.documents.map(x => `<tr><td>${esc(x.name)}</td><td><span class="pill">${esc(x.format)}</span></td><td>${x.kb} KB</td><td>${x.indexed ? '<span class="pill ok">yes</span>' : '<span class="pill draft">skipped: same name in a preferred format</span>'}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">No documents found in the docs folder.</div>'}</div>
  <div class="card"><h3>Import files</h3><div class="row"><select id="ik" class="field-inline" style="width:auto" aria-label="Data type"><option>tickets</option><option>metrics</option><option>heartbeats</option><option>deployments</option></select>
   <select id="if" class="field-inline" style="width:auto" aria-label="Format"><option>csv</option><option>json</option></select><button class="btn" onclick="doImport()">${ic('up')}Import</button></div>
   <div class="drop" id="drop" onclick="$('#file').click()" ondragover="event.preventDefault();this.classList.add('over')" ondragleave="this.classList.remove('over')" ondrop="dropFile(event)">${ic('up')}<b id="fname">Drop a file here or click to choose</b><span class="small">CSV or JSON. Bad rows are rejected with a reason.</span></div>
   <input id="file" type="file" hidden onchange="$('#fname').textContent=this.files[0]?.name||'Drop a file here or click to choose'"><div id="imp" class="import-out"></div></div>
  <div class="card"><h3>Search documents</h3><div class="row"><div class="search" style="max-width:none">${ic('search')}<input id="rq" placeholder="e.g. payment failed rollback" onkeydown="if(event.key==='Enter')ragSearch()" aria-label="Search query"></div>
   <select id="rk" class="field-inline" style="width:auto" aria-label="Document set"><option value="handbook">handbook</option><option value="runbook">runbooks</option></select><button class="btn" onclick="ragSearch()">Search</button></div><div id="rres" style="margin-top:12px"></div></div>`;
}
function dropFile(e) { e.preventDefault(); e.currentTarget.classList.remove('over'); const f = e.dataTransfer.files[0]; if (!f) return; const dt = new DataTransfer(); dt.items.add(f); $('#file').files = dt.files; $('#fname').textContent = f.name; const ext = f.name.split('.').pop().toLowerCase(); if (['csv', 'json'].includes(ext)) $('#if').value = ext; }
async function doImport() {
  const f = $('#file').files[0]; if (!f) return toast('Choose a file first', 'err');
  await act(async () => {
    const r = await api(`/import/${$('#ik').value}?format=${$('#if').value}`, { body: await f.text() });
    const n = Object.entries(r).filter(([, v]) => typeof v === 'number').map(([k, v]) => `<span class="pill ${/reject|error|fail/i.test(k) && v ? 'bad' : 'ok'}">${esc(k.replace(/_/g, ' '))}: ${v}</span>`).join('');
    $('#imp').innerHTML = `<div class="stat-row">${n}</div><details class="more" open><summary>Full result</summary><pre class="small mono">${esc(JSON.stringify(r, null, 2))}</pre></details>`;
    toast('Import finished');
  });
}
async function ragSearch() {
  await act(async () => {
    const q = $('#rq').value.trim(); if (!q) throw new Error('Type something to search for');
    const r = await api(`/rag/search?q=${encodeURIComponent(q)}&kind=${$('#rk').value}`);
    $('#rres').innerHTML = r.results.length ? r.results.map(x => `<details class="cite" open><summary><b>${esc(x.label)}</b> ${esc(x.title)} <span class="mut small">score ${x.score}</span></summary><pre class="small">${esc(clip(x.text, 400))}</pre></details>`).join('') : '<div class="empty">No passages found</div>';
  });
}
render();
