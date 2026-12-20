'use strict';
/* One page, one chart component. Every model arrives as a small JSON file when its chart scrolls into view:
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
function chart(el, o, range, small) {
  const W = el.clientWidth, H = small ? 150 : W < 440 ? 240 : 300, pts = o.unit === 'pts', L = small ? 42 : pts ? 34 : 68, R = 10, top = 10, bottom = 26;
  const first = o.rows.find(r => r.slice(1).every(v => v != null)) || o.rows[0], lastRow = o.rows[o.rows.length - 1];
  let from = o.from || (o.ranges ? first[0] : o.rows[0][0]);
  if (range) { const d = new Date(T(lastRow[0])); d.setUTCFullYear(d.getUTCFullYear() - range); from = d.toISOString().slice(0, 10) > from ? d.toISOString().slice(0, 10) : from; }
  const x0 = T(from), x1 = T(o.to || lastRow[0]), rows = o.rows.filter(r => T(r[0]) >= x0 && T(r[0]) <= x1);
  const series = o.series, vals = rows.flatMap(r => r.slice(1, series.length + 1)).filter(v => v != null);
  const lo = o.min != null ? o.min : Math.min(...vals) * .9, hi = o.max != null ? o.max : Math.max(...vals) * 1.15;
  const f = o.log ? Math.log10 : v => v, X = s => L + (T(s) - x0) / (x1 - x0) * (W - L - R);
  const Y = v => top + (1 - (f(Math.min(hi, Math.max(lo, v))) - f(lo)) / (f(hi) - f(lo))) * (H - top - bottom);
  let ticks = o.ticks;
  if (!ticks) {
    const span = f(hi) - f(lo), steps = span > 2.2 ? [1] : span > .9 ? [1, 3] : span > .45 ? [1, 2, 3, 5, 7] : [1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9];
    ticks = [];
    for (let e = -3; e < 8; e++) for (const m of steps) if (m * 10 ** e >= lo && m * 10 ** e <= hi) ticks.push(m * 10 ** e);
  }
  const label = v => pts ? num(v) : v === 0 ? '$0' : '$' + num(v, v < 1 ? (v < .1 ? 2 : 1) : v < 10 && v % 1 ? 1 : 0);
  let g = '';
  (o.bands || []).forEach(([a, b, c]) => { if (T(b) > x0 && T(a) < x1) { const p = X(T(a) < x0 ? from : a); g += `<rect x="${p}" y="${top}" width="${Math.max(2, Math.min(X(b), W - R) - p)}" height="${H - top - bottom}" fill="${WASH[c]}"/>`; } });
  ticks.forEach(v => { g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${GRID}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${label(v)}</text>`; });
  const years = (x1 - x0) / 31557600000, step = W < 560 ? (years > 9 ? 4 : years > 4 ? 2 : 1) : years > 12 ? 2 : 1;
  for (let y = new Date(x0).getUTCFullYear() + 1; y <= new Date(x1).getUTCFullYear(); y++) {
    const p = X(y + '-01-01');
    if (y % step === 0 && p < W - R - 12) g += `<text x="${p}" y="${H - 6}" text-anchor="middle">${y}</text><line x1="${p}" x2="${p}" y1="${H - bottom}" y2="${H - bottom + 4}" stroke="${COLOR.gray}"/>`;
  }
  (o.marks || []).forEach(d => { if (T(d) > x0 && T(d) < x1) g += `<line x1="${X(d)}" x2="${X(d)}" y1="${top}" y2="${H - bottom}" stroke="${COLOR.gray}"/>`; });
  if (o.line != null) g += `<line x1="${L}" x2="${W - R}" y1="${Y(o.line)}" y2="${Y(o.line)}" stroke="${MUTE}" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  for (let i = series.length; i > 0; i--) {                                          // the price goes on top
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
    tip.innerHTML = `<b>${date(r[0])}</b>` + series.map((s, i) => r[i + 1] == null ? '' : `${esc(s[0])}: ${pts ? num(r[i + 1], 1) : usd(r[i + 1])}`).filter(Boolean).join('<br>');
    tip.style.display = 'block';
    const w = tip.offsetWidth; tip.style.left = Math.max(0, Math.min(p + 12 + w > W ? p - w - 12 : p + 12, W - w)) + 'px';
  };
  el.onpointermove = el.onpointerdown = move;
  el.onpointerleave = () => { tip.style.display = 'none'; cross.setAttribute('visibility', 'hidden'); };
}
/* ---------- heat rows: one row per story, darker = more attention than that story usually gets ---------- */
function heat(el, o) {
  const W = el.clientWidth, L = W < 440 ? 112 : 132, R = 10, top = 16, rh = W < 440 ? 17 : 19, n = o.months.length, H = top + rh * o.rows.length + 24;
  const t0 = T(o.months[0] + '-01'), t1 = T(o.months[n - 1] + '-28'), X = d => L + (T(d) - t0) / (t1 - t0) * (W - L - R), cw = (W - L - R) / n;
  const shade = v => v == null ? '#eceff2' : `rgba(23,33,43,${Math.max(0, Math.min(1, (v - 1) / 2)).toFixed(2)})`;       // usual or less: white, three times usual: full
  let g = '';
  o.windows.forEach(([a, b, k]) => { const x = Math.max(L, X(a)), z = Math.min(W - R, X(b)); if (z > x) g += `<rect x="${x}" y="2" width="${z - x}" height="8" rx="2" fill="${WASH[k]}"/>`; });
  o.rows.forEach(([name, lift], r) => {
    const y = top + r * rh;
    g += `<text x="${L - 8}" y="${y + rh / 2 + 4}" text-anchor="end">${esc(name)}</text>`;
    lift.forEach((v, i) => { if (v == null || v > 1) g += `<rect x="${(L + i * cw).toFixed(1)}" y="${y + 1}" width="${(cw + .4).toFixed(1)}" height="${rh - 2}" fill="${shade(v)}"/>`; });
    g += `<line x1="${L}" x2="${W - R}" y1="${y + rh}" y2="${y + rh}" stroke="${GRID}"/>`;
  });
  o.turns.forEach(([d, k]) => { g += `<line x1="${X(d)}" x2="${X(d)}" y1="2" y2="${H - 24}" stroke="${COLOR[k]}" stroke-width="1.5"/>`; });
  const years = (t1 - t0) / 31557600000, step = W < 560 ? (years > 9 ? 4 : 2) : years > 12 ? 2 : 1;
  for (let y = +o.months[0].slice(0, 4) + 1; y <= +o.months[n - 1].slice(0, 4); y++) if (y % step === 0) g += `<text x="${X(y + '-01-01')}" y="${H - 6}" text-anchor="middle">${y}</text>`;
  el.innerHTML = `<svg height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Attention for ten stories about Bitcoin by month">${g}<rect class="pick" fill="none" stroke="${COLOR.ink}" stroke-width="1.5" visibility="hidden"/></svg><div class="tip"></div>`;
  const tip = $('.tip', el), pick = $('.pick', el);
  const move = e => {
    const b = el.getBoundingClientRect(), i = Math.floor((e.clientX - b.left - L) / cw), r = Math.floor((e.clientY - b.top - top) / rh);
    if (i < 0 || i >= n || r < 0 || r >= o.rows.length) { tip.style.display = 'none'; pick.setAttribute('visibility', 'hidden'); return; }
    const [name, lift, share] = o.rows[r], m = o.months[i];
    pick.setAttribute('x', L + i * cw); pick.setAttribute('y', top + r * rh + 1); pick.setAttribute('width', Math.max(cw, 3)); pick.setAttribute('height', rh - 2); pick.setAttribute('visibility', 'visible');
    tip.innerHTML = `<b>${month(m + '-01')}</b>${esc(name)}<br>` + (lift[i] == null ? 'too little data' : `${num(lift[i], 1)} times its usual share<br>${num(share[i] * 100, 1)}% of the attention`);
    tip.style.display = 'block'; tip.style.top = Math.max(0, top + r * rh - 64) + 'px';
    const w = tip.offsetWidth, p = L + i * cw; tip.style.left = Math.max(0, Math.min(p + 14 + w > W ? p - w - 10 : p + 14, W - w)) + 'px';
  };
  el.onpointermove = el.onpointerdown = move;
  el.onpointerleave = () => { tip.style.display = 'none'; pick.setAttribute('visibility', 'hidden'); };
}
/* ---------- alive or dead: the price on top, below one line between "all alive" and "all dead" ---------- */
function split(el, o) {
  const W = el.clientWidth, L = 68, R = 10, top = 10, ph = W < 440 ? 120 : 150, gap = 18, mh = W < 440 ? 130 : 150, y2 = top + ph + gap, H = y2 + mh + 26;
  const x0 = T(o.price[0][0]), x1 = T(o.price[o.price.length - 1][0]), X = d => L + (T(d) - x0) / (x1 - x0) * (W - L - R);
  const vals = o.price.map(p => p[1]), lo = Math.log10(Math.min(...vals) * .9), hi = Math.log10(Math.max(...vals) * 1.1);
  const Y = v => top + (1 - (Math.log10(v) - lo) / (hi - lo)) * ph, S = v => y2 + (1 - v) * mh;
  let g = '';
  [20000, 50000, 80000, 120000, 200000].filter(v => Math.log10(v) > lo && Math.log10(v) < hi).forEach(v => { g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${GRID}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">$${num(v)}</text>`; });
  g += `<path d="${o.price.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('')}" fill="none" stroke="${COLOR.ink}" stroke-width="2" stroke-linejoin="round"/>`;
  const pts = o.rows.filter(r => r[3] != null).map(r => [X(r[0]), S(r[3])]);                      // months without a share are bridged
  const area = `M${pts[0][0].toFixed(1)} ${S(.5)}` + pts.map(p => 'L' + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('') + `L${pts[pts.length - 1][0].toFixed(1)} ${S(.5)}Z`, id = 'c' + Math.round(W);
  g += `<clipPath id="${id}u"><rect x="${L}" y="${y2}" width="${W - L - R}" height="${S(.5) - y2}"/></clipPath><clipPath id="${id}d"><rect x="${L}" y="${S(.5)}" width="${W - L - R}" height="${y2 + mh - S(.5)}"/></clipPath>`;
  g += `<path d="${area}" fill="${WASH.low}" clip-path="url(#${id}u)"/><path d="${area}" fill="${WASH.high}" clip-path="url(#${id}d)"/>`;
  [[1, 'All alive'], [.5, 'Split'], [0, 'All dead']].forEach(([v, n]) => { g += `<line x1="${L}" x2="${W - R}" y1="${S(v)}" y2="${S(v)}" stroke="${v === .5 ? MUTE : GRID}"/><text x="${L - 8}" y="${S(v) + 4}" text-anchor="end">${n}</text>`; });
  if (o.top && T(o.top) > x0) g += `<line x1="${X(o.top)}" x2="${X(o.top)}" y1="${top}" y2="${y2 + mh}" stroke="${COLOR.gray}"/>`;
  g += `<path d="${pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('')}" fill="none" stroke="${COLOR.ink}" stroke-width="2.25" stroke-linejoin="round" stroke-linecap="round"/>`;
  g += `<circle cx="${pts[pts.length - 1][0]}" cy="${pts[pts.length - 1][1]}" r="5" fill="${COLOR.ink}" stroke="#fff" stroke-width="2"/>`;
  for (let y = new Date(x0).getUTCFullYear(); y <= new Date(x1).getUTCFullYear(); y++) { const p = X(y + '-07-01'); if (p > L + 14 && p < W - R - 14) g += `<text x="${p}" y="${H - 6}" text-anchor="middle">${y}</text>`; }
  el.innerHTML = `<svg height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="BTC price above; below, whether well-known people say the four-year cycle is alive or dead">${g}<line class="cross" y1="${top}" y2="${y2 + mh}" stroke="${COLOR.gray}" visibility="hidden"/></svg><div class="tip"></div>`;
  const tip = $('.tip', el), cross = $('.cross', el);
  const move = e => {
    const t = x0 + (e.clientX - el.getBoundingClientRect().left - L) / (W - L - R) * (x1 - x0);
    if (t < x0 || t > x1) return;
    const near = (list, at) => list.reduce((b, r) => Math.abs(T(r[0]) - at) < Math.abs(T(b[0]) - at) ? r : b), r = near(o.rows, t), p = X(r[0]);
    cross.setAttribute('x1', p); cross.setAttribute('x2', p); cross.setAttribute('visibility', 'visible');
    tip.innerHTML = `<b>Three months to ${month(r[0])}</b>BTC: ${usd(near(o.price, T(r[0]))[1])}<br>Alive: ${r[1]} people<br>Dead: ${r[2]} people` + (r[3] == null ? '<br>Too few for a verdict' : '');
    tip.style.display = 'block';
    const w = tip.offsetWidth; tip.style.left = Math.max(0, Math.min(p + 12 + w > W ? p - w - 12 : p + 12, W - w)) + 'px';
  };
  el.onpointermove = el.onpointerdown = move;
  el.onpointerleave = () => { tip.style.display = 'none'; cross.setAttribute('visibility', 'hidden'); };
}
/* ---------- cycles laid over each other from their tops: the running one in ink, the earlier ones grey ---------- */
function overlay(el, o) {
  const W = el.clientWidth, H = W < 440 ? 260 : 300, L = 52, R = W < 440 ? 34 : 44, top = 10, bottom = 26, cur = o.paths[o.paths.length - 1];
  const lo = Math.log10(Math.min(...o.paths.flatMap(p => p[1])) * .92), hi = Math.log10(1.06);
  const X = d => L + d / o.span * (W - L - R), Y = v => top + (1 - (Math.log10(v) - lo) / (hi - lo)) * (H - top - bottom);
  let g = '';
  [[1, 'Top'], [.5, '\u221250%'], [.25, '\u221275%'], [.15, '\u221285%']].filter(t => Math.log10(t[0]) > lo).forEach(([v, n]) => { g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${GRID}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${n}</text>`; });
  [[0, 'Day of the top'], [365, '1 year'], [730, '2 years']].forEach(([d, n]) => { g += `<text x="${X(d)}" y="${H - 6}" text-anchor="${d ? 'middle' : 'start'}">${n}</text>`; });
  const line = p => p[1].map((v, i) => (i ? 'L' : 'M') + X(i * o.step).toFixed(1) + ' ' + Y(v).toFixed(1)).join('');
  o.paths.slice(0, -1).forEach(p => { const n = p[1].length - 1; g += `<path d="${line(p)}" fill="none" stroke="${COLOR.gray}" stroke-width="1.75" stroke-linejoin="round"/><text x="${X(n * o.step) + 5}" y="${Y(p[1][n]) + 4}">${p[0]}</text>`; });
  o.lows.slice(0, -1).forEach(([, d, v]) => { g += `<circle cx="${X(d)}" cy="${Y(v)}" r="4" fill="${COLOR.gray}" stroke="#fff" stroke-width="2"/>`; });
  const n = cur[1].length - 1, low = o.lows[o.lows.length - 1];
  g += `<path d="${line(cur)}" fill="none" stroke="${COLOR.ink}" stroke-width="2.25" stroke-linejoin="round"/><circle cx="${X(low[1])}" cy="${Y(low[2])}" r="4.5" fill="${COLOR.low}" stroke="#fff" stroke-width="2"/>`;
  g += `<circle cx="${X(n * o.step)}" cy="${Y(cur[1][n])}" r="5.5" fill="${COLOR.ink}" stroke="#fff" stroke-width="2"/><text class="now" x="${X(n * o.step) + 9}" y="${Y(cur[1][n]) - 8}">${cur[0]}</text>`;
  el.innerHTML = `<svg height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="BTC after each cycle top, as a share of the top, by days since the top">${g}<line class="cross" y1="${top}" y2="${H - bottom}" stroke="${COLOR.gray}" visibility="hidden"/></svg><div class="tip"></div>`;
  const tip = $('.tip', el), cross = $('.cross', el);
  const move = e => {
    const d = Math.round((e.clientX - el.getBoundingClientRect().left - L) / (W - L - R) * o.span / o.step);
    if (d < 0 || d * o.step > o.span) return;
    const p = X(d * o.step);
    cross.setAttribute('x1', p); cross.setAttribute('x2', p); cross.setAttribute('visibility', 'visible');
    tip.innerHTML = `<b>Day ${d * o.step} after the top</b>` + [...o.paths].reverse().filter(q => q[1][d] != null).map(q => `${q[0]}: ${pct(q[1][d] - 1)}`).join('<br>');
    tip.style.display = 'block';
    const w = tip.offsetWidth; tip.style.left = Math.max(0, Math.min(p + 12 + w > W ? p - w - 12 : p + 12, W - w)) + 'px';
  };
  el.onpointermove = el.onpointerdown = move;
  el.onpointerleave = () => { tip.style.display = 'none'; cross.setAttribute('visibility', 'hidden'); };
}
const overlayLegend = o => `<div class="legend"><span><i style="background:${COLOR.ink}"></i>This cycle, top ${o.paths[o.paths.length - 1][0]}</span><span><i style="background:${COLOR.gray}"></i>Earlier cycles, by year of the top</span><span><i class="dot" style="background:${COLOR.low}"></i>Low so far</span><span><i class="dot" style="background:${COLOR.gray}"></i>Earlier lows</span></div>`;
const splitLegend = () => `<div class="legend"><span><i style="background:${COLOR.ink}"></i>BTC</span><span><i class="band" style="background:${WASH.low}"></i>Majority says alive</span><span><i class="band" style="background:${WASH.high}"></i>Majority says dead</span><span><i class="mark" style="background:${COLOR.gray}"></i>Cycle top</span></div>`;
const heatLegend = () => `<div class="legend"><span><i class="band" style="background:#fff;border:1px solid ${GRID}"></i>Usual or less</span><span><i class="band" style="background:#eceff2"></i>Too little data</span><span><i class="band" style="background:rgba(23,33,43,.5)"></i>Twice</span><span><i class="band" style="background:${COLOR.ink}"></i>Three times or more</span><span><i class="mark" style="background:${COLOR.low}"></i>Low</span><span><i class="mark" style="background:${COLOR.high}"></i>Top</span></div>`;
const legend = o => '<div class="legend">' + [...o.series.map(s => ['', COLOR[s[1]], s[0]]), ...(o.mark_name ? [['mark', COLOR.gray, o.mark_name]] : []), ...(o.band_names || []).map(b => ['band', WASH[b[1]], b[0]]), ...(o.dot_names || []).map(b => ['dot', COLOR[b[1]], b[0]])]
  .map(([k, c, n]) => `<span><i class="${k}" style="background:${c}"></i>${esc(n)}</span>`).join('') + '</div>';
function table(t) {
  if (!t.grid) return `<div class="log"><table><tr>${t.head.map(h => `<th>${h}</th>`).join('')}</tr>${t.rows.map(r => `<tr>${r.map((c, i) => `<td${i ? ` data-l="${t.head[i]}"` : ''}>${esc(c)}</td>`).join('')}</tr>`).join('')}</table></div>`;
  return `<div class="scroll"><table class="num"><tr>${t.head.map(h => `<th>${h}</th>`).join('')}</tr>${t.grid.map(r => `<tr><td>${r[0][0]}</td>${r.map(([y, v, done]) => v == null ? `<td style="color:${MUTE}">${y}</td>` : `<td style="background:var(--${v < 0 ? 'highwash' : 'lowwash'})">${pct(v)}${done ? '' : ' so far'}</td>`).join('')}</tr>`).join('')}</table></div>`;
}

/* ---------- cards: title, one status, chart; everything else behind the i ---------- */
let draws = [];                                                                         // redraw on resize
function draw(plot, o, range, small) {
  const fn = r => { if (r !== undefined) range = r; if (plot.isConnected && plot.clientWidth) chart(plot, o, range, small); };
  draws = draws.filter(d => d.plot.isConnected && d.plot !== plot).concat({ plot, fn }); fn(); return fn;
}
let n = 0;
async function fill(el, path, id) {
  let m;
  try { m = await load(path); } catch (e) { $('.body', el).innerHTML = '<p class="status">The chart did not load. Please reload the page.</p>'; return; }
  const c = m.chart, late = SUMMARY.late[id], b = $('.body', el), info = $('.info', el);
  b.innerHTML = (c && c.ranges ? `<div class="mini">${[['2 years', 2], ['5 years', 5], ['All', 0]].map(([t, v]) => `<button data-r="${v}" aria-pressed="${!v}">${t}</button>`).join('')}</div>` : '') + (c ? '<div class="plot"></div>' + legend(c) : m.heat ? '<div class="plot"></div>' + heatLegend() : m.split ? '<div class="plot"></div>' + splitLegend() : m.overlay ? '<div class="plot"></div>' + overlayLegend(m.overlay) : table(m.table));
  info.innerHTML = `<p>${esc(m.question)}</p><dl>${m.facts.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl><p class="asof">Data to ${date(m.asof)}${late ? '. A source did not answer, this is the last good version' : ''}.</p>`;
  if (m.heat || m.split || m.overlay) { const plot = $('.plot', b), fn = () => { if (plot.isConnected && plot.clientWidth) (m.heat ? heat(plot, m.heat) : m.split ? split(plot, m.split) : overlay(plot, m.overlay)); }; draws = draws.filter(d => d.plot.isConnected && d.plot !== plot).concat({ plot, fn }); fn(); return; }
  if (!c) return;
  const redraw = draw($('.plot', b), c, 0);
  b.querySelectorAll('.mini button').forEach(q => q.onclick = () => { b.querySelectorAll('.mini button').forEach(x => x.setAttribute('aria-pressed', x === q)); redraw(+q.dataset.r); });
}
function card(parent, title, status, path, id, wait) {
  const el = document.createElement('section'), k = 'i' + (++n); el.className = 'card'; el.id = id || '';
  el.innerHTML = `<header><h2>${esc(title)}</h2><button class="i" aria-expanded="false" aria-controls="${k}" aria-label="About ${esc(title)}"><span>i</span></button></header>${status ? `<p class="status">${esc(status)}</p>` : ''}<div class="info" id="${k}" hidden></div><div class="body"></div>`;
  const q = $('.i', el), info = $('.info', el);
  q.onclick = () => { info.hidden = !info.hidden; q.setAttribute('aria-expanded', !info.hidden); };
  parent.appendChild(el);
  const go = () => fill(el, path, id);
  if (wait) whenSeen(el, go); else go();
  return el;
}
/* load a chart shortly before it scrolls into view */
const seen = 'IntersectionObserver' in window ? new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { seen.unobserve(e.target); e.target.go(); } }), { rootMargin: '250px' }) : null;
const whenSeen = (el, go) => { if (seen) { el.go = go; seen.observe(el); } else go(); };

SUMMARY.cards.forEach(([id, title, status]) => card($('#cards'), title, status, `data/${id}.json`, id, true));
/* the small curves: price only, linear from zero so that a fall looks as deep as it is, the high marked */
function small(o, top) {
  const rows = o.rows.slice(o.rows.findIndex(r => r.slice(1).every(v => v != null))).map(r => [r[0], r[1]]), high = Math.max(...rows.map(r => r[1]));
  const step = [1, 2, 5].flatMap(m => [.1, 1, 10, 100, 1000].map(e => m * e)).sort((a, b) => a - b).find(s => high / s <= 3.5);
  const ticks = []; for (let v = 0; v <= high; v += step) ticks.push(v);
  return { unit: 'usd', min: 0, max: high * 1.06, ticks, series: [o.series[0]], rows, dots: rows.filter(r => r[0] === top).map(r => [r[0], r[1], 'high']) };
}
SUMMARY.coins.forEach(c => {
  const el = document.createElement('section'); el.className = 'coin';
  el.innerHTML = `<h2>${c.name} <span>${usd(c.price)}</span></h2><p class="status"><span>${pct(c.from_high)} from high</span>${c.calibrated ? ` <span>EQM ${num(c.risk, 1)}</span>` : ''}</p><div class="plot"></div>`;
  $('#coins').appendChild(el);
  whenSeen(el, () => load(`data/${c.model}.json`).then(m => draw($('.plot', el), small(m.chart, c.high_date), 0, true)).catch(() => {}));
});

/* ---------- second row: smaller views and the archive ---------- */
async function archive(el) {
  el.innerHTML = '<section class="card old"><header><h2>Archive</h2></header><div class="list"></div><div class="one"></div></section>';
  const a = await load('archive/index.json'), one = $('.one', el);
  $('.list', el).innerHTML = `<p class="asof">No longer updated, as of ${date(a.asof)}.</p><div class="pills">${a.ideas.map((i, k) => `<button data-i="${k}">${esc(i.title)}</button>`).join('')}</div><div class="pills">${a.assets.map(([k, name, , r]) => `<button data-a="${k.toLowerCase()}">${esc(name)}</button>`).join('')}</div>`;
  el.querySelectorAll('.list button').forEach(b => b.onclick = () => {
    el.querySelectorAll('.list button').forEach(x => x.setAttribute('aria-pressed', x === b)); one.innerHTML = '';
    if (b.dataset.a) { const x = a.assets.find(q => q[0].toLowerCase() === b.dataset.a); card(one, x[1], `${usd(x[2])}, EQM risk ${num(x[3], 1)}, ${x[4]}, ${date(x[5])}`, `archive/${b.dataset.a}.json`); return; }
    const i = a.ideas[+b.dataset.i];
    one.innerHTML = `<h2>${esc(i.title)}</h2><p class="status">${esc(i.text)}</p>${i.image ? `<img alt="How ${esc(i.title)} looked" src="${i.image.startsWith('data:') ? i.image : 'archive/' + i.image}">` : ''}`;
  });
}
const more = $('#more'), extra = $('#extra');
more.innerHTML = [...SUMMARY.more, ['archive', 'Archive']].map(([id, t]) => `<button data-m="${id}" aria-pressed="false">${t}</button>`).join('');
function show(id, jump) {
  const b = $(`[data-m="${id}"]`, more); if (!b) return;
  const on = b.getAttribute('aria-pressed') === 'true';
  more.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b && !on)); extra.innerHTML = '';
  if (on) return;
  if (id === 'archive') archive(extra);
  else if (id === 'eqm') {
    const coins = ['BTC', ...SUMMARY.coins.map(c => c.name)];
    extra.innerHTML = `<div class="mini coinpick">${coins.map(c => `<button data-c="${c}">${c}</button>`).join('')}</div><div class="slot"></div>`;
    const pick = c => { extra.querySelectorAll('.coinpick button').forEach(x => x.setAttribute('aria-pressed', x.dataset.c === c)); $('.slot', extra).innerHTML = ''; card($('.slot', extra), `EQM risk ${c}`, '', `data/eqm-${c.toLowerCase()}.json`, `eqm-${c.toLowerCase()}`); };
    extra.querySelectorAll('.coinpick button').forEach(b => b.onclick = () => pick(b.dataset.c)); pick('BTC');
  } else card(extra, b.textContent, (SUMMARY.more.find(x => x[0] === id) || [])[2] || '', `data/${id}.json`, id);
  if (jump) more.scrollIntoView();
}
more.querySelectorAll('button').forEach(b => b.onclick = () => show(b.dataset.m));

const names = Object.fromEntries([...SUMMARY.cards, ...SUMMARY.more]);
const late = Object.entries(SUMMARY.late).map(([k, d]) => `${names[k] || k.replace('eqm-', '').toUpperCase()} (${date(d)})`);
if (late.length) $('#late').textContent = `Not refreshed today: ${late.join(', ')}. `;
strip();
let width = innerWidth;
addEventListener('resize', () => { if (innerWidth === width) return; width = innerWidth; strip(); draws.forEach(d => d.fn()); });
const hash = () => { const id = location.hash.slice(1); if (id && !document.getElementById(id)) show(id, true); };
hash(); addEventListener('hashchange', hash);
