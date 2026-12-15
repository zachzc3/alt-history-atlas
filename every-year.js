'use strict';
// The world's borders, year by year. Data: tools/build_every_year.py. All drawing is on one canvas.
const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

const FIRST = -3400, LAST = 2024, SEA = '#1d2b3c', LAND = '#37383e', TOP = 84, BOTTOM = -57;
const py = lat => { const p = lat * Math.PI / 180, q = p * p; return -(p * (1.0148 + q * q * (0.23185 + q * (-0.14499 + 0.02406 * q)))) * 180 / Math.PI; };
const Y0 = py(TOP), Y1 = py(BOTTOM);
const bc = y => y < 0 ? `${-y} BC` : y < 1000 ? `AD ${y}` : `${y}`;
const span = (a, b) => `${bc(a)} – ${b >= LAST ? 'today' : bc(b)}`;
const km = a => a >= 1e6 ? `${(a / 1e6).toFixed(a >= 1e7 ? 1 : 2)}M km²` : `${Math.round(a / 1e3).toLocaleString('en')}k km²`;
const sig = (v, n) => v ? +v.toPrecision(n) : 0;        // old figures are guesses: show fewer digits
const big = (v, y) => { const x = sig(v, y < 1800 ? 2 : 3); return x >= 1e12 ? `${sig(x / 1e12, 3)}T` : x >= 1e9 ? `${sig(x / 1e9, 3)}B` : x >= 1e6 ? `${sig(x / 1e6, 3)}M` : x >= 1e3 ? `${sig(x / 1e3, 3)}k` : `${Math.round(x)}`; };
const MEASURES = { area: ['Land', v => km(v)], pop: ['People', (v, y) => big(v, y)], gdp: ['GDP', (v, y) => `$${big(v, y)}`] };
const step = (y, d) => y + d === 0 ? d : y + d;          // there is no year 0

let D, states, rows, changes, landPath, lakePath, stateRows, heads;
let year = 1444, playing = false, speed = 3, clock = 0, picked = null, hover = null;
let measure = 'area', edits = [], shared = '', annexing = null;
let baseChanges, baseStates, baseEmpires;
let shown = null;                                        // the change year on screen
let view = { k: 3, x: 10, y: -20 };                      // pixels per degree, centre
const canvas = $('map'), ctx = canvas.getContext('2d');
const newCanvas = () => document.createElement('canvas');
let front = newCanvas(), back = newCanvas(), fade = 1, W = 0, H = 0, dpr = 1;

// ------------------------------------------------------------------ data
const ringPaths = new Map();
function ring(r) {
  let p = ringPaths.get(r);
  if (p) return p;
  p = { fill: new Path2D(), box: [1e9, 1e9, -1e9, -1e9] };
  let started = false;
  for (const s of D.rings[r]) {
    const a = D.arcs[s < 0 ? ~s : s], n = a.length;
    for (let i = 0; i < n; i += 2) {
      const j = s < 0 ? n - 2 - i : i, x = a[j], y = a[j + 1];
      started ? p.fill.lineTo(x, y) : p.fill.moveTo(x, y);
      started = true;
      if (x < p.box[0]) p.box[0] = x;
      if (y < p.box[1]) p.box[1] = y;
      if (x > p.box[2]) p.box[2] = x;
      if (y > p.box[3]) p.box[3] = y;
    }
  }
  p.fill.closePath();
  ringPaths.set(r, p);
  return p;
}
function build(row) {                                    // fill path, coast path and box of one row
  if (row.orig) { build(row.orig); return row; }          // annexed land: same shape, other owner
  if (row.path) return row;
  row.path = new Path2D(); row.coast = new Path2D(); row.box = [1e9, 1e9, -1e9, -1e9];
  for (const r of row.rings) {
    const p = ring(r);
    row.path.addPath(p.fill);
    for (const i of [0, 1]) { row.box[i] = Math.min(row.box[i], p.box[i]); row.box[i + 2] = Math.max(row.box[i + 2], p.box[i + 2]); }
    for (const s of D.rings[r]) { const a = s < 0 ? ~s : s; if (D.coast[a] === '1') line(row.coast, D.arcs[a]); }
  }
  return row;
}
function line(path, a) { path.moveTo(a[0], a[1]); for (let i = 2; i < a.length; i += 2) path.lineTo(a[i], a[i + 1]); }

function mix(hex, to, t) {
  const c = [1, 3, 5].map(i => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - t) + to * t));
  return `rgb(${c})`;
}
const colorOf = r => r.color || (r.color = r.over < 0 || r.state.own || r.state.color === D.empires[r.over][2] ? r.state.color
  : mix(D.empires[r.over][2], r.s % 2 ? 255 : 0, 0.06 + (r.s * 7 % 5) * 0.03));

const activeCache = new Map();
function changeAt(y) { let a = 0, b = changes.length - 1; while (a < b) { const m = (a + b + 1) >> 1; changes[m] <= y ? a = m : b = m - 1; } return a; }
function active(y) {                                     // rows on the map, largest first, with the user's changes applied
  const c = changes[changeAt(y)];
  if (!activeCache.has(c)) {
    const list = rows.filter(r => r.from <= c && c <= r.to), takes = edits.filter(e => e.by !== undefined && e.y0 <= c && c <= e.y1);
    activeCache.set(c, (takes.length ? annex(list, takes) : list).sort((a, b) => b.area - a.area));
  }
  return activeCache.get(c);
}
function heirs(i) {                                      // a state and those that followed it, in order
  const out = [];
  while (i >= 0 && !out.includes(i)) { out.push(i); i = states[i].heir; }
  return out;
}
function annex(list, takes) {                            // conquests pass to the conqueror's successor, and include the loser's
  const owner = new Map(list.map(r => [r, r.s])), by = new Map(), alive = new Set(list.map(r => r.s)), over = new Map();
  for (const t of takes) {
    const line = heirs(t.by), to = line.find(s => alive.has(s)), lost = heirs(t.from).filter(s => s === t.from || !line.includes(s));
    if (to === undefined) continue;                      // the conquerors are gone: history takes its course
    for (const r of list) if (lost.includes(owner.get(r))) { owner.set(r, to); by.set(r, t); }
  }
  for (const r of list) if (owner.get(r) === r.s && !over.has(r.s)) over.set(r.s, r.over);
  return list.map(r => {
    const s = owner.get(r);
    if (s === r.s) return r;
    const v = Object.create(r);                          // keeps shape, area and people of the original
    return Object.assign(v, { orig: r, edit: by.get(r), s, state: states[s], over: over.has(s) ? over.get(s) : -1, color: undefined });
  });
}

// ------------------------------------------------------------------ people and GDP
let worth = {};                                          // figures of every country in one year
function yearFigures(y) {
  if (worth.y === y) return worth;
  const P = D.people, t = P.years, n = t.length;
  let i = 0; while (i < n - 2 && t[i + 1] <= y) i++;
  const f = Math.max(0, Math.min(1, (y - t[i]) / (t[i + 1] - t[i])));
  const at = v => v[i] && v[i + 1] ? Math.exp(Math.log(v[i]) * (1 - f) + Math.log(v[i + 1]) * f) : f < 0.5 ? v[i] : v[i + 1];
  return worth = { y, pop: P.countries.map(c => at(c[1])), per: P.countries.map(c => at(c[2])), world: at(P.world[0]), worldPer: at(P.world[1]) };
}
function value(r, what, y) {
  if (what === 'area') return r.area;
  const w = yearFigures(y), a = r.people; let sum = 0;
  for (let i = 0; i < a.length; i += 2) { const n = w.pop[a[i]] * a[i + 1] / 1e4; sum += what === 'pop' ? n : n * w.per[a[i]]; }
  return sum;
}

async function load() {
  const get = u => fetch(u).then(r => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
  const [d, land, lakes] = await Promise.all(['data/every-year.json', 'data/land.json', 'data/lakes.geo.json'].map(get));
  D = d;
  D.arcs = D.arcs.map(a => { const o = new Float32Array(a.length); let x = 0, y = 0; for (let i = 0; i < a.length; i += 2) { x += a[i]; y += a[i + 1]; o[i] = x / D.q; o[i + 1] = py(y / D.q); } return o; });
  states = D.states.map(([name, short, color, wiki, parent, heir], id) => ({ id, name, short, color, wiki, parent, heir }));
  rows = D.rows.map(([s, from, to, over, area, label, rings, people]) => ({ s, state: states[s], from, to, over, area, label, rings, people }));
  baseStates = states.map(s => ({ name: s.name, short: s.short, color: s.color }));
  baseEmpires = D.empires.map(e => [...e]);
  stateRows = states.map(() => []);
  for (const r of rows) stateRows[r.s].push(r);
  for (const l of stateRows) l.sort((a, b) => a.from - b.from);
  changes = [...new Set(rows.flatMap(r => [r.from, r.to === -1 ? 1 : r.to + 1]))].filter(y => y <= LAST && y !== 0).sort((a, b) => a - b);
  baseChanges = changes;
  D.events.forEach(e => { if (e[0] === 0) e[0] = 1; });
  heads = new Map(D.headlines);
  const poly = (path, rs) => { for (const r of rs) { r.forEach(([x, y], i) => i ? path.lineTo(x, py(y)) : path.moveTo(x, py(y))); path.closePath(); } };
  landPath = new Path2D(); land.forEach(p => poly(landPath, p));
  lakePath = new Path2D();
  const geoms = lakes.features ? lakes.features.map(f => f.geometry) : lakes.geometries || [lakes.geometry || lakes];
  for (const g of geoms) (g.type === 'MultiPolygon' ? g.coordinates : [g.coordinates]).forEach(p => poly(lakePath, p));
}

// ------------------------------------------------------------------ drawing
function paint(target) {
  const c = target.getContext('2d'), { k, x, y } = view, s = k * dpr;
  target.width = W; target.height = H;                   // also clears
  const list = active(year).map(build);
  const left = x - W / s / 2, right = x + W / s / 2, top = y - H / s / 2, low = y + H / s / 2;
  const vis = list.filter(r => r.box[0] < right && r.box[2] > left && r.box[1] < low && r.box[3] > top);
  c.setTransform(s, 0, 0, s, W / 2 - x * s, H / 2 - y * s);
  c.lineJoin = 'round';
  c.fillStyle = LAND; c.fill(landPath, 'evenodd');
  c.lineWidth = 0.55;                                    // let colour reach the detailed coastline
  for (const r of vis) { c.strokeStyle = colorOf(r); c.stroke(r.coast); }
  for (const r of vis) { c.fillStyle = colorOf(r); c.fill(r.path); }
  // borders: strong between powers, faint inside one empire
  const unit = r => r.over < 0 ? r.s : -1 - r.over, seen = new Map(), strong = new Path2D(), faint = new Path2D();
  for (const r of vis) for (const n of r.rings) for (const q of D.rings[n]) {
    const a = q < 0 ? ~q : q;
    if (D.coast[a] === '1') continue;
    const u = unit(r), had = seen.get(a);
    seen.set(a, had === undefined ? u : had !== u ? 1e9 : u < 0 ? 2e9 : 3e9);
  }
  for (const [a, u] of seen) if (u !== 3e9) line(u === 2e9 ? faint : strong, D.arcs[a]);
  c.strokeStyle = '#0000002e'; c.lineWidth = 0.8 / k; c.stroke(faint);
  c.strokeStyle = '#14151cd0'; c.lineWidth = Math.min(1.7, 0.55 + k / 14) / k; c.stroke(strong);
  if (picked !== null) {
    c.strokeStyle = '#fff'; c.lineWidth = 2 / k;
    for (const r of vis) if (isPicked(r)) c.stroke(r.path);
  }
  c.globalCompositeOperation = 'destination-in';
  c.fillStyle = '#000'; c.fill(landPath, 'evenodd');
  c.globalCompositeOperation = 'destination-over';       // sea goes underneath
  c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = SEA; c.fillRect(0, 0, W, H);
  c.globalCompositeOperation = 'source-over';
  c.setTransform(s, 0, 0, s, W / 2 - x * s, H / 2 - y * s);
  c.fillStyle = SEA; c.fill(lakePath);
  c.strokeStyle = '#0c121bb0'; c.lineWidth = 0.6 / k; c.stroke(landPath);
  names(c, vis, s);
  return target;
}

function names(c, list, s) {                             // one stretched, tilted name per state, as on a strategy-game map
  const placed = [], named = new Set();
  c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
  for (const r of list) {
    const [lx, ly, deg, len, high] = r.label, text = r.state.short.toUpperCase();
    const X = W / 2 + (lx - view.x) * s, Y = H / 2 + (-ly - view.y) * s, L = len * s * 0.86, n = text.length;
    if (named.has(r.s) || !n) continue;
    if (X < -L || Y < -L || X > W + L || Y > H + L) continue;
    c.font = '600 100px Georgia, "Times New Roman", serif';
    const widths = [...text].map(ch => c.measureText(ch).width / 100), w = widths.reduce((a, b) => a + b, 0);
    const size = Math.min(high * s * 0.8, L / (w + 0.04 * n), 70 * dpr);
    if (size < 7.5 * dpr) continue;
    const gap = n > 1 ? Math.min((L - w * size) / (n - 1), size * 0.9) : 0, total = w * size + gap * (n - 1), a = -deg * Math.PI / 180;
    const dots = [];
    for (let i = 0; i <= 6; i++) { const t = (i / 6 - 0.5) * total; dots.push([X + Math.cos(a) * t, Y + Math.sin(a) * t, size * 0.6]); }
    if (placed.some(p => dots.some(q => Math.hypot(p[0] - q[0], p[1] - q[1]) < p[2] + q[2]))) continue;
    placed.push(...dots); named.add(r.s);
    c.setTransform(Math.cos(a), Math.sin(a), -Math.sin(a), Math.cos(a), X, Y);
    c.font = `600 ${size}px Georgia, "Times New Roman", serif`;
    c.strokeStyle = '#0d0e14a8'; c.lineWidth = Math.max(2 * dpr, size * 0.13); c.fillStyle = '#fbfaf5';
    let t = -total / 2;
    const at = widths.map(v => { const m = t + v * size / 2; t += v * size + gap; return m; });
    [...text].forEach((ch, i) => c.strokeText(ch, at[i], 0));
    [...text].forEach((ch, i) => c.fillText(ch, at[i], 0));
  }
  c.setTransform(1, 0, 0, 1, 0, 0);
}

let dirty = false, queued = false;
function redraw() { dirty = true; tick(); }
function tick() { if (!queued) { queued = true; requestAnimationFrame(frame); } }
let last = 0, fadeFrom = 0;
function frame(now) {
  queued = false;
  const dt = Math.min(now - last, 400); last = now;
  if (playing) advance(dt);
  const c = changes[changeAt(year)];
  if (c !== shown) {                                     // the map changed: fade from the old one
    [front, back] = [back, front];
    fade = shown === null || calm ? 1 : 0;
    shown = c; dirty = false;
    paint(front); panels();
    fadeFrom = performance.now();
  } else if (dirty) { dirty = false; fade = 1; paint(front); }
  if (fade < 1) { fade = Math.max(0, Math.min(1, (performance.now() - fadeFrom + 16) / (playing ? Math.min(260, 500 / speeds[speed]) : 260))); ctx.globalAlpha = 1; ctx.drawImage(back, 0, 0); }
  ctx.globalAlpha = fade; ctx.drawImage(front, 0, 0); ctx.globalAlpha = 1;
  if (playing || fade < 1 || dirty) tick();
}

// ------------------------------------------------------------------ time
const speeds = [0, 0.7, 1.6, 3.2, 6.5, 14];              // map changes a second
function advance(dt) {                                   // quiet centuries pass quickly, busy years slowly
  const i = changeAt(year), from = changes[i], to = changes[i + 1] ?? LAST + 1, gap = to - from;
  clock += dt * speeds[speed] / 1000 / Math.min(2, 0.75 + Math.sqrt(gap) / 12) * gap;
  const add = Math.floor(clock);
  if (!add) return;
  clock -= add;
  let y = Math.min(year < 0 && year + add >= 0 ? year + add + 1 : year + add, to);
  if (y === 0) y = 1;
  if (y >= LAST) { y = LAST; play(false); }
  setYear(y, true);
}
// the slider gives more room to busier times
const STOPS = [[0, FIRST], [0.07, -1000], [0.26, 1], [0.46, 1000], [0.62, 1500], [0.78, 1800], [1, LAST]];
const toPos = y => { const i = Math.max(1, STOPS.findIndex(s => s[1] >= y)), [a, b] = [STOPS[i - 1], STOPS[i]]; return a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); };
const toYear = p => { const i = Math.max(1, STOPS.findIndex(s => s[0] >= p)), [a, b] = [STOPS[i - 1], STOPS[i]]; return Math.round(a[1] + (b[1] - a[1]) * (p - a[0]) / (b[0] - a[0])) || 1; };

let headTimer = 0;
const setHash = () => history.replaceState(null, '', `#${year}${shared ? `&e=${shared}` : ''}`);
function setYear(y, running = false) {
  const was = year;
  year = Math.max(FIRST, Math.min(LAST, Math.round(y))) || 1;
  $('year').replaceChildren(...(year < 0 ? [`${-year} `, el('small', { textContent: 'BC' })] : year < 1000 ? [el('small', { textContent: 'AD' }), ` ${year}`] : [`${year}`]));
  $('slider').value = toPos(year) * 4000;
  $('slider').setAttribute('aria-valuetext', bc(year));
  let h = heads.get(year);
  if (running && !h) for (let q = step(was, 1); q < year; q = step(q, 1)) h = heads.get(q) ? `${bc(q)}: ${heads.get(q)}` : h;
  if (h || !running) {
    $('headline').textContent = h || '';
    clearTimeout(headTimer);
    if (running) headTimer = setTimeout(() => { $('headline').textContent = ''; }, 3200);
  }
  if (!running) { clock = 0; clearTimeout(saveTimer); saveTimer = setTimeout(() => setHash(), 250); }
  if (!running) { rank(); if (picked !== null) infoYear(); if (annexing !== null) annexBar(); }
  tick();
}
let saveTimer = 0;
function play(on) {
  if (on && year >= LAST) setYear(FIRST);
  playing = on;
  $('play').textContent = on ? '❚❚' : '▶';
  $('play').setAttribute('aria-label', on ? 'Pause' : 'Play');
  if (on) tip(null); else { setHash(); if (picked !== null) infoYear(); }
  last = performance.now();
  tick();
}
function setSpeed(n) { speed = n; [...$('speeds').children].forEach((b, i) => b.setAttribute('aria-pressed', i + 1 === n)); }
function hop(d) {                                        // to the next or previous change on the map
  play(false);
  const i = changeAt(year);
  setYear(d > 0 ? changes[Math.min(i + 1, changes.length - 1)] : changes[i] < year ? changes[i] : changes[Math.max(i - 1, 0)]);
}

// ------------------------------------------------------------------ panels
// a "power" is a state, or an empire together with its colonies
const powerOf = r => r.over < 0 ? r.s : `e${r.over}`;
const powerName = p => typeof p === 'string' ? D.empires[+p.slice(1)][0] : states[p].name;
const powerShort = p => typeof p === 'string' ? D.empires[+p.slice(1)][1] : states[p].short;
const isPicked = r => r.s === picked || powerOf(r) === picked;
const matches = (r, p) => r.s === p || powerOf(r) === p;
const rowsAt = (p, y) => active(y).filter(r => matches(r, p));
function lifeOf(p) {                                     // stretches of years p is on the map: [from, to, its rows]
  const out = [];
  changes.forEach((c, i) => { const l = rowsAt(p, c); if (l.length) out.push([c, i + 1 < changes.length ? step(changes[i + 1], -1) : LAST, l]); });
  return out;
}
const total = (l, y, what = measure) => l.reduce((n, r) => n + value(r, what, y), 0);
function powers(y, what = measure) {
  const m = new Map();
  for (const r of active(y)) { const p = powerOf(r), o = m.get(p) || { p, v: 0, color: typeof p === 'string' ? D.empires[r.over][2] : r.state.color }; o.v += value(r, what, y); m.set(p, o); }
  return [...m.values()].sort((a, b) => b.v - a.v);
}
function rank() {
  const top = powers(year).slice(0, 10), max = top.length && top[0].v || 1;
  $('rank').replaceChildren(...top.map(o => {
    const bar = el('i'); bar.style.cssText = `width:${Math.max(1, o.v / max * 100)}%;background:${o.color}`;
    const b = el('button', { title: powerName(o.p) }, el('span', { className: 'n', textContent: powerShort(o.p) }), el('span', { className: 'a', textContent: MEASURES[measure][1](o.v, year) }), bar);
    b.onclick = () => pick(o.p, true);
    return el('li', {}, b);
  }));
  const w = yearFigures(year);
  $('world').textContent = measure === 'area' ? '' : `World: about ${measure === 'pop' ? `${big(w.world, year)} people` : `$${big(w.world * w.worldPer, year)}, in 2011 dollars`}`;
}
function panels() {
  rank();
  log();
  if (picked !== null) infoYear();
}
function setMeasure(k) {
  measure = k;
  [...$('measures').children].forEach(b => b.setAttribute('aria-pressed', b.value === k));
  rank();
  if (picked !== null) info();
}
function log() {                                         // the latest changes, newest first
  const by = new Map();
  const own = edits.filter(e => e.by !== undefined).map(e => [e.y0, 'u', e.by, e.from, 1e12]);
  for (const e of [...D.events, ...own]) if (e[0] <= year) { if (!by.has(e[0])) by.set(e[0], []); by.get(e[0]).push(e); }
  const link = i => { const b = el('button', { textContent: states[i].name }); b.onclick = () => pick(i, true); return b; };
  const say = ([, kind, a, b, area]) => ({
    n: () => [link(a), ' appears'], s: () => [link(b), ' becomes ', link(a)], v: () => [link(a), ' disappears'],
    u: () => [link(a), ' annexes ', link(b), ' (your change)'],
    e: () => [link(a), ' falls to ', link(b)], g: () => [link(a), ' takes ', km(area), ' from ', link(b)],
  })[kind]();
  $('log').replaceChildren(...[...by.keys()].sort((a, b) => b - a).slice(0, 8).map((y, i) => {
    const list = by.get(y).sort((a, b) => b[4] - a[4]), most = i ? 5 : 12, div = el('div', { className: 'ev' }, el('h3', { textContent: bc(y) }));
    if (heads.get(y)) div.append(el('p', { className: 'big', textContent: heads.get(y) }));
    list.slice(0, most).forEach(e => div.append(el('p', {}, ...say(e))));
    if (list.length > most) div.append(el('p', { className: 'muted', textContent: `and ${list.length - most} smaller changes` }));
    return div;
  }));
}

function pick(p, fly = false) {
  if (p !== annexing) stopAnnex();
  if (p !== picked) editing = false;
  picked = p;
  $('info').hidden = p === null;
  if (p !== null) {
    info();
    if (innerWidth <= 760) $('side').scrollTop = 0;
    const r = rowsAt(p, year)[0];
    if (fly && r) goTo(r);
  }
  redraw();
}
function goTo(r) {                                       // move there if it is off screen or tiny
  build(r);
  const size = r.label[3], px = size * view.k, w = W / dpr, h = H / dpr;
  if (px < 60) view.k = Math.min(60, Math.min(w, h) * 0.3 / Math.max(size, 1));
  const sx = (r.label[0] - view.x) * view.k, sy = (-r.label[1] - view.y) * view.k;
  if (px < 60 || Math.abs(sx) > w * 0.42 || Math.abs(sy) > h * 0.38) { view.x = r.label[0]; view.y = -r.label[1]; }
  clamp(); redraw();
}
let series = [], editing = false;
function info() {
  const p = picked, life = lifeOf(p), box = $('info'), one = typeof p === 'number' ? states[p] : null, show = MEASURES[measure][1];
  if (!life.length) { box.hidden = true; picked = null; stopAnnex(); return; }
  series = life.map(([a, b, l]) => [a, b, total(l, a), total(l, b)]);
  const from = series[0][0], to = series[series.length - 1][1];
  let peak = [from, -1];
  for (const [a, b, v, w] of series) { if (v > peak[1]) peak = [a, v]; if (w > peak[1] * 1.0001) peak = [b, w]; }
  const color = one ? one.color : D.empires[+p.slice(1)][2], sw = el('i'); sw.style.background = color;
  const button = (textContent, onclick, props = {}) => el('button', { type: 'button', textContent, onclick, ...props });
  const close = button('×', () => pick(null), { className: 'close', ariaLabel: 'Close' });
  const jump = (t, y) => button(t, () => { play(false); setYear(y); pick(p, true); });
  const other = (t, i) => button(`${t} ${states[i].name}`, () => { play(false); const l = lifeOf(i); if (l.length) setYear(t === 'Before:' ? l[l.length - 1][1] : l[0][0]); pick(i, true); });
  const W0 = 270, H0 = 60, X = y => ((y - from) / Math.max(1, to + 1 - from) * W0).toFixed(1), Z = a => (H0 - a / (peak[1] || 1) * (H0 - 4)).toFixed(1);
  let d = `M0,${H0}`, end = from - 1;
  for (const [a, b, v, w] of series) { if (a > step(end, 1)) d += `L${X(end + 1)},${H0}L${X(a)},${H0}`; d += `L${X(a)},${Z(v)}L${X(b + 1)},${Z(w)}`; end = b; }
  const make = (tag, at) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in at) e.setAttribute(k, at[k]); return e; };
  const svg = make('svg', { viewBox: `0 0 ${W0} 74`, preserveAspectRatio: 'none', role: 'img', 'aria-label': `${MEASURES[measure][0]} over time` });
  svg.append(make('path', { d: `${d}L${W0},${H0}Z`, fill: color }), make('line', { y1: 0, y2: H0, stroke: '#fff', 'stroke-width': 1.5, 'vector-effect': 'non-scaling-stroke' }));
  const yearAt = e => { const b = svg.getBoundingClientRect(); return Math.round(from + (e.clientX - b.left) / b.width * (to - from)) || 1; };
  const note = el('p', { className: 'muted', id: 'graphNote' });
  svg.onpointermove = e => { const y = yearAt(e), l = rowsAt(p, y); note.textContent = `${bc(y)}: ${l.length ? show(total(l, y), y) : 'not on the map'}. Click to go there.`; };
  svg.onpointerleave = infoYear;
  svg.onclick = e => { play(false); setYear(yearAt(e)); };
  box.replaceChildren(close, el('h3', {}, sw, powerName(p)), el('p', { className: 'muted', textContent: `On this map ${span(from, to)}` }), el('div', { id: 'infoNow' }), svg, note);
  const btns = el('div', { className: 'jump' }, jump('Start', from), jump(`Peak: ${bc(peak[0])}`, peak[0]), jump('End', Math.min(to, LAST)));
  if (one && one.parent >= 0) btns.append(other('Before:', one.parent));
  if (one && one.heir >= 0) btns.append(other('After:', one.heir));
  if (one) { const r = rowsAt(p, year).find(r => r.s === p && r.over >= 0); if (r) btns.append(button(`Whole ${D.empires[r.over][0]}`, () => pick(`e${r.over}`))); }
  if (!shared) btns.append(button('Edit', () => { editing = !editing; if (!editing) stopAnnex(); info(); }, { ariaPressed: editing, className: 'edit' }));
  box.append(btns);
  if (editing && !shared) box.append(editor(p, button));
  if (one && one.wiki) box.append(el('p', {}, el('a', { href: `https://en.wikipedia.org/wiki/${encodeURIComponent(one.wiki.replace(/ /g, '_'))}`, target: '_blank', rel: 'noopener', textContent: 'Read more on Wikipedia' })));
  box.dataset.from = from; box.dataset.to = to;
  infoYear();
}
function infoYear() {
  if (picked === null || !$('infoNow')) return;
  const from = +$('info').dataset.from, to = +$('info').dataset.to, l = rowsAt(picked, year), now = $('infoNow');
  if (l.length) {
    const w = yearFigures(year), area = total(l, year, 'area'), pop = total(l, year, 'pop'), gdp = total(l, year, 'gdp');
    const place = powers(year, 'area').findIndex(o => o.p === picked) + 1, pct = pop / w.world * 100;
    const r = typeof picked === 'number' && l.find(r => r.s === picked && r.over >= 0 && D.empires[r.over][0] !== states[picked].name);
    const fact = (k, v) => el('div', {}, el('dt', { textContent: k }), el('dd', { textContent: v }));
    now.replaceChildren(...(r ? [el('div', { textContent: `Part of: ${D.empires[r.over][0]}` })] : []), el('dl', {},
      fact('Land', `${km(area)}${place ? ` (number ${place})` : ''}`),
      fact('People', pop >= 1000 ? `about ${big(pop, year)}${pct >= 0.1 ? ` (${sig(pct, 2)}% of the world)` : ''}` : 'no estimate'),
      fact('GDP', pop >= 1000 ? `about $${big(gdp, year)}` : 'no estimate'),
      fact('Per person', pop >= 1000 ? `about $${sig(gdp / pop, 2).toLocaleString('en')}` : 'no estimate')));
  } else now.textContent = `Not on the map in ${bc(year)}`;
  const x = (year - from) / Math.max(1, to - from) * 270, line = $('info').querySelector('line');
  line.setAttribute('x1', x); line.setAttribute('x2', x); line.style.display = x < 0 || x > 270 ? 'none' : '';
  $('graphNote').textContent = `${MEASURES[measure][0]} over time`;
}

// ------------------------------------------------------------------ the user's own changes
// Kept in this browser by original name, so they survive a rebuild of the data: {of, name, color} or {by, from, y0, y1}
const STORE = 'everyYear.changes';
const baseName = p => typeof p === 'string' ? `e:${baseEmpires[+p.slice(1)][0]}` : baseStates[p].name;
function findBase(n) {
  if (typeof n !== 'string') return -1;
  if (n.startsWith('e:')) { const i = baseEmpires.findIndex(e => e[0] === n.slice(2)); return i < 0 ? -1 : `e${i}`; }
  return baseStates.findIndex(s => s.name === n);
}
const pack = () => edits.map(e => e.by === undefined ? { of: baseName(e.of), name: e.name, color: e.color } : { by: baseName(e.by), from: baseName(e.from), y0: e.y0, y1: e.y1 });
function unpack(list) {                                  // anything malformed is dropped: links come from other people
  const good = y => Number.isInteger(y) && y >= FIRST && y <= LAST && y !== 0;
  return (Array.isArray(list) ? list.slice(0, 2000) : []).map(e => {
    if (!e || typeof e !== 'object') return null;
    if (e.of !== undefined) {
      const of = findBase(e.of), out = { of };
      if (of === -1) return null;
      if (typeof e.name === 'string' && e.name.trim()) out.name = e.name.trim().slice(0, 60);
      if (/^#[0-9a-f]{6}$/i.test(e.color)) out.color = e.color;
      return out.name || out.color ? out : null;
    }
    const by = findBase(e.by), from = findBase(e.from);
    return typeof by === 'number' && typeof from === 'number' && by >= 0 && from >= 0 && by !== from && good(e.y0) && good(e.y1) && e.y0 <= e.y1 ? { by, from, y0: e.y0, y1: e.y1 } : null;
  }).filter(Boolean);
}
function applyEdits() {
  states.forEach((s, i) => Object.assign(s, baseStates[i], { own: false }));
  D.empires.forEach((e, i) => e.splice(0, 3, ...baseEmpires[i]));
  for (const e of edits) if (e.of !== undefined) {
    if (typeof e.of === 'string') { const x = D.empires[+e.of.slice(1)]; if (e.name) x[0] = x[1] = e.name; if (e.color) x[2] = e.color; }
    else { const x = states[e.of]; if (e.name) x.name = x.short = e.name; if (e.color) { x.color = e.color; x.own = true; } }
  }
  const more = edits.filter(e => e.by !== undefined).flatMap(e => [e.y0, step(e.y1, 1)]).filter(y => y <= LAST);
  changes = [...new Set([...baseChanges, ...more])].sort((a, b) => a - b);
  rows.forEach(r => { r.color = undefined; });
  activeCache.clear();
}
function edited() {
  applyEdits();
  if (!shared) { try { localStorage.setItem(STORE, JSON.stringify(pack())); } catch { /* private window: the changes last until the tab closes */ } }
  shown = changes[changeAt(year)];
  if (picked !== null) info();
  if (annexing !== null) annexBar();
  panels(); mine(); redraw();
}
function rename(p, props) {
  let e = edits.find(e => e.of === p);
  if (!e) edits.push(e = { of: p });
  Object.assign(e, props);
  const base = typeof p === 'string' ? { name: baseEmpires[+p.slice(1)][0], color: baseEmpires[+p.slice(1)][2] } : baseStates[p];
  if (!e.name || e.name === base.name) delete e.name;
  if (!e.color || e.color === base.color) delete e.color;
  if (!e.name && !e.color) edits.splice(edits.indexOf(e), 1);
  edited();
}
function editor(p, button) {
  const name = el('input', { value: powerName(p), maxLength: 60 }), color = el('input', { type: 'color', value: typeof p === 'string' ? D.empires[+p.slice(1)][2] : states[p].color });
  name.onchange = () => rename(p, { name: name.value.trim() });
  color.onchange = () => rename(p, { color: color.value });
  const box = el('div', { id: 'editor' }, el('label', {}, 'Name', name), el('label', {}, 'Colour', color));
  if (typeof p === 'number') box.append(button(annexing === p ? 'Done adding land' : 'Add land…', () => { if (annexing === p) stopAnnex(); else { play(false); annexing = p; annexBar(); } info(); }, { className: 'wide' }));
  return box;
}
function annexBar() {
  const until = $('until').value.trim();
  $('annexText').textContent = `Click countries to give them to ${states[annexing].name} from ${bc(year)}. Click again to give them back.`;
  $('until').setAttribute('aria-invalid', until !== '' && !(readYear(until) >= year));
  $('annex').hidden = false;
}
function stopAnnex() { if (annexing !== null) { annexing = null; $('annex').hidden = true; } }
function annexClick(r) {
  const by = annexing;
  if (!r || r.s === by && !r.orig) return;
  if (r.s === by) edits = edits.filter(e => e !== r.edit); // give it back
  else { const end = readYear($('until').value.trim()); edits.push({ by, from: r.s, y0: year, y1: end >= year ? Math.min(end, LAST) : LAST }); }
  edited();
}
function mine() {                                        // the list of changes in the side panel
  const box = $('mine'), button = (textContent, onclick, label) => { const b = el('button', { textContent, onclick }); if (label) b.setAttribute('aria-label', label); return b; };
  box.hidden = !edits.length;
  if (!edits.length) return;
  const say = e => e.by === undefined ? `${baseName(e.of).replace(/^e:/, '')}: ${[e.name && `now called ${e.name}`, e.color && 'new colour'].filter(Boolean).join(', ')}`
    : `${states[e.by].name} holds ${states[e.from].name}, ${e.y1 === LAST ? `from ${bc(e.y0)}` : span(e.y0, e.y1)}`;
  const list = el('ul', {}, ...edits.map(e => el('li', {}, el('span', { textContent: say(e) }), ...(shared ? [] : [button('×', () => { edits = edits.filter(x => x !== e); edited(); }, `Undo: ${say(e)}`)]))));
  const acts = el('div', { className: 'jump' });
  if (shared) acts.append(
    button('Keep these', () => { if (!saved().length || confirm('This replaces the changes you made yourself. Continue?')) { shared = ''; setHash(); edited(); } }),
    button('Back to my map', () => { shared = ''; setHash(); edits = saved(); edited(); }));
  else acts.append(
    button('Copy link', async e => {
      const b = e.target, code = btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(pack())))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''), link = `${location.href.split('#')[0]}#${year}&e=${code}`;
      try { await navigator.clipboard.writeText(link); b.textContent = 'Copied'; } catch { prompt('Copy this link', link); }
      setTimeout(() => { b.textContent = 'Copy link'; }, 1500);
    }),
    button('Undo all', () => { if (confirm('Undo all your changes?')) { edits = []; stopAnnex(); edited(); } }));
  box.replaceChildren(el('h2', { textContent: shared ? 'Changes in this link' : 'Your changes' }), list, acts);
}
function saved() { try { return unpack(JSON.parse(localStorage.getItem(STORE))); } catch { return []; } }
function readHash() {                                    // #1444 or #1444&e=<changes>
  const m = location.hash.match(/^#(-?\d+)?(?:&e=([\w-]+))?/) || [];
  if (m[2]) try {
    const list = unpack(JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(m[2].replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)))));
    if (list.length) { edits = list; shared = m[2]; }
  } catch { /* a broken link still opens the year */ }
  return parseInt(m[1], 10);
}
async function toAtlas() {                               // this year, as a scenario on the atlas's provinces
  const b = $('toAtlas'), hex = c => c[0] === '#' ? c : `#${c.match(/\d+/g).map(n => (+n).toString(16).padStart(2, '0')).join('')}`;
  b.disabled = true; b.textContent = 'Preparing…';
  try {
    const res = await fetch('data/province-points.json');
    if (!res.ok) throw new Error(res.status);
    const points = await res.json(), nations = new Map(), assign = {};
    for (const id in points) {
      const n = new Map();
      for (const [x, lat] of points[id]) { const r = rowAt(x, py(lat)), k = r ? r.s : -1; n.set(k, (n.get(k) || 0) + 1); if (r && !nations.has(k)) nations.set(k, { id: `e${k}`, name: r.state.name, color: hex(colorOf(r)) }); }
      const [k] = [...n].sort((a, b) => b[1] - a[1])[0];
      if (k >= 0) assign[id] = `e${k}`;
    }
    const used = new Set(Object.values(assign));
    localStorage.setItem('altHistoryAtlas.import', JSON.stringify({ name: `What if… (from ${bc(year)})`, year, label: heads.get(year) || '', nations: [...nations.values()].filter(n => used.has(n.id)), assign }));
    b.textContent = 'Opening…';
    location.href = './';
  } catch (e) { b.textContent = 'Could not open it. Try again'; console.error(e); }
  b.disabled = false;
}

// ------------------------------------------------------------------ moving around
const fitK = () => Math.min(W / dpr / 360, H / dpr / (Y1 - Y0)), coverK = () => Math.max(W / dpr / 360, H / dpr / (Y1 - Y0));
function clamp() {
  view.k = Math.max(fitK(), Math.min(90, view.k));
  const hw = W / dpr / view.k / 2, hh = H / dpr / view.k / 2;
  view.x = hw >= 180 ? 0 : Math.max(-180 + hw, Math.min(180 - hw, view.x));
  view.y = hh * 2 >= Y1 - Y0 ? (Y0 + Y1) / 2 : Math.max(Y0 + hh, Math.min(Y1 - hh, view.y));
}
function zoomAt(f, px = W / dpr / 2, pyy = H / dpr / 2) {
  const dx = px - W / dpr / 2, dy = pyy - H / dpr / 2, wx = view.x + dx / view.k, wy = view.y + dy / view.k;
  view.k = Math.max(fitK(), Math.min(90, view.k * f));
  view.x = wx - dx / view.k; view.y = wy - dy / view.k;
  clamp(); redraw();
}
function resize() {
  const b = canvas.getBoundingClientRect(), old = W;
  dpr = Math.min(devicePixelRatio || 1, 2);
  W = canvas.width = Math.round(b.width * dpr); H = canvas.height = Math.round(b.height * dpr);
  if (!W || !H) return;
  if (!old) view = { k: coverK(), x: 15, y: -22 };
  clamp();
  if (D) redraw();
}
function hit(px, pyy) {                                  // smallest state under the pointer
  const s = view.k, x = view.x + (px - W / dpr / 2) / s, y = view.y + (pyy - H / dpr / 2) / s;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  return ctx.isPointInPath(landPath, x, y, 'evenodd') ? rowAt(x, y) : null;
}
function rowAt(x, y) {
  const list = active(year);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  for (let i = list.length - 1; i >= 0; i--) {
    const r = build(list[i]);
    if (x >= r.box[0] && x <= r.box[2] && y >= r.box[1] && y <= r.box[3] && ctx.isPointInPath(r.path, x, y)) return r;
  }
  return null;
}
function tip(r, x, y) {
  $('tip').hidden = !r;
  canvas.classList.toggle('over', !!r);
  if (!r) return;
  const over = r.over >= 0 && D.empires[r.over][0] !== r.state.name ? ` · ${D.empires[r.over][0]}` : '';
  $('tip').replaceChildren(r.state.name, el('small', { textContent: `${km(r.area)}, about ${big(value(r, 'pop', year), year)} people${over}` }));
  const t = $('tip');
  t.style.left = `${Math.min(x + 14, W / dpr - t.offsetWidth - 6)}px`;
  t.style.top = `${y + 18 + t.offsetHeight > H / dpr ? y - t.offsetHeight - 8 : y + 18}px`;
}
function readYear(t) {                                   // "1444", "AD 79", "500 BC", "-500"
  const m = t.match(/^(?:ad|ce)?\s*(-?\d+)\s*(b\.?c\.?e?\.?)?/i);
  return m ? (m[2] ? -Math.abs(m[1]) : +m[1]) : NaN;
}
function controls() {
  const ptr = new Map(); let moved = 0, gapWas = 0;
  const at = e => { const b = canvas.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
  canvas.addEventListener('pointerdown', e => { canvas.setPointerCapture(e.pointerId); ptr.set(e.pointerId, at(e)); if (ptr.size === 1) moved = 0; gapWas = 0; });
  canvas.addEventListener('pointermove', e => {
    const p = at(e);
    if (!ptr.has(e.pointerId)) { if (e.pointerType === 'mouse' && !playing) tip(hit(...p), ...p); return; }
    const q = ptr.get(e.pointerId);
    ptr.set(e.pointerId, p);
    moved += Math.hypot(p[0] - q[0], p[1] - q[1]) + (ptr.size > 1 ? 10 : 0);
    if (moved < 5) return;
    canvas.classList.add('drag'); tip(null);
    view.x -= (p[0] - q[0]) / view.k / ptr.size; view.y -= (p[1] - q[1]) / view.k / ptr.size;
    if (ptr.size === 2) {
      const [a, b] = [...ptr.values()], gap = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (gapWas) zoomAt(gap / gapWas, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
      gapWas = gap;
    }
    clamp(); redraw();
  });
  const up = e => {
    if (!ptr.delete(e.pointerId)) return;
    gapWas = 0; canvas.classList.remove('drag');
    if (e.type === 'pointerup' && moved < 5 && !ptr.size) { const r = hit(...at(e)); if (annexing !== null) annexClick(r); else pick(r && r.s !== picked ? r.s : null); }
  };
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('pointerleave', () => tip(null));
  canvas.addEventListener('wheel', e => { e.preventDefault(); zoomAt(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015)), ...at(e)); }, { passive: false });
  $('zin').onclick = () => zoomAt(1.6);
  $('zout').onclick = () => zoomAt(1 / 1.6);
  $('zfit').onclick = () => { view.k = 0; clamp(); redraw(); };

  for (let i = 1; i <= 5; i++) { const b = el('button', { textContent: i, title: `Speed ${i}` }); b.onclick = () => setSpeed(i); $('speeds').append(b); }
  setSpeed(3);
  $('play').onclick = () => play(!playing);
  $('prev').onclick = () => hop(-1);
  $('next').onclick = () => hop(1);
  $('restart').onclick = () => { setYear(FIRST); play(true); };
  for (const k in MEASURES) { const b = el('button', { textContent: MEASURES[k][0], value: k }); b.onclick = () => setMeasure(k); $('measures').append(b); }
  setMeasure('area');
  $('annexDone').onclick = () => { stopAnnex(); if (picked !== null) info(); };
  $('until').oninput = annexBar;
  $('toAtlas').onclick = toAtlas;
  $('slider').oninput = e => { play(false); setYear(toYear(e.target.value / 4000)); };
  $('go').onsubmit = e => {
    e.preventDefault();
    const y = readYear($('goYear').value.trim());
    if (y) { play(false); setYear(y); $('goYear').value = ''; $('goYear').blur(); }
  };
  for (const [y, minor] of [[-2000, 1], [-500], [117], [476, 1], [750], [1000, 1], [1279], [1444, 1], [1600], [1700, 1], [1812], [1880, 1], [1914], [1945, 1], [1991]]) {
    const b = el('button', { textContent: y < 0 ? bc(y) : y, className: minor ? 'minor' : '', title: heads.get(y) || '' });
    b.style.left = `${toPos(y) * 100}%`;
    b.onclick = () => { play(false); setYear(y); };
    $('ticks').append(b);
  }
  addEventListener('keydown', e => {
    if (e.target.matches('input:not(#slider)') || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key, btn = e.target.closest('button, a, summary');
    if (k === ' ' && !btn) play(!playing);
    else if (k === 'ArrowRight') hop(1);
    else if (k === 'ArrowLeft') hop(-1);
    else if (k === 'Escape') { if (annexing === null) pick(null); else $('annexDone').click(); }
    else if (k >= '1' && k <= '5') setSpeed(+k);
    else if (k === '+' || k === '=') zoomAt(1.6);
    else if (k === '-') zoomAt(1 / 1.6);
    else return;
    e.preventDefault();
  });
  addEventListener('hashchange', () => { if (location.hash.includes('&e=') && !location.hash.endsWith(`&e=${shared}`)) return location.reload(); const y = parseInt(location.hash.slice(1), 10); if (y && y !== year) { play(false); setYear(y); } });

  const plain = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const items = [...D.empires.map((e, i) => [`e${i}`, e[0], 'with its colonies and dependencies']), ...states.map(s => { const l = stateRows[s.id]; return [s.id, s.name, span(l[0].from, l[l.length - 1].to), s.short]; })]
    .map(i => [...i.slice(0, 3), plain(`${i[1]} ${i[3] || ''}`)]);
  const label = p => powerName(p) === baseName(p).replace(/^e:/, '') ? '' : powerName(p);   // the user's name for it, if any
  const find = () => {
    const q = plain($('search').value.trim()), res = $('results');
    res.hidden = !q;
    if (!q) return;
    const list = items.filter(i => i[3].includes(q) || plain(label(i[0])).includes(q)).sort((a, b) => b[3].startsWith(q) - a[3].startsWith(q) || a[1].length - b[1].length).slice(0, 12);
    res.replaceChildren(...(list.length ? list.map(([p, n, when]) => {
      const b = el('button', {}, label(p) || n, el('small', { textContent: when }));
      b.onclick = () => {
        $('search').value = ''; $('search').blur(); res.hidden = true; play(false);
        if (!rowsAt(p, year).length) { const l = lifeOf(p); if (l.length) setYear(l.reduce((a, b) => total(b[2], b[0], 'area') > total(a[2], a[0], 'area') ? b : a)[0]); }
        pick(p, true);
      };
      return b;
    }) : [el('button', { disabled: true, textContent: 'No state by that name' })]));
  };
  $('search').oninput = find;
  $('search').onkeydown = e => { if (e.key === 'Enter') $('results').querySelector('button:not([disabled])')?.click(); if (e.key === 'Escape') { $('search').value = ''; find(); } };
  addEventListener('pointerdown', e => { if (!$('searchBox').contains(e.target)) $('results').hidden = true; });
}

load().then(() => {
  $('loading').remove();
  const y = readHash();
  if (!shared) edits = saved();
  applyEdits();
  resize(); controls(); mine();
  new ResizeObserver(resize).observe(canvas);
  setYear(y || 1444);
}).catch(e => { $('loading').textContent = `The map data did not load (${e.message}). Reload to try again.`; console.error(e); });
