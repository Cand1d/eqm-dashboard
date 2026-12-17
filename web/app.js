'use strict';
/* One page, one chart component. Every model arrives as a small JSON file when its row is opened:
   {title, asof, question, facts: [[label, text]], chart | table}. A new model needs no code here. */
const $ = (q, el = document) => el.querySelector(q), T = s => Date.parse(s + 'T00:00:00Z');
const COLOR = { ink: '#17212b', low: '#257de0', high: '#f47230', gray: '#98a4af', wave: '#b5820a' };
const WASH = { low: '#cfe3fa', high: '#fbd9c5' }, GRID = '#e4e8ec', MUTE = '#5d6b78';
const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const date = s => { const d = new Date(T(s)); return `${MON[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`; };
const month = s => { const d = new Date(T(s)); return `${MON[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
const num = (v, n = 0) => v.toLocaleString('en-US', { minimumFractionDigits: n, maximumFractionDigits: n });
const usd = v => '$' + (v >= 1e4 ? num(Math.round(v / 100) * 100) : v >= 100 ? num(v) : num(v, 2));
const pct = v => (v < 0 ? '\u2212' : '+') + num(Math.abs(v) * 100) + '%';
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const cache = {};
const load = path => cache[path] ||= EMBED ? Promise.resolve(EMBED[path]) : fetch(`${path}?d=${SUMMARY.built.replace(/\W/g, '')}`)
  .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).catch(e => { delete cache[path]; throw e; });

/* ---------- time line under the answer ---------- */
function strip() {
  const el = $('#strip'), s = SUMMARY.strip, W = el.clientWidth, a = T(s.from), z = T(s.to), y = 44, narrow = W < 560;
  const x = d => 6 + (Math.min(Math.max(T(d), a), z) - a) / (z - a) * (W - 12);
  const marks = [{ at: 0, end: 'start', l: ['Top', month(s.from)] }];
  let g = `<line x1="6" x2="${W - 6}" y1="${y}" y2="${y}" stroke="${GRID}" stroke-width="4" stroke-linecap="round"/>`;
  s.windows.forEach(([f, t, k]) => {
    g += `<line x1="${x(f)}" x2="${x(t)}" y1="${y}" y2="${y}" stroke="${k === 'low' ? '#9dc8f7' : '#f9b998'}" stroke-width="10" stroke-linecap="round"/>`;
    const when = f > s.now ? 'from ' + month(f) : t >= s.now ? 'until ' + month(t) : 'ended ' + month(t), last = x(t) > W - 60;
    marks.push({ at: last ? W : (x(f) + x(t)) / 2, end: last ? 'end' : 'middle', l: [k === 'low' ? 'Low window' : 'Top window', when] });
  });
  if (s.halving) {
    g += `<line x1="${x(s.halving)}" x2="${x(s.halving)}" y1="${y - 9}" y2="${y + 9}" stroke="${COLOR.gray}" stroke-width="2"/>`;
    marks.push({ at: x(s.halving), end: 'middle', l: ['Halving', (s.halving > s.now ? 'around ' : '') + month(s.halving)] });
  }
  g += `<circle cx="6" cy="${y}" r="6" fill="${COLOR.high}"/><circle cx="${x(s.now)}" cy="${y}" r="9" fill="${COLOR.ink}" stroke="#fff" stroke-width="3"/>`;
  const n = x(s.now);
  g += `<text class="now" x="${n}" y="22" text-anchor="${n < 24 ? 'start' : n > W - 24 ? 'end' : 'middle'}">Today</text>`;
  const est = l => Math.max(...l.map(q => q.length)) * (narrow ? 6 : 6.6);          // drop a label rather than let two collide
  const box = m => { const w = est(m.l); return m.end === 'start' ? [m.at, m.at + w] : m.end === 'end' ? [m.at - w, m.at] : [m.at - w / 2, m.at + w / 2]; };
  const placed = [];
  [marks[0], ...marks.slice(1).sort((p, q) => (q.end === 'end') - (p.end === 'end'))].forEach(m => {
    const b = box(m);
    if (placed.some(p => b[0] < p[1] + 3 && b[1] > p[0] - 3)) return;
    placed.push(b);
    m.l.forEach((t, i) => { g += `<text x="${m.at}" y="${y + 30 + 16 * i}" text-anchor="${m.end}" ${narrow ? 'style="font-size:12px"' : ''}>${t}</text>`; });
  });
  el.innerHTML = `<svg height="92" viewBox="0 0 ${W} 92" role="img" aria-label="${marks.map(m => m.l.join(' ')).join(', ')}">${g}</svg>`;
}

/* ---------- chart ---------- */
function chart(el, o, range) {
  const W = el.clientWidth, H = W < 560 ? 280 : 360, pts = o.unit === 'pts', L = pts ? 34 : 68, R = 10, top = 10, bottom = 26;
  const first = o.rows.find(r => r.slice(1).every(v => v != null)) || o.rows[0], lastRow = o.rows[o.rows.length - 1];
  let from = o.from || (o.ranges ? first[0] : o.rows[0][0]);
  if (range) { const d = new Date(T(lastRow[0])); d.setUTCFullYear(d.getUTCFullYear() - range); from = d.toISOString().slice(0, 10) > from ? d.toISOString().slice(0, 10) : from; }
  const x0 = T(from), x1 = T(o.to || lastRow[0]), rows = o.rows.filter(r => T(r[0]) >= x0 && T(r[0]) <= x1);
  const vals = rows.flatMap(r => r.slice(1)).filter(v => v != null);
  const lo = o.min != null ? o.min : Math.min(...vals) * .9, hi = o.max != null ? o.max : Math.max(...vals) * 1.15;
  const f = o.log ? Math.log10 : v => v, X = s => L + (T(s) - x0) / (x1 - x0) * (W - L - R);
  const Y = v => top + (1 - (f(Math.min(hi, Math.max(lo, v))) - f(lo)) / (f(hi) - f(lo))) * (H - top - bottom);
  let ticks = o.ticks;
  if (!ticks) {
    const span = f(hi) - f(lo), steps = span > 2.2 ? [1] : span > .9 ? [1, 3] : span > .45 ? [1, 2, 3, 5, 7] : [1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9];
    ticks = [];
    for (let e = -3; e < 8; e++) for (const m of steps) if (m * 10 ** e >= lo && m * 10 ** e <= hi) ticks.push(m * 10 ** e);
  }
  const label = v => pts ? num(v) : '$' + num(v, v < 1 ? (v < .1 ? 2 : 1) : v < 10 && v % 1 ? 1 : 0);
  let g = '';
  (o.bands || []).forEach(([a, b, c]) => { if (T(b) > x0 && T(a) < x1) { const p = X(T(a) < x0 ? from : a); g += `<rect x="${p}" y="${top}" width="${Math.max(2, Math.min(X(b), W - R) - p)}" height="${H - top - bottom}" fill="${WASH[c]}"/>`; } });
  ticks.forEach(v => { g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${GRID}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${label(v)}</text>`; });
  const years = (x1 - x0) / 31557600000, step = W < 560 ? (years > 9 ? 4 : years > 4 ? 2 : 1) : years > 12 ? 2 : 1;
  for (let y = new Date(x0).getUTCFullYear() + 1; y <= new Date(x1).getUTCFullYear(); y++) {
    const p = X(y + '-01-01');
    if (y % step === 0 && p < W - R - 12) g += `<text x="${p}" y="${H - 6}" text-anchor="middle">${y}</text><line x1="${p}" x2="${p}" y1="${H - bottom}" y2="${H - bottom + 4}" stroke="${COLOR.gray}"/>`;
  }
  if (o.line != null) g += `<line x1="${L}" x2="${W - R}" y1="${Y(o.line)}" y2="${Y(o.line)}" stroke="${MUTE}" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  for (let i = o.series.length; i > 0; i--) {                                          // the price goes on top
    let d = '', pen = false;
    rows.forEach(r => { if (r[i] == null) return; d += (pen ? 'L' : 'M') + X(r[0]).toFixed(1) + ' ' + Y(r[i]).toFixed(1); pen = true; });
    g += `<path d="${d}" fill="none" stroke="${COLOR[o.series[i - 1][1]]}" stroke-width="${i === 1 ? 2 : 1.75}" stroke-linejoin="round"/>`;
  }
  (o.dots || []).forEach(([x, y, c]) => { if (T(x) >= x0 && T(x) <= x1) g += `<circle cx="${X(x)}" cy="${Y(y)}" r="5" fill="${COLOR[c]}" stroke="#fff" stroke-width="2"/>`; });
  const now = [...rows].reverse().find(r => r[1] != null);
  g += `<circle cx="${X(now[0])}" cy="${Y(now[1])}" r="5.5" fill="${COLOR[o.series[0][1]]}" stroke="#fff" stroke-width="2"/>`;
  el.innerHTML = `<svg height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Chart: ${esc(o.series.map(s => s[0]).join(', '))}">${g}<line class="cross" y1="${top}" y2="${H - bottom}" stroke="${COLOR.gray}" visibility="hidden"/></svg><div class="tip"></div>`;
  const tip = $('.tip', el), cross = $('.cross', el), xs = rows.map(r => T(r[0]));
  const move = e => {
    const t = x0 + (e.clientX - el.getBoundingClientRect().left - L) / (W - L - R) * (x1 - x0);
    let k = 0; xs.forEach((v, i) => { if (Math.abs(v - t) < Math.abs(xs[k] - t)) k = i; });
    const r = rows[k], p = X(r[0]);
    cross.setAttribute('x1', p); cross.setAttribute('x2', p); cross.setAttribute('visibility', 'visible');
    tip.innerHTML = `<b>${date(r[0])}</b>` + o.series.map((s, i) => r[i + 1] == null ? '' : `${esc(s[0])}: ${pts ? num(r[i + 1], 1) : usd(r[i + 1])}`).filter(Boolean).join('<br>');
    tip.style.display = 'block';
    const w = tip.offsetWidth; tip.style.left = Math.max(0, Math.min(p + 12 + w > W ? p - w - 12 : p + 12, W - w)) + 'px';
  };
  el.onpointermove = el.onpointerdown = move;
  el.onpointerleave = () => { tip.style.display = 'none'; cross.setAttribute('visibility', 'hidden'); };
}
const legend = o => '<div class="legend">' + [...o.series.map(s => ['', COLOR[s[1]], s[0]]), ...(o.band_names || []).map(b => ['band', WASH[b[1]], b[0]]), ...(o.dot_names || []).map(b => ['dot', COLOR[b[1]], b[0]])]
  .map(([k, c, n]) => `<span><i class="${k}" style="background:${c}"></i>${esc(n)}</span>`).join('') + '</div>';
function table(t) {
  if (!t.grid) return `<div class="log"><table><tr>${t.head.map(h => `<th>${h}</th>`).join('')}</tr>${t.rows.map(r => `<tr>${r.map((c, i) => `<td${i ? ` data-l="${t.head[i]}"` : ''}>${esc(c)}</td>`).join('')}</tr>`).join('')}</table></div><div style="height:18px"></div>`;
  return `<div class="scroll"><table class="num"><tr>${t.head.map(h => `<th>${h}</th>`).join('')}</tr>${t.grid.map(r => `<tr><td>${r[0][0]}</td>${r.map(([y, v, done]) => v == null ? `<td style="color:${MUTE}">${y}</td>` : `<td style="background:var(--${v < 0 ? 'highwash' : 'lowwash'})">${pct(v)}${done ? '' : ' so far'}</td>`).join('')}</tr>`).join('')}</table></div>`;
}

/* ---------- panels ---------- */
let draws = [];                                                                         // redraw on resize
async function model(el, path, id) {
  el.innerHTML = '<p class="asof">Loading</p>';
  let m;
  try { m = await load(path); } catch (e) { el.innerHTML = '<p>The data did not load. Please try again.</p>'; return; }
  const c = m.chart, late = SUMMARY.late[id];
  el.innerHTML = `<p class="question">${esc(m.question)}</p>` + (c && c.ranges ? `<div class="mini">${[['2 years', 2], ['5 years', 5], ['All', 0]].map(([n, v]) => `<button data-r="${v}" aria-pressed="${!v}">${n}</button>`).join('')}</div>` : '')
    + (c ? '<div class="plot"></div>' + legend(c) : table(m.table)) + `<dl>${m.facts.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`
    + `<p class="asof">Data to ${date(m.asof)}${late ? '. A source did not answer, this is the last good version' : ''}.</p>`;
  if (!c) return;
  const plot = $('.plot', el); let range = 0;
  const draw = () => { if (plot.isConnected && plot.clientWidth) chart(plot, c, range); };
  el.querySelectorAll('.mini button').forEach(b => b.onclick = () => { range = +b.dataset.r; el.querySelectorAll('.mini button').forEach(x => x.setAttribute('aria-pressed', x === b)); draw(); });
  draws = draws.filter(d => d.el.isConnected).concat({ el: plot, draw }); draw();
}
let n = 0;
function row(parent, cls, inner, open) {
  const d = document.createElement('div'), id = 'p' + (++n); d.className = 'item';
  d.innerHTML = `<button class="row ${cls}" aria-expanded="false" aria-controls="${id}">${inner}<i></i></button><div class="panel" id="${id}" hidden></div>`;
  const b = $('.row', d), p = $('.panel', d);
  b.onclick = () => { const on = p.hidden; p.hidden = !on; b.setAttribute('aria-expanded', on); if (on && !p.firstChild) open(p); else if (on) draws.forEach(x => x.draw()); };
  parent.appendChild(d); return b;
}
const rowsById = {};
SUMMARY.groups.forEach(g => {
  rowsById[g.id] = row($('#groups'), '', `<span><b>${g.name}</b><span>${g.question}</span></span><span class="said">${esc(g.said[0])}<span>${esc(g.said[1])}</span></span>`, p => {
    const show = k => { p.querySelectorAll('.pills button').forEach(b => b.setAttribute('aria-pressed', b.dataset.m === k)); model($('.body', p), `data/${k}.json`, k); };
    p.innerHTML = (g.models.length > 1 ? `<div class="pills">${g.models.map(([k, t]) => `<button data-m="${k}" aria-pressed="false">${t}</button>`).join('')}</div>` : '') + '<div class="body"></div>';
    p.querySelectorAll('.pills button').forEach(b => b.onclick = () => show(b.dataset.m));
    show(g.models[0][0]);
  });
});
SUMMARY.coins.forEach(c => row($('#coins'), 'coin', `<b>${c.name}</b><span>${usd(c.price)}</span><span class="m">${pct(c.from_high)} from high</span><small>${c.calibrated ? `EQM ${num(c.risk, 1)}` : ''}</small>`,
  p => { p.innerHTML = '<div class="body"></div>'; model($('.body', p), `data/${c.model}.json`, c.model); }));
rowsById.archive = row($('#archive'), '', '<span><b>Archive</b><span>Ideas and assets no longer updated</span></span><span></span>', async p => {
  p.className = 'panel old';
  const a = await load('archive/index.json');
  p.innerHTML = '<div></div>';
  a.ideas.forEach(i => row(p.firstChild, '', `<span><b>${i.title}<small>${i.why}</small></b></span>`, q => {
    q.innerHTML = `<p>${esc(i.text)}</p><p class="asof">As of ${date(a.asof)}.</p>${i.image ? `<img loading="lazy" alt="How ${esc(i.title)} looked" src="${i.image.startsWith('data:') ? i.image : 'archive/' + i.image}">` : ''}`; }));
  row(p.firstChild, '', `<span><b>Stocks, metals, ETH and DOGE<small>${a.assets.length} assets</small></b></span>`, q => {
    q.innerHTML = `<p style="margin-bottom:12px">${esc(a.assets_note)}</p><div class="scroll"><table><tr><th>Asset</th><th>Price</th><th>EQM risk</th><th>Model</th><th>Last update</th></tr>${a.assets.map(([k, name, pr, r, s, d]) => `<tr><td><button data-a="${k}">${name}</button></td><td>${usd(pr)}</td><td>${num(r, 1)}</td><td>${s}</td><td>${date(d)}</td></tr>`).join('')}</table></div><div class="body"></div>`;
    q.querySelectorAll('button[data-a]').forEach(b => b.onclick = () => model($('.body', q), `archive/${b.dataset.a.toLowerCase()}.json`, b.dataset.a).then(() => $('.body', q).scrollIntoView({ block: 'nearest' })));
  });
});
const late = Object.entries(SUMMARY.late).map(([k, d]) => { const t = SUMMARY.groups.flatMap(g => g.models).find(m => m[0] === k); return `${t ? t[1] : k.replace('eqm-', '').toUpperCase()} (${date(d)})`; });
if (late.length) $('#late').textContent = `Not refreshed today: ${late.join(', ')}.`;
strip();
let width = innerWidth;
addEventListener('resize', () => { if (innerWidth === width) return; width = innerWidth; strip(); draws.forEach(d => d.draw()); });
const open = () => { const [g, m] = location.hash.slice(1).split('/'), b = rowsById[g]; if (!b) return; if (b.getAttribute('aria-expanded') !== 'true') b.click(); if (m) { const q = $(`[data-m="${m}"]`); if (q) q.click(); } b.scrollIntoView(); };
open(); addEventListener('hashchange', open);
