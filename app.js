// Alt History Atlas — a static, no-build map editor for alternate-history scenarios.
// Libraries (global): d3, d3-geo-projection, topojson-client.
'use strict';

const STORE = 'altHistoryAtlas.v2';
const SETTINGS = 'altHistoryAtlas.settings';
const UNOWNED = '#e0e0e0';
const ICE = '#ffffff';
const W = 2000; // internal map width, in SVG units
const PALETTE = ['#c0392b', '#2e86c1', '#27ae60', '#f1c40f', '#8e44ad', '#e67e22', '#16a085', '#d35400',
  '#7f8c8d', '#c71585', '#1abc9c', '#b7950b', '#5d6d7e', '#a04000', '#1f618d', '#239b56', '#6c3483', '#f39c12'];

// Map styles live in the SVG itself so PNG/SVG exports look exactly like the screen.
const MAP_CSS = `
.sphere{fill:#9dcbf5}
.outline{fill:none;stroke:#4a5d75;stroke-width:1;vector-effect:non-scaling-stroke}
.grat{fill:none;stroke:#fff;stroke-opacity:.4;stroke-width:.5;vector-effect:non-scaling-stroke}
.prov path{stroke:none}
.prov path:hover{stroke:#000;stroke-width:1.5;vector-effect:non-scaling-stroke}
.lakes{fill:#9dcbf5;stroke:#3d4f66;stroke-width:.4;vector-effect:non-scaling-stroke;pointer-events:none}
.provb{fill:none;stroke:#a89c62;stroke-opacity:.75;stroke-width:.35;vector-effect:non-scaling-stroke;pointer-events:none}
.cntyb{fill:none;stroke:#8a8a8a;stroke-opacity:.7;stroke-width:.25;vector-effect:non-scaling-stroke;pointer-events:none}
.ctryb{fill:none;stroke:#555;stroke-width:.6;vector-effect:non-scaling-stroke;pointer-events:none}
.coast{fill:none;stroke:#2d3a4a;stroke-width:.6;vector-effect:non-scaling-stroke;pointer-events:none}
.real path{stroke:#111;stroke-opacity:.45;stroke-width:.6;stroke-linejoin:round;vector-effect:non-scaling-stroke;pointer-events:none}
.natb{fill:none;stroke:#111;stroke-width:1.5;stroke-linejoin:round;vector-effect:non-scaling-stroke;pointer-events:none}
.flags image{pointer-events:none}
.refb{fill:none;stroke:#e00000;stroke-opacity:.95;stroke-width:1.8;stroke-dasharray:6 4;vector-effect:non-scaling-stroke;pointer-events:none}
.labels text{font-family:Georgia,'Times New Roman',serif;font-weight:bold;text-anchor:middle;dominant-baseline:middle;fill:#111;stroke:#fff;stroke-opacity:.75;paint-order:stroke;stroke-linejoin:round;pointer-events:none;letter-spacing:.04em}
`;

const $ = id => document.getElementById(id);
const uid = () => Math.random().toString(36).slice(2, 10);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// ---------------------------------------------------------------- state
function newScenario(name = 'New scenario') {
  return { id: uid(), name, pod: '', nations: [], snapshots: [{ id: uid(), year: 1900, label: 'Start', notes: '', assign: {} }], snap: 0 };
}
function loadJSON(key) { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } }

let state = loadJSON(STORE);
if (!state || !Array.isArray(state.scenarios) || !state.scenarios.length) {
  const s = newScenario('My first timeline');
  state = { current: s.id, scenarios: [s] };
}
// A year opened from every-year.html arrives here once, as a new scenario.
const incoming = loadJSON('altHistoryAtlas.import');
if (incoming && Array.isArray(incoming.nations) && incoming.assign) {
  const s = newScenario(incoming.name);
  s.pod = `Copied from the Every Year map of ${incoming.year < 0 ? `${-incoming.year} BC` : incoming.year}. What changes?`;
  s.nations = incoming.nations.map(n => ({ id: n.id, name: n.name, color: n.color, notes: '', flag: '' }));
  Object.assign(s.snapshots[0], { year: incoming.year, label: incoming.label || '', assign: incoming.assign });
  state.scenarios.push(s); state.current = s.id;
}
localStorage.removeItem('altHistoryAtlas.import');
const settings = Object.assign({ projection: 'winkel3', labels: true, prov: true, countries: true, natb: true, grat: false, brushSize: 1, detail: {}, flags: false, ref: false, real: true }, loadJSON(SETTINGS));
if (settings.counties) settings.detail.USA = 3; // migrate the old US counties toggle
delete settings.counties;

let saveTimer = null;
function save() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    if (history) { settings.historySnap = history.snap; saveSettings(); }
    try { localStorage.setItem(STORE, JSON.stringify(state)); }
    catch { flash('Browser storage is full. Export your scenarios to keep them safe.', 6000); }
  }, 250);
}
function saveSettings() { localStorage.setItem(SETTINGS, JSON.stringify(settings)); }

// Base maps: the real-world province map, or province maps traced from game map images.
const BASES = {
  world: { label: 'World provinces (Natural Earth)' },
  hoi4: { label: 'HOI4 provinces', file: 'data/game/hoi4.topo.json', unit: 'HOI4 province' },
  eu5: { label: 'EU5 locations', file: 'data/game/eu5.topo.json', unit: 'EU5 location' },
};
const baseOf = s => (BASES[s.base] ? s.base : 'world');
const SEA = '#86b8e8', WASTE = '#9b9b9b';

const HIST_ID = '__history__';
let history = null;      // the built-in real-world atlas, loaded from data/history/atlas.json (never saved)
let flagIndex = { modern: {}, historic: {} };
const sc = () => (state.current === HIST_ID && history) || state.scenarios.find(s => s.id === state.current) || state.scenarios[0];
const readOnly = () => !!sc().builtin;
function roBlock() {
  if (!readOnly()) return false;
  flash('Real-history maps are read-only. Click "Branch from this map" to make an editable copy.', 3500);
  return true;
}
const snap = () => { const s = sc(); s.snap = Math.min(Math.max(0, s.snap | 0), s.snapshots.length - 1); return s.snapshots[s.snap]; };
const nationById = id => sc().nations.find(n => n.id === id);

let tool = 'brush';
let activeNation = null;
let undoStack = [], redoStack = [];
let spaceDown = false;

// ---------------------------------------------------------------- map setup
let topo, provObj, provFeatures, lakes, pathEls = [], featById = new Map(), elById = new Map();
let meshes = {};
let curBase = 'world';
const baseCache = {};          // key -> { topo, provObj, feats, els, meshes, g }
const activeDetail = () => (curBase === 'world' ? detail : {});
// Optional detail layers (admin levels 3/4: districts, counties, ...), loaded per country on demand.
// Level 0 = continent, 1 = country, 2 = state/province (base map), 3 = district, 4 = sub-district.
let continents = {}, detailIndex = {};
const detail = {};            // a3 -> { 3: layer, 4: layer }; layer = { topo, obj, feats, els, mesh }
const childrenOf = new Map(); // unit id -> ids of the finer units inside it
const groups = {};            // level -> <g> holding that level's paths
// Level actually on screen per country (3/4 = district layers). The wanted level is the user's choice
// for that country, else whatever the map needs: a map with district-level owners in a country shows
// that country's districts automatically (the history atlas uses this for borders that cut provinces).
let shownLevels = {}, autoLevels = {};
const failedLayers = new Set();
const levelOf = a3 => shownLevels[a3] || 2;
const wantLevel = a3 => (curBase !== 'world' || failedLayers.has(a3) ? 2 : settings.detail[a3] ?? autoLevels[a3] ?? 2);
let popTable = null;
let projection, geoPath, H = 1000;
const svg = d3.select('#map');
svg.append('style').text(MAP_CSS);
const root = svg.append('g').attr('class', 'root');
const L = {};
['sphere', 'grat', 'prov', 'real', 'flags', 'provb', 'cntyb', 'ctryb', 'coast', 'lakes', 'natb', 'refb', 'labels', 'outline'].forEach(k => {
  L[k] = (k === 'prov' || k === 'real' || k === 'labels' || k === 'flags') ? root.append('g').attr('class', k) : root.append('path').attr('class', k);
});

const zoom = d3.zoom()
  .scaleExtent([1, 60])
  .filter(e => {
    if (e.type === 'wheel') return true;
    if (e.type === 'dblclick') return false;
    if (e.type === 'touchstart') return e.touches.length > 1 || tool === 'pan';
    return e.button === 1 || e.button === 2 || spaceDown || (tool === 'pan' && e.button === 0);
  })
  .on('zoom', e => root.attr('transform', e.transform));
svg.call(zoom).on('dblclick.zoom', null);
svg.on('contextmenu', e => e.preventDefault());

function makeProjection(name) {
  switch (name) {
    case 'robinson': return d3.geoRobinson();
    case 'equalEarth': return d3.geoEqualEarth();
    case 'miller': return d3.geoMiller();
    case 'equirect': return d3.geoEquirectangular();
    case 'mercator': return d3.geoMercator();
    default: return d3.geoWinkel3();
  }
}

function layout() {
  projection = makeProjection(settings.projection);
  const sphere = { type: 'Sphere' };
  if (settings.projection === 'mercator') {
    projection.fitWidth(W, { type: 'MultiPoint', coordinates: [[-180, 84], [180, -80]] });
    const [x0, y0] = projection([-180, 84]), [, y1] = projection([180, -80]);
    projection.translate([projection.translate()[0], projection.translate()[1] - y0]);
    H = Math.ceil(y1 - y0);
    projection.clipExtent([[0, 0], [W, H]]);
  } else {
    projection.fitWidth(W - 4, sphere);
    const b = d3.geoPath(projection).bounds(sphere);
    H = Math.ceil(b[1][1] - b[0][1]) + 4;
    projection.fitExtent([[2, 2], [W - 2, H - 2]], sphere);
  }
  geoPath = d3.geoPath(projection);
  svg.attr('viewBox', `0 0 ${W} ${H}`);
  zoom.translateExtent([[0, 0], [W, H]]).extent([[0, 0], [W, H]]);

  const outline = settings.projection === 'mercator'
    ? `M0,0H${W}V${H}H0Z` : geoPath(sphere);
  L.sphere.attr('d', outline);
  L.outline.attr('d', outline);
  L.grat.attr('d', geoPath(d3.geoGraticule10()));
  pathEls.forEach((el, i) => el.setAttribute('d', geoPath(provFeatures[i]) || ''));
  L.provb.attr('d', geoPath(meshes.prov));
  layoutDetail();
  L.ctryb.attr('d', geoPath(meshes.ctry));
  L.coast.attr('d', geoPath(meshes.coast));
  L.lakes.attr('d', curBase === 'world' ? geoPath(lakes) : null);
  labelCache = null;
  clearCenters();
  updateDerived();
  applyLayerVisibility();
}

function applyLayerVisibility() {
  L.grat.attr('display', settings.grat ? null : 'none');
  L.provb.attr('display', settings.prov ? null : 'none');
  L.ctryb.attr('display', settings.countries && curBase === 'world' ? null : 'none');
  L.natb.attr('display', settings.natb ? null : 'none');
  L.cntyb.attr('display', curBase === 'world' ? null : 'none');
  for (const k of [3, 4]) if (groups[k]) groups[k].style.display = curBase === 'world' ? '' : 'none';
  L.labels.attr('display', settings.labels ? null : 'none');
  L.flags.attr('display', settings.flags ? null : 'none');
  drawRef();
  drawReal();
}

// Simplification can flip a tiny ring's direction, and d3 then fills the whole globe instead.
// Reverse such rings in the topology itself so fills, meshes and merges all agree.
function fixWinding(t, obj) {
  const flip = ring => ring.reverse().map(i => ~i);
  for (const g of obj.geometries) {
    const polys = g.type === 'Polygon' ? [g.arcs] : g.type === 'MultiPolygon' ? g.arcs : [];
    for (const rings of polys) {
      const geom = topojson.feature(t, { type: 'Polygon', arcs: [rings[0]] }).geometry;
      if (d3.geoArea(geom) > 2 * Math.PI) rings[0] = flip(rings[0]);
      for (let r = 1; r < rings.length; r++) { // holes must run the other way
        const h = topojson.feature(t, { type: 'Polygon', arcs: [rings[r]] }).geometry;
        if (d3.geoArea(h) < 2 * Math.PI) rings[r] = flip(rings[r]);
      }
    }
  }
}

async function loadData() {
  try {
    const [t, lk] = await Promise.all([
      fetch('data/provinces.topo.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }),
      fetch('data/lakes.geo.json').then(r => r.ok ? r.json() : { type: 'FeatureCollection', features: [] }),
    ]);
    topo = t; lakes = lk;
  } catch (err) {
    flash('Could not load the map data. Run the site through a web server (see README); opening index.html directly does not work.', 0);
    throw err;
  }
  provObj = topo.objects.provinces;
  fixWinding(topo, provObj);
  provFeatures = topojson.feature(topo, provObj).features;
  const a3 = g => g.properties.a3;
  meshes.prov = topojson.mesh(topo, provObj, (a, b) => a !== b && a3(a) === a3(b));
  meshes.ctry = topojson.mesh(topo, provObj, (a, b) => a !== b && a3(a) !== a3(b));
  meshes.coast = topojson.mesh(topo, provObj, (a, b) => a === b);

  const g = L.prov.append('g').attr('class', 'base-world').node();
  provFeatures.forEach((f, i) => {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    el.__data__ = f; el.__idx = i;
    g.appendChild(el);
    pathEls.push(el);
    featById.set(f.properties.id, f);
    elById.set(f.properties.id, el);
  });
  groups[3] = L.prov.append('g').attr('class', 'l3').node();
  groups[4] = L.prov.append('g').attr('class', 'l4').node();
  baseCache.world = { topo, provObj, feats: provFeatures, els: pathEls, meshes, g };
  layout();
  repaintAll();
  flash(`${provFeatures.length.toLocaleString()} provinces loaded`, 2500);
  initDetail();
  initHistory();
  if (baseOf(sc()) !== 'world') switchBase(baseOf(sc()));
}

// Swap the paintable layer. Everything else (painting, borders, labels, flags, export) works on
// whichever base is current through topo / provObj / provFeatures / pathEls / meshes.
async function loadBase(key) {
  const t = await fetch(BASES[key].file).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const obj = t.objects.provinces;
  fixWinding(t, obj);
  const feats = topojson.feature(t, obj).features;
  const kindName = { land: 'Land', sea: 'Sea zone', waste: 'Wasteland' };
  for (const [i, gm] of obj.geometries.entries()) {
    const p = feats[i].properties, num = p.id.slice(key.length);
    p.kind = p.t; delete p.t;
    p.n = `${BASES[key].unit} ${num}`; p.c = kindName[p.kind] || '';
    gm.properties = p;
  }
  const kind = x => x.properties.kind;
  const g = L.prov.insert('g', '.l3').attr('class', 'base-' + key).node();
  const els = feats.map((f, i) => {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    el.__data__ = f; el.__idx = i;
    g.appendChild(el);
    featById.set(f.properties.id, f); elById.set(f.properties.id, el);
    return el;
  });
  const m = {
    prov: topojson.mesh(t, obj, (a, b) => a !== b && (kind(a) === 'sea') === (kind(b) === 'sea')),
    ctry: { type: 'MultiLineString', coordinates: [] },
    coast: topojson.mesh(t, obj, (a, b) => (kind(a) === 'sea') !== (kind(b) === 'sea')),
  };
  baseCache[key] = { topo: t, provObj: obj, feats, els, meshes: m, g };
}
async function switchBase(key) {
  if (!baseCache[key]) {
    try { flash(`Loading ${BASES[key].label}…`, 0); await loadBase(key); }
    catch { flash('Could not load that base map (it needs a web server and internet).', 5000); return; }
  }
  if (baseOf(sc()) !== key) return; // the user moved on while it loaded
  const b = baseCache[key];
  for (const k in baseCache) baseCache[k].g.style.display = k === key ? '' : 'none';
  curBase = key;
  ({ topo, provObj, feats: provFeatures, els: pathEls, meshes } = b);
  refreshLevels();
  layout();
  repaintAll();
  flash(`${BASES[key].label}: ${provFeatures.length.toLocaleString()} provinces`, 2500);
}

// ---------------------------------------------------------------- admin levels 3 and 4 (on demand)
async function initDetail() {
  const getJSON = u => fetch(u).then(r => (r.ok ? r.json() : {})).catch(() => ({}));
  [detailIndex, continents, popTable] = await Promise.all([getJSON('data/admin/index.json'), getJSON('data/continents.json'), getJSON('data/population.json')]);
  if (!popTable || !popTable.regions) popTable = null;
  for (const a3 of Object.keys(settings.detail)) if (!detailIndex[a3]) delete settings.detail[a3];
  renderDetailList();
  repaintAll(); renderNations();
}

async function loadLayer(a3, lv) {
  detail[a3] = detail[a3] || {};
  if (detail[a3][lv]) return;
  const meta = detailIndex[a3].levels.find(x => x.level === lv);
  const t = await fetch('data/admin/' + meta.file).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const obj = t.objects.u;
  fixWinding(t, obj);
  const feats = topojson.feature(t, obj).features;
  const els = feats.map(f => {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    el.__data__ = f; el.style.display = 'none';
    groups[lv].appendChild(el);
    featById.set(f.properties.id, f); elById.set(f.properties.id, el);
    const parent = lv === 3 ? f.properties.p : f.properties.p3;
    (childrenOf.get(parent) || childrenOf.set(parent, []).get(parent)).push(f.properties.id);
    return el;
  });
  detail[a3][lv] = { topo: t, obj, feats, els, mesh: topojson.mesh(t, obj), centers: null };
  if (geoPath) els.forEach((el, i) => el.setAttribute('d', geoPath(feats[i]) || ''));
}

function layoutDetail() {
  for (const a3 in detail) for (const lv in detail[a3]) {
    const l = detail[a3][lv];
    l.els.forEach((el, i) => el.setAttribute('d', geoPath(l.feats[i]) || ''));
  }
  drawDetailMesh();
}
function drawDetailMesh() {
  let d = '';
  for (const a3 in shownLevels) { const l = detail[a3] && detail[a3][shownLevels[a3]]; if (l) d += geoPath(l.mesh) || ''; }
  L.cntyb.attr('d', d);
}

// Bring the shown levels in line with the wanted ones, loading layers as needed (in the background).
let levelJob = null;
function refreshLevels() {
  if (!topo || !Object.keys(detailIndex).length) return;
  autoLevels = {};
  if (curBase === 'world') for (const k in snap().assign) {
    const m = /^([A-Z]{3})-([34])-/.exec(k);
    if (m && detailIndex[m[1]]) autoLevels[m[1]] = Math.max(autoLevels[m[1]] || 2, +m[2]);
  }
  const want = {}, missing = [];
  for (const a3 in detailIndex) {
    const lv = wantLevel(a3);
    if (lv < 3) continue;
    let ok = true;
    for (let k = 3; k <= lv; k++) if (!(detail[a3] && detail[a3][k])) ok = false;
    if (ok) want[a3] = lv; else missing.push([a3, lv]);
  }
  if (missing.length && !levelJob) {
    levelJob = (async () => {
      const names = missing.map(([a3]) => detailIndex[a3].name);
      flash(`Loading district detail: ${names.slice(0, 4).join(', ')}${names.length > 4 ? ` and ${names.length - 4} more` : ''}…`, 0);
      for (const [a3, lv] of missing) {
        try { for (let k = 3; k <= lv; k++) await loadLayer(a3, k); }
        catch { failedLayers.add(a3); }
      }
      levelJob = null;
      flash(failedLayers.size ? 'Some district layers could not be loaded (they need a web server and internet).' : 'District detail loaded', 2500);
      repaintAll(); renderNations();
    })();
  }
  const same = Object.keys(want).length === Object.keys(shownLevels).length && Object.keys(want).every(k => shownLevels[k] === want[k]);
  if (same) return;
  shownLevels = want;
  if (baseCache.world) baseCache.world.els.forEach((el, i) => { el.style.pointerEvents = shownLevels[baseCache.world.feats[i].properties.a3] ? 'none' : ''; });
  for (const a3 in detail) for (const k in detail[a3]) {
    const on = shownLevels[a3] === +k ? '' : 'none';
    detail[a3][k].els.forEach(el => { el.style.display = on; });
  }
  drawDetailMesh();
  renderDetailList();
}

function setLevel(a3, lv) {
  failedLayers.delete(a3);
  if (lv === (autoLevels[a3] || 2)) delete settings.detail[a3]; else settings.detail[a3] = lv;
  saveSettings();
  repaintAll(); renderNations();
  if (!levelJob) flash(lv > 2 ? `${detailIndex[a3].name}: ${detailIndex[a3].levels.find(x => x.level === lv).label.toLowerCase()} shown` : `${detailIndex[a3].name}: provinces shown`, 3000);
}

function renderDetailList() {
  const keys = Object.keys(detailIndex).sort((x, y) => detailIndex[x].name.localeCompare(detailIndex[y].name));
  $('detailList').innerHTML = keys.map(a3 => {
    const d = detailIndex[a3], cur = levelOf(a3), auto = settings.detail[a3] === undefined && cur > 2;
    return `<label class="drow"${auto ? ' title="Shown automatically: this map has borders inside its provinces"' : ''}><span>${esc(d.name)}${auto ? ' <i class="auto">auto</i>' : ''}</span><select data-a3="${a3}"><option value="2"${cur === 2 ? ' selected' : ''}>Provinces</option>` +
      d.levels.map(l => `<option value="${l.level}"${cur === l.level ? ' selected' : ''}>${esc(l.label)} (${l.count.toLocaleString()})</option>`).join('') +
      '</select></label>';
  }).join('');
}

// ---------------------------------------------------------------- real-world history atlas
async function initHistory() {
  const getJSON = u => fetch(u).then(r => (r.ok ? r.json() : null)).catch(() => null);
  const [atlas, flags] = await Promise.all([getJSON('data/history/atlas.json'), getJSON('data/flags/index.json')]);
  if (flags) {
    flagIndex = flags;
    $('flagList').innerHTML = [...Object.keys(flags.modern), ...Object.keys(flags.historic)].sort()
      .map(n => `<option value="${esc(n)}">`).join('');
  }
  if (!atlas) { $('historyList').innerHTML = '<span class="muted">Real-history maps could not be loaded.</span>'; return; }
  const nations = atlas.nations.map((n, i) => ({ id: 'h' + (i + 1), name: n.name, color: n.color, notes: n.parent ? `Part of, or ruled by: ${n.parent}` : '' }));
  history = {
    id: HIST_ID, builtin: true, name: 'Real-world history (built-in)',
    pod: 'Real borders at milestone dates. From AD 1 to 1962, states the source maps draw are shown with their real shape, clipped to today\'s coastline ("Real borders" under Map); the rest snap to modern provinces, or to districts where a border cuts through a province (in 150 countries). From 1980 on, borders follow today\'s countries and provinces. Turn on "True historical borders" under Map to see the source outlines.\n\nSources: historical-basemaps by A. Ourednik (GPL-3.0), Natural Earth, districts from geoBoundaries (CC BY 4.0) and, for the UK, the Office for National Statistics (Open Government Licence v3.0; contains OS data © Crown copyright and database right 2024), flags from Wikimedia Commons and flag-icons.',
    nations,
    snapshots: atlas.snapshots.map(sn => {
      const assign = {};
      sn.owners.forEach((o, i) => { if (o) assign[atlas.provIds[i]] = 'h' + o; });
      for (const [lay, arr] of Object.entries(sn.detail || {})) // district owners: [number, nation, ...]
        for (let k = 0; k < arr.length; k += 2) assign[`${lay}-${String(arr[k]).padStart(4, '0')}`] = arr[k + 1] ? 'h' + arr[k + 1] : '-';
      const flags = {};
      for (const k in sn.flags || {}) flags['h' + k] = sn.flags[k];
      return { id: 'hs-' + sn.key, key: sn.key, ref: sn.source.startsWith('historical-basemaps') ? sn.key : null, year: sn.year, label: sn.label, notes: `${sn.notes}${sn.notes ? '\n\n' : ''}Source: ${sn.source}.`, assign, flags };
    }),
    snap: Math.min(settings.historySnap | 0, atlas.snapshots.length - 1),
  };
  if (state.current === HIST_ID) renderAll(); else renderScenario();
}

function renderHistoryList() {
  if (!history) return;
  const on = state.current === HIST_ID;
  $('historyList').innerHTML = history.snapshots.map((x, i) =>
    `<button data-i="${i}" class="${on && i === history.snap ? 'active' : ''}"><b>${x.year < 1000 ? 'AD ' + x.year : x.year}</b>${esc(x.label)}</button>`).join('');
}
$('historyList').onclick = e => {
  const b = e.target.closest('button[data-i]');
  if (!b || !history) return;
  if (playTimer) $('playBtn').click();
  history.snap = +b.dataset.i;
  if (state.current !== HIST_ID) { state.current = HIST_ID; undoStack = []; redoStack = []; activeNation = null; }
  renderAll();
};

// Copy the snapshot on screen (from any scenario) into a new editable scenario.
$('branchBtn').onclick = () => {
  const s = sc(), cur = snap();
  const used = new Set(Object.values(cur.assign));
  const remap = {};
  const nations = s.nations.filter(n => used.has(n.id)).map(n => {
    const id = uid(); remap[n.id] = id;
    return { id, name: n.name, color: n.color, notes: n.notes || '', flag: (cur.flags && cur.flags[n.id]) || n.flag || '' };
  });
  const assign = {};
  for (const [k, v] of Object.entries(cur.assign)) if (remap[v]) assign[k] = remap[v]; else if (v === '-') assign[k] = v;
  const yr = cur.year < 1000 ? 'AD ' + cur.year : cur.year;
  const ns = {
    id: uid(), name: `What if… (from ${yr})`, nations,
    pod: `Branched from ${s.builtin ? 'the real-world map' : '"' + s.name + '"'} of ${yr}${cur.label ? ' (' + cur.label + ')' : ''}. What changes?`,
    snapshots: [{ id: uid(), year: cur.year, label: cur.label || '', notes: '', assign, ref: cur.ref }], snap: 0,
  };
  if (baseOf(s) !== 'world') ns.base = baseOf(s);
  state.scenarios.push(ns); state.current = ns.id; undoStack = []; redoStack = []; activeNation = null;
  renderAll();
  flash(`New scenario with ${nations.length} nations. Paint away.`, 3500);
  $('scenarioName').select();
};

// ---------------------------------------------------------------- flags + true-border overlay
const flagOf = (n, sn) => (sn.flags && sn.flags[n.id]) || n.flag || '';
const flagHref = f => (/^(data:|https?:|blob:)/.test(f) ? f : 'data/flags/' + f);
function flagFromLabel(label) {
  return flagIndex.modern[label] || flagIndex.historic[label] || '';
}
function labelFromFlag(f) {
  if (!f) return '';
  if (f.startsWith('data:')) return 'Uploaded image';
  for (const [k, v] of Object.entries(flagIndex.modern)) if (v === f) return k;
  for (const [k, v] of Object.entries(flagIndex.historic)) if (v === f) return k;
  return f;
}

// One flag image per sizeable piece of territory, stretched to cover it and clipped to its shape.
function drawFlags(piecesByNation) {
  const g = L.flags.node();
  g.textContent = '';
  if (!settings.flags) return;
  const sn = snap();
  const NS = 'http://www.w3.org/2000/svg';
  const defs = document.createElementNS(NS, 'defs');
  g.appendChild(defs);
  let k = 0;
  for (const n of sc().nations) {
    const f = flagOf(n, sn), pieces = piecesByNation.get(n.id);
    if (!f || !pieces) continue;
    const href = flagHref(f);
    pieces.filter(p => p.area > 6).sort((a, b) => b.area - a.area).slice(0, 60).forEach(p => {
      const id = 'fc' + (k++);
      const cp = document.createElementNS(NS, 'clipPath');
      cp.setAttribute('id', id);
      const path = document.createElementNS(NS, 'path');
      path.setAttribute('d', p.d);
      cp.appendChild(path);
      defs.appendChild(cp);
      const [[x0, y0], [x1, y1]] = p.bounds;
      const img = document.createElementNS(NS, 'image');
      img.setAttribute('href', href);
      img.setAttribute('x', x0); img.setAttribute('y', y0);
      img.setAttribute('width', Math.max(1, x1 - x0)); img.setAttribute('height', Math.max(1, y1 - y0));
      img.setAttribute('preserveAspectRatio', 'xMidYMid slice');
      img.setAttribute('clip-path', `url(#${id})`);
      g.appendChild(img);
    });
  }
}

// ---- real borders: on the built-in history maps, states the source draws are filled with their real shape,
// clipped to today's coastline (data/history/true/<map>.json, from Empire Revival's tools/build_true.py)
let trueKeys = new Set(), realIds = null, realKey = null;
const realCache = new Map();
fetch('data/history/true/index.json').then(r => (r.ok ? r.json() : [])).then(k => { trueKeys = new Set(k); if (topo) drawReal(); }).catch(() => {});
function realKeyNow() {
  const sn = topo && settings.real && sc().builtin && curBase === 'world' && snap();
  return sn && trueKeys.has(sn.key) ? sn.key : null;
}
async function drawReal() {
  const key = realKeyNow();
  if (!key) { if (realKey) { realKey = null; realIds = null; L.real.selectAll('*').remove(); updateDerived(); } return; }
  if (!realCache.has(key)) {
    realCache.set(key, null);
    try {
      const j = await fetch(`data/history/true/${key}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
      fixWinding(j.t, j.t.objects.s);
      realCache.set(key, j.t);
    } catch { realCache.delete(key); flash('Could not load the real borders for this map.', 3000); return; }
  }
  const t = realCache.get(key);
  if (!t || realKeyNow() !== key) return;
  const fresh = realKey !== key;
  realKey = key;
  realIds = new Set(t.objects.s.geometries.map(g => 'h' + g.properties.i));
  L.real.selectAll('path').data(t.objects.s.geometries, g => key + g.properties.i).join('path')
    .attr('d', g => geoPath(topojson.feature(t, g)))
    .attr('fill', g => (nationById('h' + g.properties.i) || {}).color || UNOWNED);
  if (fresh) updateDerived();   // nation borders follow the real shapes
}

const refCache = new Map();
async function drawRef() {
  const key = settings.ref && topo && snap().ref;
  if (!key) { L.refb.attr('d', null); return; }
  if (!refCache.has(key)) {
    refCache.set(key, null);
    try {
      const t = await fetch(`data/history/borders/${key}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
      const o = t.objects.b;
      fixWinding(t, o);
      refCache.set(key, topojson.mesh(t, o)); // the source shapes overlap rather than share edges, so draw every outline
    } catch { refCache.delete(key); flash('Could not load the historical border overlay.', 3000); return; }
  }
  if (settings.ref && snap().ref === key && refCache.get(key)) L.refb.attr('d', geoPath(refCache.get(key)));
}

// ---------------------------------------------------------------- painting
// Units form a tree: province (level 2) > district (3) > sub-district (4). A unit with no owner of
// its own inherits from its nearest ancestor that has one ('-' means "explicitly unowned").
function ownerOf(p, a) {
  let v = a[p.id];
  if (v === undefined && p.p3) v = a[p.p3];
  if (v === undefined && p.p) v = a[p.p];
  return v && v !== '-' ? v : null;
}
function fillFor(f, assign) {
  const n = nationById(ownerOf(f.properties, assign));
  if (n) return n.color;
  const k = f.properties.kind;
  if (k) return k === 'sea' ? SEA : k === 'waste' ? WASTE : UNOWNED;
  return f.properties.a3 === 'ATA' ? ICE : UNOWNED;
}
function paintEl(id, a) {
  const el = elById.get(id);
  if (el) el.setAttribute('fill', fillFor(featById.get(id), a));
}
function repaintAll() {
  refreshLevels();
  const a = snap().assign;
  const paint = el => el.setAttribute('fill', fillFor(el.__data__, a));
  pathEls.forEach(paint);
  for (const a3 in detail) for (const lv in detail[a3]) detail[a3][lv].els.forEach(paint);
  updateDerived();
}

let stroke = null; // { snapId, changes: Map(id -> [before, after]), done: Set }
function record(id, before, after) {
  if (!stroke.changes.has(id)) stroke.changes.set(id, [before, after]);
  else stroke.changes.get(id)[1] = after;
}
// Finer units inside `id` lose their own overrides and repaint (they inherit the new owner).
function refreshTree(id, a) {
  const kids = childrenOf.get(id);
  if (!kids) return;
  for (const c of kids) {
    if (a[c] !== undefined) { record(c, a[c], undefined); delete a[c]; }
    paintEl(c, a);
    refreshTree(c, a);
  }
}
function setOwner(id, owner) {
  if (stroke.done.has(id)) return;
  stroke.done.add(id);
  const a = snap().assign;
  const p = featById.get(id).properties;
  let value = owner || undefined;
  if (!owner && ownerOf({ id: '', p: p.p, p3: p.p3 }, a)) value = '-'; // inherited owner: mark explicitly unowned
  const before = a[id];
  if (before !== value) {
    record(id, before, value);
    if (value) a[id] = value; else delete a[id];
  }
  paintEl(id, a);
  refreshTree(id, a);
}
const continentOf = a3 => continents[a3] || 'Other';
function applyTool(f) {
  const p = f.properties, id = p.id;
  if (tool === 'erase') return setOwner(id, null);
  if (tool === 'brush' || curBase !== 'world') return setOwner(id, activeNation);
  if (tool === 'district') return setOwner(p.p3 || id, activeNation);
  if (tool === 'state') return setOwner(p.p || id, activeNation);
  if (tool === 'country') {
    for (const g of provFeatures) if (g.properties.a3 === p.a3) setOwner(g.properties.id, activeNation);
  }
  if (tool === 'continent') {
    const c = continentOf(p.a3);
    for (const g of provFeatures) if (continentOf(g.properties.a3) === c) setOwner(g.properties.id, activeNation);
  }
}
function endStroke() {
  if (!stroke) return;
  if (stroke.changes.size) {
    undoStack.push(stroke); if (undoStack.length > 200) undoStack.shift();
    redoStack = [];
    save(); updateDerived(); renderNations(); updateUndoButtons();
  }
  stroke = null;
}
function provAt(x, y) {
  const el = document.elementFromPoint(x, y);
  return el && el.__data__ && el.__data__.properties && L.prov.node().contains(el) ? el.__data__ : null;
}

// Cached SVG-space centroids for fast circle-brush hit testing (built lazily per projection).
let provCenters = null;
function clearCenters() {
  provCenters = null;
  for (const a3 in detail) for (const lv in detail[a3]) detail[a3][lv].centers = null;
}
function centersFor(feats) {
  return feats.map(f => {
    const [x, y] = geoPath.centroid(f);
    return Number.isFinite(x) && Number.isFinite(y) ? [x, y, f.properties.id, f.properties.a3] : null;
  });
}
function clientToRoot(x, y) {
  const ctm = root.node().getScreenCTM();
  if (!ctm) return null;
  const pt = svg.node().createSVGPoint();
  pt.x = x; pt.y = y;
  const p = pt.matrixTransform(ctm.inverse());
  return { x: p.x, y: p.y, scale: Math.hypot(ctm.a, ctm.b) };
}
function dist2Seg(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy;
  let t = len2 ? ((px - ax) * dx + (py - ay) * dy) / len2 : 0;
  t = Math.max(0, Math.min(1, t));
  const rx = px - (ax + t * dx), ry = py - (ay + t * dy);
  return rx * rx + ry * ry;
}
function applyBrushAt(clientX, clientY, fUnder) {
  const owner = tool === 'erase' ? null : activeNation;
  if (fUnder) setOwner(fUnder.properties.id, owner);
  const radPx = settings.brushSize | 0;
  if (radPx <= 1) return;
  const cur = clientToRoot(clientX, clientY);
  if (!cur) return;
  const r = radPx / cur.scale, r2 = r * r;
  const prev = stroke.prev || cur;
  stroke.prev = cur;
  const minX = Math.min(prev.x, cur.x) - r, maxX = Math.max(prev.x, cur.x) + r;
  const minY = Math.min(prev.y, cur.y) - r, maxY = Math.max(prev.y, cur.y) + r;
  const hit = list => {
    for (const c of list) {
      if (!c) continue;
      const [cx, cy, id] = c;
      if (cx < minX || cx > maxX || cy < minY || cy > maxY) continue;
      if (dist2Seg(cx, cy, prev.x, prev.y, cur.x, cur.y) <= r2) setOwner(id, owner);
    }
  };
  if (!provCenters) provCenters = centersFor(provFeatures);
  for (const c of provCenters) {
    if (!c || levelOf(c[3]) > 2) continue;
    const [cx, cy, id] = c;
    if (cx < minX || cx > maxX || cy < minY || cy > maxY) continue;
    if (dist2Seg(cx, cy, prev.x, prev.y, cur.x, cur.y) <= r2) setOwner(id, owner);
  }
  for (const a3 in activeDetail()) {
    const lv = levelOf(a3), l = detail[a3][lv];
    if (lv < 3 || !l) continue;
    if (!l.centers) l.centers = centersFor(l.feats);
    hit(l.centers);
  }
}

let lastPointer = null;
function updateBrushRing(clientX, clientY) {
  const ring = $('brushRing');
  const rad = settings.brushSize | 0;
  const show = (tool === 'brush' || tool === 'erase') && rad > 1 && !spaceDown && clientX != null;
  ring.hidden = !show;
  if (!show) return;
  const r = $('stage').getBoundingClientRect();
  ring.style.left = (clientX - r.left) + 'px';
  ring.style.top = (clientY - r.top) + 'px';
  ring.style.width = (rad * 2) + 'px';
  ring.style.height = (rad * 2) + 'px';
  ring.classList.toggle('erase', tool === 'erase');
}
function setBrushSize(v) {
  settings.brushSize = Math.max(1, Math.min(80, Math.round(v)));
  $('brushSize').value = settings.brushSize;
  $('brushSizeVal').textContent = settings.brushSize === 1 ? '1' : settings.brushSize + 'px';
  saveSettings();
  if (lastPointer) updateBrushRing(lastPointer[0], lastPointer[1]);
}

svg.on('pointerdown', e => {
  if (typing()) document.activeElement.blur(); // so keyboard shortcuts work after editing a field
  if (e.button !== 0 || spaceDown || tool === 'pan') return;
  const f = provAt(e.clientX, e.clientY);
  const wide = (tool === 'brush' || tool === 'erase') && (settings.brushSize | 0) > 1;
  if (!f && !wide) return;
  if (tool === 'pick') {
    const owner = ownerOf(f.properties, snap().assign);
    selectNation(owner || null);
    setTool('brush');
    return;
  }
  if (roBlock()) return;
  if (tool !== 'erase' && !activeNation) { flash('Add or select a nation first, then paint.', 2500); return; }
  stroke = { snapId: snap().id, changes: new Map(), done: new Set(), prev: null };
  if (tool === 'brush' || tool === 'erase') applyBrushAt(e.clientX, e.clientY, f);
  else applyTool(f);
  e.preventDefault();
});
svg.on('pointermove', e => {
  lastPointer = [e.clientX, e.clientY];
  const f = provAt(e.clientX, e.clientY);
  if (stroke) {
    if (tool === 'brush' || tool === 'erase') applyBrushAt(e.clientX, e.clientY, f);
    else if (f) applyTool(f);
  }
  updateBrushRing(e.clientX, e.clientY);
  showHover(e, f);
});
svg.on('pointerleave', () => { lastPointer = null; $('hover').hidden = true; $('brushRing').hidden = true; });
window.addEventListener('pointerup', endStroke);
window.addEventListener('blur', endStroke);

function showHover(e, f) {
  const box = $('hover');
  if (!f || stroke) { box.hidden = true; return; }
  const p = f.properties, owner = nationById(ownerOf(p, snap().assign));
  const pp = p.pop ? popOf(p, snapYear()) : 0;
  box.innerHTML = `<b>${esc(p.n)}</b>${esc(p.t ? p.t + ', ' : '')}${esc(p.c)}` + (owner ? `<br>Held by <b style="display:inline">${esc(owner.name)}</b>` : '') +
    (pp ? `<br><span class="muted">Population ≈ ${fmtPop(pp)}${snapYear() !== null && popTable && snapYear() < popTable.now ? ' in ' + snapYear() : ''}</span>` : '');
  const r = $('stage').getBoundingClientRect();
  let x = e.clientX - r.left + 14, y = e.clientY - r.top + 14;
  box.hidden = false;
  if (x + box.offsetWidth > r.width) x -= box.offsetWidth + 28;
  if (y + box.offsetHeight > r.height) y -= box.offsetHeight + 28;
  box.style.left = x + 'px'; box.style.top = y + 'px';
}

function undo(fromStack, toStack, which) {
  if (readOnly()) return;
  const s = fromStack.pop(); if (!s) return;
  const target = sc().snapshots.findIndex(x => x.id === s.snapId);
  if (target < 0) return undo(fromStack, toStack, which); // snapshot was deleted
  sc().snap = target;
  const a = snap().assign;
  for (const [id, pair] of s.changes) { const v = pair[which]; if (v) a[id] = v; else delete a[id]; }
  toStack.push(s);
  renderAll(); save();
}
function updateUndoButtons() { $('undoBtn').disabled = !undoStack.length; $('redoBtn').disabled = !redoStack.length; }

// ---------------------------------------------------------------- derived layers: nation borders + labels
let labelCache = null;
function updateDerived() {
  if (!topo) return;
  const a = snap().assign;
  const own = g => ownerOf(g.properties, a) || '';
  const hidden = g => curBase === 'world' && levelOf(g.properties.a3) > 2;

  // Owners found inside each province whose country is shown at district level (memoised).
  const inside = new Map();
  for (const a3 in activeDetail()) {
    const lv = levelOf(a3), l = detail[a3][lv];
    if (lv > 2 && l) for (const g of l.obj.geometries) {
      const k = g.properties.p;
      (inside.get(k) || inside.set(k, new Set()).get(k)).add(own(g));
    }
  }
  const memo = new Map();
  const owners = g => {
    let s = memo.get(g);
    if (!s) { s = hidden(g) && inside.get(g.properties.id) || new Set([own(g)]); memo.set(g, s); }
    return s;
  };
  const only = s => (s.size === 1 ? s.values().next().value : null);
  const rk = realKey && realKeyNow() === realKey ? realIds : null;   // states drawn with their real shape
  const keep = (x, y) => {
    if (x === y) return false;
    if (rk && [...owners(x), ...owners(y)].some(o => rk.has(o))) return false;
    const hx = hidden(x), hy = hidden(y);
    if (!hx && !hy) return own(x) !== own(y);
    if (hx && hy && x.properties.a3 === y.properties.a3) return false; // the finer layer draws these
    const ox = only(owners(x)), oy = only(owners(y));
    return ox === null || oy === null || ox !== oy;
  };
  let d = geoPath(topojson.mesh(topo, provObj, keep)) || '';
  for (const a3 in activeDetail()) {
    const lv = levelOf(a3), l = detail[a3][lv];
    if (lv > 2 && l) d += geoPath(topojson.mesh(l.topo, l.obj, (x, y) => x !== y && own(x) !== own(y) && !(rk && (rk.has(own(x)) || rk.has(own(y)))))) || '';
  }
  if (rk) d += geoPath(topojson.mesh(realCache.get(realKey), realCache.get(realKey).objects.s, (x, y) => x !== y)) || '';   // borders between real shapes; their outer edges get a light line of their own
  L.natb.attr('d', d);

  // Labels: one per nation, on its largest contiguous piece, sized to fit.
  const add = (m, o, g) => (m.get(o) || m.set(o, []).get(o)).push(g);
  const sources = [{ t: topo, m: new Map() }];
  for (const g of provObj.geometries) { if (hidden(g)) continue; const o = own(g); if (o) add(sources[0].m, o, g); }
  for (const a3 in activeDetail()) {
    const lv = levelOf(a3), l = detail[a3][lv];
    if (lv < 3 || !l) continue;
    const s = { t: l.topo, m: new Map() };
    for (const g of l.obj.geometries) { const o = own(g); if (o) add(s.m, o, g); }
    sources.push(s);
  }
  const data = [], pieces = new Map();
  for (const n of sc().nations) {
    const polys = [];
    for (const s of sources) { const gs = s.m.get(n.id); if (gs) polys.push(...topojson.merge(s.t, gs).coordinates); }
    if (!polys.length) continue;
    let best = null, bestArea = 0;
    const list = [];
    for (const poly of polys) {
      const p = { type: 'Polygon', coordinates: poly }, ar = geoPath.area(p);
      if (ar > bestArea) { bestArea = ar; best = p; }
      if (settings.flags && ar > 6) list.push({ area: ar, d: geoPath(p), bounds: geoPath.bounds(p) });
    }
    if (list.length) pieces.set(n.id, list);
    if (!best || bestArea < 4) continue;
    const [[x0, y0], [x1, y1]] = geoPath.bounds(best);
    const [cx, cy] = geoPath.centroid(best);
    const w = x1 - x0, h = y1 - y0;
    const size = Math.max(4, Math.min(48, w / Math.max(3, n.name.length * 0.62), h * 0.5));
    data.push({ id: n.id, name: n.name, x: cx, y: cy, size });
  }
  L.labels.selectAll('text').data(data, d => d.id).join('text')
    .attr('x', d => d.x).attr('y', d => d.y)
    .attr('font-size', d => d.size.toFixed(1))
    .attr('stroke-width', d => (d.size / 6).toFixed(2))
    .text(d => d.name);
  drawFlags(pieces);
  drawRef();
  drawReal();
}

// ---------------------------------------------------------------- sidebar rendering
function renderAll() {
  renderScenario(); renderTimeline(); renderNations();
  if (topo) { if (baseOf(sc()) !== curBase) switchBase(baseOf(sc())); else repaintAll(); }
  updateUndoButtons();
  save();
}
function renderScenario() {
  const s = sc(), ro = readOnly();
  $('scenarioSelect').innerHTML = (history ? `<option value="${HIST_ID}"${ro ? ' selected' : ''}>${esc(history.name)}</option>` : '') +
    state.scenarios.map(x => `<option value="${x.id}"${x.id === s.id ? ' selected' : ''}>${esc(x.name)}</option>`).join('');
  $('scenarioName').value = s.name;
  $('scenarioPod').value = s.pod || '';
  $('baseSelect').value = baseOf(s);
  $('baseSelect').disabled = ro;
  for (const id of ['scenarioName', 'scenarioPod', 'snapYear', 'snapLabel', 'snapNotes', 'neName', 'neNotes', 'neFlag'])
    $(id).readOnly = ro;
  for (const id of ['delScenario', 'addSnap', 'addNation', 'nationName', 'nationColor', 'neColor', 'neDelete', 'neFlagUpload'])
    $(id).disabled = ro;
  $('dupScenario').textContent = ro ? 'Branch' : 'Copy';
  renderHistoryList();
}
function renderTimeline() {
  const s = sc(), cur = snap();
  const slider = $('snapSlider');
  slider.max = s.snapshots.length - 1; slider.value = s.snap;
  slider.disabled = s.snapshots.length < 2;
  $('snapYear').value = cur.year;
  $('snapLabel').value = cur.label || '';
  $('snapNotes').value = cur.notes || '';
  $('delSnap').disabled = s.snapshots.length < 2 || readOnly();
  $('playBtn').disabled = s.snapshots.length < 2;
  const n = s.snapshots.length;
  const yr = y => (y < 1000 && y > 0 ? 'AD ' + y : y);
  const ticks = n > 1 && n <= 12
    ? s.snapshots.map((x, i) => `<span style="left:${(i / (n - 1)) * 100}%">${esc(x.year)}</span>`).join('')
    : n > 12 ? `<span style="left:0;transform:none">${esc(yr(s.snapshots[0].year))}</span><span style="left:50%">${esc(yr(cur.year))}</span><span style="left:100%;transform:translateX(-100%)">${esc(yr(s.snapshots[n - 1].year))}</span>`
    : `<span style="left:50%">1 snapshot</span>`;
  $('snapTicks').innerHTML = ticks;
}
// ---------------------------------------------------------------- population estimates
// Every unit carries "pop" (around 2019). For an earlier snapshot year it is scaled by its world
// region's growth since then (Maddison's regional series, data/population.json).
const snapYear = () => { const y = parseInt(snap().year, 10); return Number.isFinite(y) ? y : null; };
function popFactor(a3, year) {
  if (!popTable || year === null || year >= popTable.now) return 1;
  const r = popTable.regions[popTable.a3[a3]] || popTable.regions.oas;
  const ys = [...popTable.years, popTable.now], vs = [...r.pop, r.now];
  const y = Math.max(ys[0], year);
  let i = 0;
  while (i < ys.length - 2 && y > ys[i + 1]) i++;
  const t = (y - ys[i]) / (ys[i + 1] - ys[i]);
  return Math.exp(Math.log(vs[i]) + t * (Math.log(vs[i + 1]) - Math.log(vs[i]))) / r.now;
}
const popOf = (p, year) => (p.pop || 0) * popFactor(p.a3, year);
function nationPops() {
  const a = snap().assign, year = snapYear(), out = {}, fac = new Map();
  if (!provFeatures) return out;
  const add = p => {
    if (!p.pop) return;
    const o = ownerOf(p, a);
    if (!o) return;
    let f = fac.get(p.a3);
    if (f === undefined) { f = popFactor(p.a3, year); fac.set(p.a3, f); }
    out[o] = (out[o] || 0) + p.pop * f;
  };
  for (const f of provFeatures) if (!(curBase === 'world' && levelOf(f.properties.a3) > 2)) add(f.properties);
  for (const a3 in activeDetail()) { const l = detail[a3][levelOf(a3)]; if (levelOf(a3) > 2 && l) l.feats.forEach(f => add(f.properties)); }
  return out;
}
function fmtPop(n) {
  if (!n) return '0';
  if (n >= 1e9) return (n / 1e9).toFixed(n >= 1e10 ? 1 : 2) + 'B';
  if (n >= 1e6) return (n / 1e6).toFixed(n >= 1e8 ? 0 : 1) + 'M';
  if (n >= 1e3) return Math.round(n / 1e3) + 'K';
  return String(Math.round(n));
}
const popYearNote = () => {
  const y = snapYear();
  if (!popTable) return '';
  return y !== null && y < popTable.now ? `Population estimated for ${y < 1000 ? 'AD ' + Math.max(1, y) : y}` : 'Population around 2019';
};

function counts() {
  const c = {}; for (const v of Object.values(snap().assign)) if (v !== '-') c[v] = (c[v] || 0) + 1; return c;
}
function renderNations() {
  const s = sc(), c = counts(), sn = snap(), ro = readOnly();
  if (activeNation && !nationById(activeNation)) activeNation = null;
  // The built-in atlas has ~1000 nations over all eras: list only the ones on this map, biggest first.
  const pops = nationPops(), hasPop = !!popTable && Object.keys(pops).length > 0;
  const list = ro ? s.nations.filter(n => c[n.id]).sort((a, b) => (pops[b.id] || 0) - (pops[a.id] || 0) || c[b.id] - c[a.id]) : s.nations;
  const total = Object.values(pops).reduce((x, y) => x + y, 0);
  $('nationList').innerHTML = (ro ? `<div class="ro-note">${list.length} states on this map. Read-only: branch it to edit.</div>` : '') +
    (hasPop ? `<div class="pop-note" title="Rough estimate: province census figures, scaled back in time by world region (Maddison)">${popYearNote()} · ${fmtPop(total)} in all</div>` : '') +
    (list.length ? list.map(n => {
      const f = flagOf(n, sn);
      return `
    <div class="nation${n.id === activeNation ? ' active' : ''}" data-id="${n.id}">
      <span class="sw" style="background:${esc(n.color)}"></span>
      ${f ? `<img class="fl" src="${esc(flagHref(f))}" alt="" loading="lazy">` : ''}
      <span class="nm">${esc(n.name)}</span>
      <span class="cnt" title="${c[n.id] || 0} provinces painted${hasPop ? ' · about ' + Math.round(pops[n.id] || 0).toLocaleString() + ' people' : ''}">${hasPop ? fmtPop(pops[n.id]) : c[n.id] || 0}</span>
    </div>`;
    }).join('') : '<div class="empty">No nations yet. Add one below, then paint it onto the map.</div>');

  const n = activeNation && nationById(activeNation);
  $('nationEdit').hidden = !n;
  if (n) {
    if (document.activeElement !== $('neName')) $('neName').value = n.name;
    $('neColor').value = n.color;
    if (document.activeElement !== $('neNotes')) $('neNotes').value = n.notes || '';
    const f = flagOf(n, sn);
    if (document.activeElement !== $('neFlag')) $('neFlag').value = labelFromFlag(f);
    $('neFlagImg').hidden = !f;
    if (f) $('neFlagImg').src = flagHref(f);
    const inSnaps = s.snapshots.filter(x => Object.values(x.assign).includes(n.id)).length;
    $('neStats').textContent = `${c[n.id] || 0} provinces here${hasPop ? ` · about ${fmtPop(pops[n.id])} people` : ''} · in ${inSnaps}/${s.snapshots.length} snapshots`;
  }
  $('activeChip').innerHTML = ro ? 'Real-history map (read-only)' : tool === 'erase' ? 'Erasing'
    : n ? `Painting <span class="sw" style="background:${esc(n.color)}"></span> ${esc(n.name)}` : 'No nation selected';
}
function selectNation(id) { activeNation = id; if (tool === 'erase') setTool('brush'); renderNations(); }
function setTool(t) {
  tool = t;
  svg.classed('panning', t === 'pan' || spaceDown);
  document.querySelectorAll('.tool').forEach(b => b.classList.toggle('active', b.dataset.tool === t));
  if (lastPointer) updateBrushRing(lastPointer[0], lastPointer[1]);
  renderNations();
}

// ---------------------------------------------------------------- sidebar events
$('scenarioSelect').onchange = e => { if (playTimer) $('playBtn').click(); state.current = e.target.value; undoStack = []; redoStack = []; activeNation = null; renderAll(); };
$('newScenario').onclick = () => { const s = newScenario(); state.scenarios.push(s); state.current = s.id; renderAll(); $('scenarioName').select(); };
$('dupScenario').onclick = () => {
  if (readOnly()) return $('branchBtn').click(); const s = structuredClone(sc()); s.id = uid(); s.name += ' (copy)'; state.scenarios.push(s); state.current = s.id; renderAll(); };
$('delScenario').onclick = () => {
  if (roBlock()) return;
  if (!confirm(`Delete the scenario "${sc().name}"? This can't be undone (export it first if unsure).`)) return;
  state.scenarios = state.scenarios.filter(s => s.id !== state.current);
  if (!state.scenarios.length) state.scenarios.push(newScenario('My first timeline'));
  state.current = state.scenarios[0].id; undoStack = []; redoStack = []; renderAll();
};
$('scenarioName').oninput = e => { if (readOnly()) return; sc().name = e.target.value; const o = $('scenarioSelect').selectedOptions[0]; if (o) o.textContent = e.target.value; save(); };
$('scenarioPod').oninput = e => { if (readOnly()) return; sc().pod = e.target.value; save(); };
$('baseSelect').innerHTML = Object.entries(BASES).map(([k, b]) => `<option value="${k}">${esc(b.label)}</option>`).join('');
$('baseSelect').onchange = e => {
  if (roBlock()) { e.target.value = baseOf(sc()); return; }
  sc().base = e.target.value === 'world' ? undefined : e.target.value;
  undoStack = []; redoStack = [];
  renderAll();
  flash('Each base map keeps its own painting: switch back any time and it is still there.', 4000);
};

$('snapSlider').oninput = e => { sc().snap = +e.target.value; renderTimeline(); renderNations(); repaintAll(); renderHistoryList(); save(); };
$('snapYear').onchange = e => {
  if (roBlock()) return renderTimeline();
  const s = sc(), cur = snap(); cur.year = +e.target.value || 0;
  s.snapshots.sort((a, b) => a.year - b.year); s.snap = s.snapshots.indexOf(cur); renderTimeline(); save();
};
$('snapLabel').oninput = e => { if (readOnly()) return; snap().label = e.target.value; save(); };
$('snapNotes').oninput = e => { if (readOnly()) return; snap().notes = e.target.value; save(); };
$('addSnap').onclick = () => {
  if (roBlock()) return;
  const s = sc(), cur = snap();
  const ns = { id: uid(), year: (cur.year | 0) + 10, label: '', notes: '', assign: { ...cur.assign } };
  s.snapshots.push(ns); s.snapshots.sort((a, b) => a.year - b.year); s.snap = s.snapshots.indexOf(ns);
  renderAll(); $('snapLabel').focus();
};
$('delSnap').onclick = () => {
  if (roBlock()) return;
  const s = sc(); if (s.snapshots.length < 2) return;
  if (!confirm(`Delete the ${snap().year} snapshot?`)) return;
  s.snapshots.splice(s.snap, 1); s.snap = Math.max(0, s.snap - 1); renderAll();
};
let playTimer = null;
$('playBtn').onclick = () => {
  if (playTimer) { clearInterval(playTimer); playTimer = null; $('playBtn').textContent = '▶'; return; }
  const s = sc(); if (s.snap >= s.snapshots.length - 1) s.snap = 0;
  $('playBtn').textContent = '❚❚'; renderTimeline(); repaintAll();
  playTimer = setInterval(() => {
    const s = sc();
    if (s.snap >= s.snapshots.length - 1) { $('playBtn').click(); return; }
    s.snap++; renderTimeline(); renderNations(); repaintAll(); renderHistoryList();
  }, 1400);
};

function nextColor() {
  const used = new Set(sc().nations.map(n => n.color));
  return PALETTE.find(c => !used.has(c)) || '#' + Math.floor(Math.random() * 0xffffff).toString(16).padStart(6, '0');
}
$('addNation').onclick = () => {
  if (roBlock()) return;
  const name = $('nationName').value.trim();
  if (!name) { $('nationName').focus(); return; }
  const n = { id: uid(), name, color: $('nationColor').value, notes: '' };
  sc().nations.push(n);
  $('nationName').value = ''; $('nationColor').value = nextColor();
  selectNation(n.id); save();
};
$('nationName').onkeydown = e => { if (e.key === 'Enter') $('addNation').click(); };
$('nationList').onclick = e => { const row = e.target.closest('.nation'); if (row) selectNation(row.dataset.id); };
$('neName').oninput = e => { if (readOnly()) return; const n = nationById(activeNation); if (!n) return; n.name = e.target.value; renderNations(); updateDerived(); save(); };
$('neColor').oninput = e => { if (readOnly()) return; const n = nationById(activeNation); if (!n) return; n.color = e.target.value; renderNations(); repaintAll(); save(); };
$('neNotes').oninput = e => { if (readOnly()) return; const n = nationById(activeNation); if (n) { n.notes = e.target.value; save(); } };
function setNationFlag(f) {
  const n = nationById(activeNation); if (!n || roBlock()) return;
  n.flag = f;
  renderNations(); updateDerived(); save();
}
$('neFlag').onchange = e => {
  const v = e.target.value.trim();
  if (!v) return setNationFlag('');
  const f = flagFromLabel(v);
  if (f) setNationFlag(f); else { flash('No flag by that name. Pick one from the list, or upload an image.', 3000); renderNations(); }
};
$('neFlagUpload').onclick = () => { if (!roBlock()) $('neFlagFile').click(); };
$('neFlagFile').onchange = e => {
  const file = e.target.files[0]; e.target.value = '';
  if (!file) return;
  if (file.size > 300 * 1024) { flash('That image is over 300 KB. Use a smaller one so your browser storage does not fill up.', 4000); return; }
  const r = new FileReader();
  r.onload = () => setNationFlag(r.result);
  r.readAsDataURL(file);
};
$('neDelete').onclick = () => {
  if (roBlock()) return;
  const n = nationById(activeNation); if (!n) return;
  if (!confirm(`Delete ${n.name} from every snapshot of this scenario?`)) return;
  const s = sc(); s.nations = s.nations.filter(x => x.id !== n.id);
  s.snapshots.forEach(sn => { for (const k in sn.assign) if (sn.assign[k] === n.id) delete sn.assign[k]; });
  activeNation = null; undoStack = []; redoStack = []; renderAll();
};

document.querySelectorAll('.tool').forEach(b => b.onclick = () => setTool(b.dataset.tool));
$('undoBtn').onclick = () => undo(undoStack, redoStack, 0);
$('redoBtn').onclick = () => undo(redoStack, undoStack, 1);
$('resetView').onclick = () => svg.transition().duration(400).call(zoom.transform, d3.zoomIdentity);

$('brushSize').oninput = e => setBrushSize(+e.target.value);
setBrushSize(settings.brushSize);

$('projSelect').value = settings.projection;
$('projSelect').onchange = e => { settings.projection = e.target.value; saveSettings(); svg.call(zoom.transform, d3.zoomIdentity); if (topo) layout(); };
$('detailList').onchange = e => { const s = e.target.closest('select'); if (s) setLevel(s.dataset.a3, +s.value); };
[['optFlags', 'flags'], ['optReal', 'real'], ['optRef', 'ref'], ['optLabels', 'labels'], ['optProv', 'prov'], ['optCountries', 'countries'], ['optNationBorders', 'natb'], ['optGrat', 'grat']].forEach(([el, key]) => {
  $(el).checked = settings[key];
  $(el).onchange = e => {
    settings[key] = e.target.checked; saveSettings(); applyLayerVisibility();
    if (key === 'flags') updateDerived();
    if (key === 'real' && settings.real && !realKeyNow()) flash('No real borders for this map. They exist for the built-in history maps from AD 1 to 1962.', 4000);
    if (key === 'ref' && settings.ref && !snap().ref) flash('No true-border overlay for this map. It exists for real-history maps taken straight from the source data, and scenarios branched from them.', 4000);
  };
});

// keyboard
const typing = () => /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
window.addEventListener('keydown', e => {
  if (typing()) { if (e.key === 'Escape') document.activeElement.blur(); return; }
  const k = e.key.toLowerCase();
  if ((e.ctrlKey || e.metaKey) && k === 'z') { e.preventDefault(); e.shiftKey ? $('redoBtn').click() : $('undoBtn').click(); return; }
  if ((e.ctrlKey || e.metaKey) && k === 'y') { e.preventDefault(); $('redoBtn').click(); return; }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.code === 'Space') { e.preventDefault(); if (!spaceDown) { spaceDown = true; svg.classed('panning', true); $('brushRing').hidden = true; } return; }
  const map = { b: 'brush', h: 'pan', d: 'district', s: 'state', c: 'country', n: 'continent', e: 'erase', i: 'pick' };
  if (map[k]) setTool(map[k]);
  if (k === '[') setBrushSize(settings.brushSize <= 8 ? 1 : settings.brushSize - 8);
  if (k === ']') setBrushSize(settings.brushSize === 1 ? 10 : settings.brushSize + 8);
  if (k === '0') $('resetView').click();
});
window.addEventListener('keyup', e => { if (e.code === 'Space') { spaceDown = false; svg.classed('panning', tool === 'pan'); if (lastPointer) updateBrushRing(lastPointer[0], lastPointer[1]); } });

// ---------------------------------------------------------------- import / export
function download(blob, name) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const fileBase = () => `${sc().name}-${snap().year}`.replace(/[^\w-]+/g, '-').replace(/-+/g, '-').toLowerCase();

$('exportBtn').onclick = () => {
  const data = { format: 'alt-history-atlas', version: 2, scenario: sc() };
  download(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }), sc().name.replace(/[^\w-]+/g, '-').toLowerCase() + '.json');
};
$('importBtn').onclick = () => $('importFile').click();
$('importFile').onchange = async e => {
  const file = e.target.files[0]; e.target.value = '';
  if (!file) return;
  try {
    const raw = JSON.parse(await file.text());
    const s = raw.scenario || raw;
    if (!Array.isArray(s.nations) || !Array.isArray(s.snapshots) || !s.snapshots.length) throw new Error('This is not an Alt History Atlas scenario file.');
    s.id = uid(); s.snap = 0; s.name = s.name || file.name.replace(/\.json$/i, '');
    s.snapshots.forEach(x => { x.id = x.id || uid(); x.assign = x.assign || {}; });
    state.scenarios.push(s); state.current = s.id; undoStack = []; redoStack = [];
    renderAll(); flash(`Imported "${s.name}"`, 2500);
  } catch (err) { alert('Import failed: ' + err.message); }
};

// Flag images must be embedded as data URLs, or they vanish when the SVG is drawn into a PNG.
const dataUrlCache = new Map();
async function toDataUrl(href) {
  if (href.startsWith('data:')) return href;
  if (!dataUrlCache.has(href)) {
    dataUrlCache.set(href, fetch(href).then(r => r.blob()).then(b => new Promise(res => {
      const fr = new FileReader(); fr.onload = () => res(fr.result); fr.readAsDataURL(b);
    })).catch(() => href));
  }
  return dataUrlCache.get(href);
}
async function exportSvgString() {
  const clone = svg.node().cloneNode(true);
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  clone.setAttribute('width', W); clone.setAttribute('height', H);
  clone.querySelector('g.root').removeAttribute('transform');
  for (const img of clone.querySelectorAll('image')) img.setAttribute('href', await toDataUrl(img.getAttribute('href')));
  // title block
  const cur = snap();
  const t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
  t.setAttribute('x', 24); t.setAttribute('y', H - 24);
  t.setAttribute('style', "font:bold 28px Georgia,serif;fill:#111;stroke:#fff;stroke-width:5px;paint-order:stroke");
  t.textContent = `${readOnly() ? 'The world' : sc().name} — ${cur.year}${cur.label ? ', ' + cur.label : ''}`;
  clone.appendChild(t);
  return new XMLSerializer().serializeToString(clone);
}
$('svgBtn').onclick = async () => {
  flash('Preparing SVG…', 0);
  download(new Blob([await exportSvgString()], { type: 'image/svg+xml' }), fileBase() + '.svg');
  flash('SVG saved', 2000);
};
$('pngBtn').onclick = $('shareMap').onclick = async event => {
  const share = event.currentTarget.id === 'shareMap';
  flash('Rendering PNG…', 0);
  const scale = 2;
  const img = new Image();
  const url = URL.createObjectURL(new Blob([await exportSvgString()], { type: 'image/svg+xml' }));
  img.onload = () => {
    const c = document.createElement('canvas'); c.width = W * scale; c.height = H * scale;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#10132a'; ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(img, 0, 0, c.width, c.height);
    URL.revokeObjectURL(url);
    c.toBlob(async b => {
      if (!b) return flash('Map rendering failed', 3000);
      const file = new File([b], fileBase() + '.png', {type:'image/png'});
      try {
        if (share && navigator.canShare?.({files:[file]})) {
          await navigator.share({title:'Alt History Atlas', files:[file]});
          return flash('Map shared', 2000);
        }
      } catch (e) { if (e.name === 'AbortError') return flash('Share canceled', 2000); }
      download(b, file.name);
      flash(share ? 'PNG saved for sharing' : 'PNG saved', 2500);
    }, 'image/png');
  };
  img.onerror = () => flash('PNG export failed. Try Export SVG instead.', 4000);
  img.src = url;
};

// ---------------------------------------------------------------- status
let flashTimer;
function flash(msg, ms) {
  const el = $('status'); el.textContent = msg; el.classList.remove('hide');
  clearTimeout(flashTimer);
  if (ms) flashTimer = setTimeout(() => el.classList.add('hide'), ms);
}

$('nationColor').value = nextColor();
renderAll();
if (incoming) save();
loadData();
