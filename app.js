// Alt History Atlas - static, no build step.
const GEO_URL = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson';
const STORE = 'altHistoryAtlas.v1';
const NO_OWNER = '#d9d9d9';
const uid = () => Math.random().toString(36).slice(2, 9);
const $ = id => document.getElementById(id);

let state = load() || { current: null, scenarios: [] };
let activeNation = null;   // nation id, or '__erase__'
let shiftDown = false;
let layerByKey = {};
let geoLayer = null;

function newScenario(name = 'New scenario') {
  return {
    id: uid(), name, pod: '',
    nations: [],
    snapshots: [{ year: 2000, label: 'Present', assign: {} }],
    snap: 0
  };
}
function load() { try { return JSON.parse(localStorage.getItem(STORE)); } catch { return null; } }
function save() { localStorage.setItem(STORE, JSON.stringify(state)); }

if (!state.scenarios.length) { const s = newScenario('My first timeline'); state.scenarios.push(s); state.current = s.id; }
const sc = () => state.scenarios.find(s => s.id === state.current) || state.scenarios[0];
const snap = () => sc().snapshots[sc().snap];
const nationById = id => sc().nations.find(n => n.id === id);

// ---------- Map ----------
const map = L.map('map', { worldCopyJump: true, minZoom: 2, zoomControl: true }).setView([25, 10], 2);
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}{r}.png',
  { attribution: '© OpenStreetMap © CARTO | borders: Natural Earth', maxZoom: 8 }).addTo(map);

const keyOf = f => f.properties.ADM0_A3 || f.properties.ISO_A3 || f.properties.NAME;

function styleFor(feature) {
  const owner = nationById(snap().assign[keyOf(feature)]);
  return { color: '#555', weight: 0.6, fillColor: owner ? owner.color : NO_OWNER, fillOpacity: owner ? 0.8 : 0.15 };
}

function paint(key) {
  if (!activeNation) { $('status').textContent = 'Pick or create a nation first.'; return; }
  const a = snap().assign;
  if (activeNation === '__erase__') delete a[key]; else a[key] = activeNation;
  geoLayer.resetStyle(layerByKey[key]);
  save(); renderNations();
}

fetch(GEO_URL).then(r => r.json()).then(data => {
  geoLayer = L.geoJSON(data, {
    style: styleFor,
    onEachFeature: (f, layer) => {
      const key = keyOf(f);
      layerByKey[key] = layer;
      layer.bindTooltip(() => {
        const o = nationById(snap().assign[key]);
        return f.properties.NAME + (o ? ` — ${o.name}` : '');
      }, { sticky: true });
      layer.on('click', () => paint(key));
      layer.on('mouseover', () => { if (shiftDown) paint(key); });
    }
  }).addTo(map);
  $('status').textContent = `${data.features.length} regions loaded.`;
  renderAll();
}).catch(e => { $('status').textContent = 'Could not load borders: ' + e.message; });

addEventListener('keydown', e => { if (e.key === 'Shift') shiftDown = true; });
addEventListener('keyup', e => { if (e.key === 'Shift') shiftDown = false; });

// ---------- UI ----------
function renderScenarios() {
  const sel = $('scenarioSelect');
  sel.innerHTML = state.scenarios.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join('');
  sel.value = sc().id;
  $('scenarioName').value = sc().name;
  $('scenarioPod').value = sc().pod;
}
function renderSnaps() {
  const s = sc(), sl = $('snapSlider');
  // keep snapshots in chronological order
  const curr = s.snapshots[s.snap];
  s.snapshots.sort((a, b) => a.year - b.year);
  s.snap = s.snapshots.indexOf(curr);
  sl.max = s.snapshots.length - 1; sl.value = s.snap;
  $('snapYear').value = curr.year; $('snapLabel').value = curr.label;
  $('snapInfo').textContent = `Snapshot ${s.snap + 1}/${s.snapshots.length}: ` +
    s.snapshots.map(x => x.year).join(' → ');
}
function renderNations() {
  const s = sc(), counts = {};
  Object.values(snap().assign).forEach(id => counts[id] = (counts[id] || 0) + 1);
  const el = $('nationList');
  el.innerHTML = s.nations.map(n => `
    <div class="nation ${activeNation === n.id ? 'active' : ''}" data-id="${n.id}">
      <span class="sw" style="background:${n.color}"></span>
      <span class="nm">${esc(n.name)}</span>
      <span class="cnt">${counts[n.id] || 0}</span>
      <button data-act="rename" title="Rename">✎</button>
      <button data-act="del" title="Delete">✕</button>
    </div>`).join('') +
    `<div class="nation ${activeNation === '__erase__' ? 'active' : ''}" data-id="__erase__">
       <span class="sw" style="background:#fff"></span><span class="nm">Eraser</span></div>`;
}
function renderAll() {
  renderScenarios(); renderSnaps(); renderNations();
  if (geoLayer) geoLayer.setStyle(styleFor);
  save();
}
const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

$('scenarioSelect').onchange = e => { state.current = e.target.value; activeNation = null; renderAll(); };
$('newScenario').onclick = () => {
  const name = prompt('Scenario name?', 'New scenario'); if (!name) return;
  const s = newScenario(name); state.scenarios.push(s); state.current = s.id; activeNation = null; renderAll();
};
$('delScenario').onclick = () => {
  if (state.scenarios.length < 2) return alert('Keep at least one scenario.');
  if (!confirm(`Delete "${sc().name}"?`)) return;
  state.scenarios = state.scenarios.filter(s => s.id !== sc().id);
  state.current = state.scenarios[0].id; renderAll();
};
$('scenarioName').oninput = e => { sc().name = e.target.value; save(); const o = $('scenarioSelect').selectedOptions[0]; if (o) o.textContent = e.target.value; };
$('scenarioPod').oninput = e => { sc().pod = e.target.value; save(); };

$('snapSlider').oninput = e => { sc().snap = +e.target.value; renderAll(); };
$('snapYear').onchange = e => { snap().year = +e.target.value; renderAll(); };
$('snapLabel').oninput = e => { snap().label = e.target.value; save(); };
$('addSnap').onclick = () => {
  const s = sc(), cur = snap();
  const ns = { year: cur.year + 10, label: 'New snapshot', assign: { ...cur.assign } };
  s.snapshots.push(ns); s.snapshots.sort((a, b) => a.year - b.year); s.snap = s.snapshots.indexOf(ns); renderAll();
};
$('delSnap').onclick = () => {
  const s = sc(); if (s.snapshots.length < 2) return alert('Keep at least one snapshot.');
  s.snapshots.splice(s.snap, 1); s.snap = Math.max(0, s.snap - 1); renderAll();
};

$('addNation').onclick = () => {
  const name = $('nationName').value.trim(); if (!name) return;
  const n = { id: uid(), name, color: $('nationColor').value };
  sc().nations.push(n); activeNation = n.id; $('nationName').value = '';
  // pick a fresh random colour for the next one
  $('nationColor').value = '#' + Math.floor(Math.random() * 0xffffff).toString(16).padStart(6, '0');
  renderNations(); save();
};
$('nationName').onkeydown = e => { if (e.key === 'Enter') $('addNation').click(); };
$('nationList').onclick = e => {
  const row = e.target.closest('.nation'); if (!row) return;
  const id = row.dataset.id, act = e.target.dataset.act;
  if (act === 'del') {
    if (!confirm('Delete this nation from every snapshot?')) return;
    const s = sc(); s.nations = s.nations.filter(n => n.id !== id);
    s.snapshots.forEach(sn => { for (const k in sn.assign) if (sn.assign[k] === id) delete sn.assign[k]; });
    if (activeNation === id) activeNation = null; renderAll();
  } else if (act === 'rename') {
    const n = nationById(id), name = prompt('Rename nation', n.name); if (name) { n.name = name; renderAll(); }
  } else { activeNation = id; renderNations(); }
};
$('nationList').ondblclick = e => {
  const row = e.target.closest('.nation'); if (!row || row.dataset.id === '__erase__') return;
  const n = nationById(row.dataset.id);
  const inp = document.createElement('input'); inp.type = 'color'; inp.value = n.color;
  inp.oninput = () => { n.color = inp.value; renderAll(); };
  inp.click();
};

// ---------- Import / export ----------
$('exportBtn').onclick = () => {
  const blob = new Blob([JSON.stringify(sc(), null, 2)], { type: 'application/json' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob);
  a.download = sc().name.replace(/\W+/g, '-').toLowerCase() + '.json'; a.click();
};
$('importBtn').onclick = () => $('importFile').click();
$('importFile').onchange = async e => {
  try {
    const s = JSON.parse(await e.target.files[0].text());
    if (!s.nations || !s.snapshots) throw new Error('Not a scenario file');
    s.id = uid(); s.snap = 0; state.scenarios.push(s); state.current = s.id; renderAll();
  } catch (err) { alert('Import failed: ' + err.message); }
  e.target.value = '';
};
$('pngBtn').onclick = () => alert('Tip: double-click a nation in the list to change its colour. Use your OS screenshot tool (Win+Shift+S) to capture the map.');
$('pngBtn').textContent = 'Help';

renderAll();
