'use strict';
/* One page, one chart component. Every model arrives as a small JSON file when its chart scrolls into view:
   {title, asof, question, facts: [[label, text]], chart | table}. A new model needs no code here. */
const $ = (q, el = document) => el.querySelector(q), T = s => Date.parse(s + 'T00:00:00Z');
const COLOR = { ink: '#17212b', low: '#257de0', high: '#f47230', gray: '#98a4af', gray2: '#aab4be', gray3: '#bcc5cd', gray4: '#cbd2d9', wave: '#b5820a' };
const WASH = { low: '#cfe3fa', high: '#fbd9c5', gray: '#f1f3f5' }, GRID = '#e4e8ec', MUTE = '#5d6b78';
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
  const label = v => pts ? num(v) : v === 0 ? '$0' : v >= 1e6 ? '$' + num(v / 1e6, v % 1e6 ? 1 : 0) + 'M' : '$' + num(v, v < 1 ? (v < .1 ? 2 : 1) : v < 10 && v % 1 ? 1 : 0);
  let g = '';
  (o.bands || []).forEach(([a, b, c]) => { if (T(b) > x0 && T(a) < x1) { const p = X(T(a) < x0 ? from : a); g += `<rect x="${p}" y="${top}" width="${Math.max(2, Math.min(X(b), W - R) - p)}" height="${H - top - bottom}" fill="${WASH[c]}"/>`; } });
  if (o.span) g += `<path d="${o.span.map((r, i) => (i ? 'L' : 'M') + X(r[0]).toFixed(1) + ' ' + Y(r[2]).toFixed(1)).join('')}${[...o.span].reverse().map(r => 'L' + X(r[0]).toFixed(1) + ' ' + Y(r[1]).toFixed(1)).join('')}Z" fill="${WASH.gray}"/>`;   // the range between a lowest and a highest path
  ticks.forEach(v => { g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${GRID}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${label(v)}</text>`; });
  const years = (x1 - x0) / 31557600000, step = W < 560 ? (years > 9 ? 4 : years > 5 ? 2 : 1) : years > 12 ? 2 : 1;
  if (years < 1.6) {                                                                 // a short window gets a mark every quarter
    for (let d = new Date(Date.UTC(new Date(x0).getUTCFullYear(), new Date(x0).getUTCMonth() + 1, 1)); d <= x1; d.setUTCMonth(d.getUTCMonth() + 1)) {
      const m = d.getUTCMonth(), p = X(d.toISOString().slice(0, 10));
      if (m % 3 === 0 && p > L + 16 && p < W - R - 16) g += `<text x="${p}" y="${H - 6}" text-anchor="middle">${MON[m]}${m ? '' : ' ' + d.getUTCFullYear()}</text><line x1="${p}" x2="${p}" y1="${H - bottom}" y2="${H - bottom + 4}" stroke="${COLOR.gray}"/>`;
    }
  } else for (let y = new Date(x0).getUTCFullYear() + 1; y <= new Date(x1).getUTCFullYear(); y++) {
    const p = X(y + '-01-01');
    if (y % step === 0 && p < W - R - 12) g += `<text x="${p}" y="${H - 6}" text-anchor="middle">${y}</text><line x1="${p}" x2="${p}" y1="${H - bottom}" y2="${H - bottom + 4}" stroke="${COLOR.gray}"/>`;
  }
  (o.marks || []).forEach(d => { if (T(d) > x0 && T(d) < x1) g += `<line x1="${X(d)}" x2="${X(d)}" y1="${top}" y2="${H - bottom}" stroke="${COLOR.gray}"/>`; });
  if (o.line != null) g += `<line x1="${L}" x2="${W - R}" y1="${Y(o.line)}" y2="${Y(o.line)}" stroke="${MUTE}" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  for (let i = series.length; i > 0; i--) {                                          // the price goes on top
    let d = '', pen = false;
    rows.forEach(r => { if (r[i] == null) return; d += (pen ? 'L' : 'M') + X(r[0]).toFixed(1) + ' ' + Y(r[i]).toFixed(1); pen = true; });
    g += `<path d="${d}" fill="none" stroke="${COLOR[o.series[i - 1][1]]}" stroke-width="${o.series[i - 1][2] || (i === 1 ? 2 : 1.75)}" stroke-linejoin="round"/>`;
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
/* ---------- this time is different: one dot per person, by what they say and why, period by period ---------- */
function theses(el, o) {
  const W = el.clientWidth, narrow = W < 470, L = narrow ? 0 : W < 700 ? 196 : 232, n = o.cols.length, cw = (W - L) / n, step = 13, per = Math.max(3, Math.floor((cw - 10) / step)), head = 30;
  const lines = k => Math.max(1, Math.ceil(k / per)), all = [['The cycle runs as before', o.same.map(s => [s, 0, 0, 0])]].concat(o.rows.map(([name, c]) => [name, c.map(v => [0, ...v])]));
  const fills = [COLOR.ink, COLOR.low, COLOR.gray, COLOR.high], cells = [];
  let y = head, g = '';
  (cw < 104 ? o.short : o.cols).forEach((c, i) => { g += `<text x="${L + i * cw + 4}" y="16" style="font-size:${cw < 104 ? 11.5 : 12}px;fill:${i === n - 1 ? COLOR.ink : MUTE};font-weight:${i === n - 1 ? 600 : 400}">${esc(c)}</text>`; });
  all.forEach(([name, cs], ri) => {
    const h = Math.max(...cs.map(c => lines(c.reduce((a, b) => a + b, 0)))) * step + (narrow ? 30 : 14);
    g += `<line x1="0" x2="${W}" y1="${y}" y2="${y}" stroke="${ri === 1 ? MUTE : GRID}"/><text x="0" y="${narrow ? y + 16 : y + h / 2 + 4}" style="font-size:12.5px;fill:${COLOR.ink};font-weight:${ri ? 400 : 600}">${esc(name)}</text>`;
    cs.forEach((c, i) => {
      const dots = c.flatMap((k, j) => Array(k).fill(fills[j])), x0 = L + i * cw + 9, y0 = y + (narrow ? 28 : h / 2 - (lines(dots.length) - 1) * step / 2);
      dots.forEach((f, d) => { g += `<circle cx="${x0 + (d % per) * step}" cy="${y0 + Math.floor(d / per) * step}" r="4.6" fill="${f}"/>`; });
      cells.push([L + i * cw, y, cw, h, name, o.cols[i], c]);
    });
    y += h;
  });
  g += `<line x1="0" x2="${W}" y1="${y}" y2="${y}" stroke="${GRID}"/>`;
  if (!narrow) for (let i = 1; i < n; i++) g += `<line x1="${L + i * cw}" x2="${L + i * cw}" y1="${head - 8}" y2="${y}" stroke="${GRID}"/>`;
  el.innerHTML = `<svg height="${y + 4}" viewBox="0 0 ${W} ${y + 4}" role="img" aria-label="People on X by what they say about this Bitcoin cycle, by reason and period; each dot is one person">${g}</svg><div class="tip"></div>`;
  const tip = $('.tip', el);
  el.onpointermove = el.onpointerdown = e => {
    const b = el.getBoundingClientRect(), x = e.clientX - b.left, yy = e.clientY - b.top, c = cells.find(c => x >= c[0] && x < c[0] + c[2] && yy >= c[1] && yy < c[1] + c[3]);
    if (!c) { tip.style.display = 'none'; return; }
    const v = c[6];
    tip.innerHTML = `<b>${esc(c[4])}</b>${esc(c[5])}<br>` + (c[4] === all[0][0] ? `${v[0]} people` : `Better: ${v[1]}<br>No direction: ${v[2]}<br>Worse: ${v[3]}`);
    tip.style.display = 'block'; tip.style.left = Math.max(0, Math.min(x + 12, W - tip.offsetWidth)) + 'px'; tip.style.top = Math.max(0, yy - 70) + 'px';
  };
  el.onpointerleave = () => { tip.style.display = 'none'; };
}
/* ---------- the halving clock as a dial: one turn per cycle, the price winding outward ---------- */
function dial(el, o) {
  const W = Math.min(el.clientWidth, 480), Rm = W / 2 - 46, H = 2 * Rm + 48, cx = W / 2, cy = Rm + 24, r0 = Rm * .1;   // the labels need more room at the sides than above and below
  const lo = Math.log10(8), hi = Math.log10(Math.max(...o.path.map(p => p[2])) * 1.25), cur = Math.floor(o.path[o.path.length - 1][1]);
  const rad = v => r0 + (Math.log10(v) - lo) / (hi - lo) * (Rm - r0), P = (f, r) => [cx + r * Math.sin(2 * Math.PI * f), cy - r * Math.cos(2 * Math.PI * f)];
  const wedge = (a, b) => { const [x0, y0] = P(a, Rm), [x1, y1] = P(b, Rm), [x2, y2] = P(b, r0), [x3, y3] = P(a, r0); return `M${x0} ${y0}A${Rm} ${Rm} 0 0 1 ${x1} ${y1}L${x2} ${y2}A${r0} ${r0} 0 0 0 ${x3} ${y3}Z`; };
  const side = { top: 'high', low: 'low' };
  let g = '';
  o.windows.forEach(([k, a, b]) => { g += `<path d="${wedge(a, b)}" fill="${WASH[side[k]]}"/>`; });
  [100, 1000, 10000, 100000].forEach(v => { g += `<circle cx="${cx}" cy="${cy}" r="${rad(v)}" fill="none" stroke="${GRID}"/><text x="${cx + 4}" y="${cy - rad(v) - 3}" style="font-size:11px">$${v >= 1000 ? v / 1000 + 'K' : v}</text>`; });
  g += `<circle cx="${cx}" cy="${cy}" r="${Rm}" fill="none" stroke="${COLOR.gray}"/><line x1="${cx}" y1="${cy - r0}" x2="${cx}" y2="${cy - Rm - 6}" stroke="${COLOR.gray}"/>`;
  [[0, 'Halving'], [.25, '+1 year'], [.5, 'Mid-cycle'], [.75, '\u22121 year']].forEach(([f, t]) => {
    const [x0, y0] = P(f, Rm), [x1, y1] = P(f, Rm + 6), [tx, ty] = P(f, Rm + 18);
    g += `<line x1="${x0}" y1="${y0}" x2="${x1}" y2="${y1}" stroke="${COLOR.gray}"/><text x="${tx}" y="${ty + 4}" text-anchor="${f === .25 ? 'start' : f === .75 ? 'end' : 'middle'}" dx="${f === .25 ? -8 : f === .75 ? 8 : 0}">${t}</text>`;
  });
  o.windows.forEach(([k, a, b]) => [a, b].forEach(f => { const [x0, y0] = P(f, r0), [x1, y1] = P(f, Rm); g += `<line x1="${x0}" y1="${y0}" x2="${x1}" y2="${y1}" stroke="${COLOR[side[k]]}" stroke-opacity=".55"/>`; }));
  const pts = o.path.map(p => P(p[1], rad(p[2]))), seg = (a, b) => pts.slice(a, b).map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('');
  const k = o.path.findIndex(p => p[1] >= cur), n = pts.length - 1;
  o.path.filter((p, i) => i === 0 || Math.floor(p[1]) > Math.floor(o.path[i - 1][1])).forEach(p => { g += `<text x="${cx - 5}" y="${cy - rad(p[2]) + 4}" text-anchor="end" style="font-size:11px;fill:${COLOR.ink}">${p[0].slice(0, 4)}</text>`; });
  g += `<path d="${seg(0, k + 1)}" fill="none" stroke="${COLOR.gray}" stroke-width="1.5" stroke-linejoin="round"/><path d="${seg(k, pts.length)}" fill="none" stroke="${COLOR.ink}" stroke-width="2.25" stroke-linejoin="round"/>`;
  [[o.tops, 'high'], [o.lows, 'low']].forEach(([list, c]) => list.forEach(m => { const [x, y] = P(m.pos, rad(m.price)); g += `<circle cx="${x}" cy="${y}" r="5" fill="${COLOR[c]}" stroke="#fff" stroke-width="2"/>`; }));
  const [ex, ey] = P(o.path[n][1], Rm), [lx, ly] = P(o.path[n][1], Rm + 18);
  g += `<line x1="${pts[n][0]}" y1="${pts[n][1]}" x2="${ex}" y2="${ey}" stroke="${COLOR.ink}" stroke-dasharray="3 3"/><circle cx="${pts[n][0]}" cy="${pts[n][1]}" r="6" fill="${COLOR.ink}" stroke="#fff" stroke-width="2"/><text class="now" x="${lx}" y="${ly + 4}" text-anchor="${o.path[n][1] % 1 > .5 ? 'end' : 'start'}">Today</text>`;
  el.innerHTML = `<svg height="${H}" viewBox="0 0 ${W} ${H}" style="max-width:${W}px;margin:0 auto" role="img" aria-label="BTC price wound around the halving cycle: the angle is the day in the cycle, the distance from the centre the price">${g}<circle class="pick" r="5" fill="none" stroke="${COLOR.ink}" stroke-width="1.5" visibility="hidden"/></svg><div class="tip"></div>`;
  const tip = $('.tip', el), pick = $('.pick', el), svg = $('svg', el);
  const move = e => {
    const b = svg.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
    let j = 0, best = 1e9;
    pts.forEach((p, i) => { const d = (p[0] - x) ** 2 + (p[1] - y) ** 2; if (d < best) { best = d; j = i; } });
    if (best > 900) { tip.style.display = 'none'; pick.setAttribute('visibility', 'hidden'); return; }
    const p = o.path[j];
    pick.setAttribute('cx', pts[j][0]); pick.setAttribute('cy', pts[j][1]); pick.setAttribute('visibility', 'visible');
    tip.innerHTML = `<b>${date(p[0])}</b>BTC: ${usd(p[2])}<br>${p[3] <= p[4] ? `Day ${p[3]} after the halving` : `${p[4]} days before the next halving`}`;
    tip.style.display = 'block';
    const pb = el.getBoundingClientRect();
    tip.style.left = Math.max(0, Math.min(e.clientX - pb.left + 12, el.clientWidth - tip.offsetWidth)) + 'px'; tip.style.top = Math.max(0, e.clientY - pb.top - 58) + 'px';
  };
  el.onpointermove = el.onpointerdown = move;
  el.onpointerleave = () => { tip.style.display = 'none'; pick.setAttribute('visibility', 'hidden'); };
}
const dialLegend = () => `<div class="legend"><span><i style="background:${COLOR.ink}"></i>BTC, this cycle</span><span><i style="background:${COLOR.gray}"></i>Earlier cycles</span><span><i class="dot" style="background:${COLOR.high}"></i>Top</span><span><i class="dot" style="background:${COLOR.low}"></i>Low</span><span><i class="band" style="background:${WASH.high}"></i>Top window</span><span><i class="band" style="background:${WASH.low}"></i>Low window</span></div>`;
const thesesLegend = () => `<div class="legend"><span><i class="dot" style="background:${COLOR.ink}"></i>As before</span><span><i class="dot" style="background:${COLOR.low}"></i>Different: better</span><span><i class="dot" style="background:${COLOR.gray}"></i>Different: no direction</span><span><i class="dot" style="background:${COLOR.high}"></i>Different: worse</span></div>`;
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
  b.innerHTML = (c && c.ranges ? `<div class="mini">${[['2 years', 2], ['5 years', 5], ['All', 0]].map(([t, v]) => `<button data-r="${v}" aria-pressed="${!v}">${t}</button>`).join('')}</div>` : '') + (c ? '<div class="plot"></div>' + legend(c) : m.heat ? '<div class="plot"></div>' + heatLegend() : m.theses ? '<div class="plot"></div>' + thesesLegend() : table(m.table));
  info.innerHTML = `<p>${esc(m.question)}</p><dl>${m.facts.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl><p class="asof">Data to ${date(m.asof)}${late ? '. A source did not answer, this is the last good version' : ''}.</p>`;
  if (m.dial) {                                                           // two views of the same clock: the dial first, the time line behind a button
    const view = v => {                                                    // on a wide card the dial sits left, buttons and legend beside it; on a narrow one they stack
      b.innerHTML = `<div class="beside"><div class="mini">${[['Dial', 'dial'], ['Time line', 'line']].map(([t, k]) => `<button data-v="${k}" aria-pressed="${k === v}">${t}</button>`).join('')}</div><div class="plot"></div>${v === 'dial' ? dialLegend() : legend(c)}</div>`;
      const plot = $('.plot', b), row = $('.beside', b);
      if (v === 'dial') { const fn = () => { if (!plot.isConnected || !b.clientWidth) return; row.classList.toggle('wide', b.clientWidth >= 480); dial(plot, m.dial); }; draws = draws.filter(d => d.plot.isConnected && d.plot !== plot).concat({ plot, fn }); fn(); } else draw(plot, c, 0);
      b.querySelectorAll('.mini button').forEach(q => q.onclick = () => view(q.dataset.v));
    };
    view('dial'); return;
  }
  if (m.heat || m.theses) { const plot = $('.plot', b), fn = () => { if (plot.isConnected && plot.clientWidth) (m.heat ? heat(plot, m.heat) : theses(plot, m.theses)); }; draws = draws.filter(d => d.plot.isConnected && d.plot !== plot).concat({ plot, fn }); fn(); return; }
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
