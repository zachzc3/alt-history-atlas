"""Build the optional admin-level detail layers in data/admin/ (levels 3 and 4).

Level 0 = continent, 1 = country, 2 = state/province (data/provinces.topo.json),
3 = district (counties etc.), 4 = sub-district. Levels 3/4 are built per country from
geoBoundaries (gbOpen, CC BY 4.0) and linked to their parent unit. Very fine layers
(thousands of tiny municipalities) are merged into larger units inside each parent.

Usage:
  python tools/fetch_admin.py              # download sources to tools/cache/
  python tools/build_admin.py [ISO ...]    # build everything (or just the listed countries)
"""
import json, os, sys
import shapely
import topojson as tp
from shapely.geometry import shape, mapping, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
DATA = os.path.join(HERE, '..', 'data')
OUT = os.path.join(DATA, 'admin')
os.makedirs(OUT, exist_ok=True)

GRID = 1e-5   # coordinate snapping so neighbouring units share identical vertices
EPS = 0.002   # degrees; "touching" tolerance

# country -> list of (our level, geoBoundaries level, label, unit cap)
CFG = {
    'USA': [(3, 'ADM2', 'Counties', 3300)],
    'CAN': [(3, 'ADM3', 'Subdivisions', 1500)],
    'FRA': [(3, 'ADM3', 'Arrondissements', 400), (4, 'ADM4', 'Cantons', 2100)],
    'DEU': [(3, 'ADM3', 'Districts', 450)],
    'IND': [(3, 'ADM2', 'Districts', 800), (4, 'ADM3', 'Sub-districts', 2500)],
    'BRA': [(3, 'ADM2', 'Municipalities', 1500)],
    'MEX': [(3, 'ADM2', 'Municipalities', 2000)],
    'RUS': [(3, 'ADM2', 'Districts', 2000)],
    'CHN': [(3, 'ADM2', 'Counties', 2000)],
    'AUS': [(3, 'ADM2', 'Local govt areas', 600)],
    'ITA': [(3, 'ADM4', 'Comuni', 1500)],
    'ESP': [(3, 'ADM3', 'Municipalities', 1500)],
    'JPN': [(3, 'ADM2', 'Municipalities', 1600)],
    'IDN': [(3, 'ADM2', 'Regencies', 600)],
    'IRL': [(3, 'ADM2', 'Districts', 800)],
    'PRT': [(3, 'ADM2', 'Municipalities', 800)],
    'NLD': [(3, 'ADM2', 'Municipalities', 800)],
    'BEL': [(3, 'ADM3', 'Arrondissements', 800)],
    'CHE': [(3, 'ADM2', 'Districts', 800)],
    'AUT': [(3, 'ADM2', 'Districts', 800)],
    'POL': [(3, 'ADM2', 'Counties', 800)],
    'CZE': [(3, 'ADM2', 'Districts', 800)],
    'SVK': [(3, 'ADM2', 'Districts', 800)],
    'HUN': [(3, 'ADM2', 'Districts', 800)],
    'ROU': [(3, 'ADM2', 'Communes', 700)],
    'BGR': [(3, 'ADM2', 'Municipalities', 800)],
    'GRC': [(3, 'ADM3', 'Municipalities', 800)],
    'SRB': [(3, 'ADM2', 'Municipalities', 800)],
    'HRV': [(3, 'ADM2', 'Municipalities', 800)],
    'BIH': [(3, 'ADM3', 'Municipalities', 800)],
    'UKR': [(3, 'ADM2', 'Raions', 800)],
    'BLR': [(3, 'ADM2', 'Raions', 800)],
    'LTU': [(3, 'ADM2', 'Municipalities', 800)],
    'LVA': [(3, 'ADM2', 'Parishes', 800)],
    'EST': [(3, 'ADM2', 'Municipalities', 800)],
    'SWE': [(3, 'ADM2', 'Municipalities', 800)],
    'NOR': [(3, 'ADM2', 'Municipalities', 800)],
    'FIN': [(3, 'ADM2', 'Sub-regions', 800)],
    'DNK': [(3, 'ADM2', 'Municipalities', 800)],
    'TUR': [(3, 'ADM2', 'Districts', 900)],
    'IRN': [(3, 'ADM2', 'Counties', 800)],
    'IRQ': [(3, 'ADM2', 'Districts', 800)],
    'SYR': [(3, 'ADM2', 'Districts', 800)],
    'SAU': [(3, 'ADM2', 'Governorates', 800)],
    'EGY': [(3, 'ADM2', 'Districts', 800)],
    'MAR': [(3, 'ADM2', 'Provinces', 800)],
    'DZA': [(3, 'ADM3', 'Communes', 700)],
    'NGA': [(3, 'ADM2', 'Local govt areas', 800)],
    'ETH': [(3, 'ADM3', 'Woredas', 800)],
    'KEN': [(3, 'ADM2', 'Constituencies', 800)],
    'TZA': [(3, 'ADM2', 'Districts', 800)],
    'ZAF': [(3, 'ADM3', 'Municipalities', 800)],
    'COD': [(3, 'ADM2', 'Territories', 800)],
    'AGO': [(3, 'ADM2', 'Municipalities', 800)],
    'PAK': [(3, 'ADM3', 'Tehsils', 800)],
    'BGD': [(3, 'ADM3', 'Upazilas', 800)],
    'AFG': [(3, 'ADM2', 'Districts', 800)],
    'VNM': [(3, 'ADM2', 'Districts', 800)],
    'THA': [(3, 'ADM2', 'Districts', 900)],
    'PHL': [(3, 'ADM3', 'Municipalities', 900)],
    'KOR': [(3, 'ADM2', 'Districts', 800)],
    'MMR': [(3, 'ADM3', 'Townships', 800)],
    'MYS': [(3, 'ADM2', 'Districts', 800)],
    'KAZ': [(3, 'ADM2', 'Districts', 800)],
    'UZB': [(3, 'ADM2', 'Districts', 800)],
    'MNG': [(3, 'ADM2', 'Sums', 800)],
    'ARG': [(3, 'ADM2', 'Departments', 800)],
    'COL': [(3, 'ADM2', 'Municipalities', 900)],
    'PER': [(3, 'ADM2', 'Provinces', 800)],
    'CHL': [(3, 'ADM3', 'Communes', 800)],
    'VEN': [(3, 'ADM2', 'Municipalities', 800)],
    'BOL': [(3, 'ADM3', 'Municipalities', 800)],
    'ECU': [(3, 'ADM2', 'Cantons', 800)],
    'NZL': [(3, 'ADM2', 'Districts', 800)],
    'SDN': [(3, 'ADM2', 'Localities', 800)],
    'GBR': [(3, 'WARDS', 'Wards', 1500)],   # ONS wards, merged within each county (see fetch_admin.py)
    # Dec 2026: 74 more countries
    'GHA': [(3, 'ADM2', 'Districts', 800)],
    'MOZ': [(3, 'ADM3', 'Districts', 800)],
    'YEM': [(3, 'ADM2', 'Districts', 800)],
    'NPL': [(3, 'ADM3', 'Local units', 800)],
    'MDG': [(3, 'ADM2', 'Districts', 800)],
    'CMR': [(3, 'ADM3', 'Districts', 800)],
    'CIV': [(3, 'ADM3', 'Departments', 800)],
    'PRK': [(3, 'ADM2', 'Districts', 800)],
    'TWN': [(3, 'ADM2', 'Townships', 800)],
    'NER': [(3, 'ADM3', 'Communes', 800)],
    'LKA': [(3, 'ADM3', 'Divisions', 800)],
    'BFA': [(3, 'ADM3', 'Districts', 800)],
    'MLI': [(3, 'ADM3', 'Communes', 800)],
    'MWI': [(3, 'ADM3', 'Traditional authorities', 800)],
    'ZMB': [(3, 'ADM2', 'Districts', 800)],
    'GTM': [(3, 'ADM2', 'Municipalities', 800)],
    'KHM': [(3, 'ADM2', 'Districts', 800)],
    'SEN': [(3, 'ADM3', 'Arrondissements', 800)],
    'TCD': [(3, 'ADM2', 'Departments', 800)],
    'ZWE': [(3, 'ADM2', 'Districts', 800)],
    'GIN': [(3, 'ADM3', 'Sub-prefectures', 800)],
    'RWA': [(3, 'ADM3', 'Districts', 800)],
    'BEN': [(3, 'ADM3', 'Districts', 800)],
    'TUN': [(3, 'ADM2', 'Districts', 800)],
    'BDI': [(3, 'ADM2', 'Districts', 800)],
    'CUB': [(3, 'ADM2', 'Districts', 800)],
    'HTI': [(3, 'ADM3', 'Communes', 800)],
    'SDS': [(3, 'ADM2', 'Counties', 800)],
    'DOM': [(3, 'ADM2', 'Municipalities', 800)],
    'SOM': [(3, 'ADM2', 'Districts', 800)],
    'JOR': [(3, 'ADM2', 'Nahias', 800)],
    'HND': [(3, 'ADM2', 'Municipalities', 800)],
    'TJK': [(3, 'ADM2', 'Districts', 800)],
    'ISR': [(3, 'ADM2', 'Subdistricts', 800)],
    'PNG': [(3, 'ADM3', 'Districts', 800)],
    'TGO': [(3, 'ADM2', 'Prefectures', 800)],
    'SLE': [(3, 'ADM3', 'Chiefdoms', 800)],
    'LAO': [(3, 'ADM2', 'Districts', 800)],
    'PRY': [(3, 'ADM2', 'Districts', 800)],
    'LBN': [(3, 'ADM2', 'Districts', 800)],
    'NIC': [(3, 'ADM2', 'Districts', 800)],
    'KGZ': [(3, 'ADM2', 'Raions', 800)],
    'SLV': [(3, 'ADM2', 'Municipalities', 800)],
    'ERI': [(3, 'ADM2', 'Districts', 800)],
    'TKM': [(3, 'ADM2', 'Districts', 800)],
    'COG': [(3, 'ADM2', 'Districts', 800)],
    'CRI': [(3, 'ADM3', 'Districts', 800)],
    'OMN': [(3, 'ADM2', 'Wilayats', 800)],
    'LBR': [(3, 'ADM2', 'Districts', 800)],
    'CAF': [(3, 'ADM3', 'Municipalities', 800)],
    'MRT': [(3, 'ADM2', 'Districts', 800)],
    'PAN': [(3, 'ADM3', 'Districts', 800)],
    'KWT': [(3, 'ADM2', 'Areas', 800)],
    'GEO': [(3, 'ADM2', 'Municipalities', 800)],
    'URY': [(3, 'ADM2', 'Municipalities', 800)],
    'ARM': [(3, 'ADM2', 'Districts', 800)],
    'JAM': [(3, 'ADM3', 'Districts', 800)],
    'ALB': [(3, 'ADM3', 'Districts', 800)],
    'QAT': [(3, 'ADM2', 'Districts', 800)],
    'NAM': [(3, 'ADM2', 'Districts', 800)],
    'GMB': [(3, 'ADM3', 'Districts', 800)],
    'GAB': [(3, 'ADM2', 'Departments', 800)],
    'LSO': [(3, 'ADM2', 'Constituencies', 800)],
    'GNB': [(3, 'ADM2', 'Districts', 800)],
    'GNQ': [(3, 'ADM2', 'Districts', 800)],
    'TLS': [(3, 'ADM2', 'Administrative posts', 800)],
    'CYP': [(3, 'ADM2', 'Districts', 800)],
    'SWZ': [(3, 'ADM2', 'Districts', 800)],
    'GUY': [(3, 'ADM2', 'Districts', 800)],
    'BTN': [(3, 'ADM2', 'Gewogs', 800)],
    'SLB': [(3, 'ADM3', 'Districts', 800)],
    'LUX': [(3, 'ADM3', 'Districts', 800)],
    'SUR': [(3, 'ADM2', 'Resorts', 800)],
    'BRN': [(3, 'ADM2', 'Mukims', 800)],
}


# ---------------------------------------------------------------- read province topology
def decode_provinces(path):
    t = json.load(open(path, encoding='utf-8'))
    sc, tr = t['transform']['scale'], t['transform']['translate']
    arcs = []
    for arc in t['arcs']:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx; y += dy
            pts.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
        arcs.append(pts)

    def ring(idxs):
        pts = []
        for i in idxs:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            pts.extend(a if not pts else a[1:])
        return pts

    out = []
    for g in t['objects']['provinces']['geometries']:
        if g['type'] == 'Polygon':
            polys = [g['arcs']]
        elif g['type'] == 'MultiPolygon':
            polys = g['arcs']
        else:
            continue
        parts = []
        for rings in polys:
            try:
                parts.append(Polygon(ring(rings[0]), [ring(r) for r in rings[1:]]).buffer(0))
            except Exception:
                pass
        geom = unary_union(parts)
        if not geom.is_empty:
            out.append({'props': g['properties'], 'geom': geom})
    return out


# ---------------------------------------------------------------- helpers
def fix_name(s):
    s = (s or '').replace('\u200e', '').replace('\u200f', '').strip()
    if 'Ã' in s or 'Â' in s:
        try:
            s = s.encode('latin-1').decode('utf-8')
        except Exception:
            pass
    return s or '(unnamed)'


def clean(g, min_hole=2e-4, min_part=1e-6):
    """Drop degenerate holes / specks that confuse spherical winding in the browser."""
    g = shapely.make_valid(g)
    polys = []
    stack = [g]
    while stack:
        x = stack.pop()
        if x.geom_type == 'Polygon':
            polys.append(x)
        elif hasattr(x, 'geoms'):
            stack.extend(x.geoms)
    if not polys:
        return g
    biggest = max(p.area for p in polys)
    out = []
    for p in polys:
        if p.area < min_part and p.area < biggest:
            continue
        holes = [h for h in p.interiors if Polygon(h).area >= min_hole]
        out.append(Polygon(p.exterior, holes))
    return out[0] if len(out) == 1 else shapely.MultiPolygon(out)


def load_gb(iso, lvl):
    data = json.load(open(os.path.join(CACHE, f'{iso}_{lvl}.geojson'), encoding='utf-8'))
    units = []
    for f in data['features']:
        if not f.get('geometry'):
            continue
        g = shape(f['geometry']).buffer(0)
        g = shapely.make_valid(shapely.set_precision(g, GRID))
        if g.is_empty:
            continue
        name = fix_name(f['properties'].get('shapeName'))
        units.append({'geom': g, 'name': name, 'count': 1, 'best': g.area})
    return units


def assign_parents(units, parents, max_dist=0.5):
    """parents: list of {id, geom}. Sets u['p'] to the id of the parent containing the unit."""
    tree = STRtree([p['geom'] for p in parents])
    kept = []
    for u in units:
        pt = u['geom'].representative_point()
        hit = [i for i in tree.query(pt) if parents[i]['geom'].contains(pt)]
        if hit:
            u['pi'] = hit[0]
        else:
            i = tree.nearest(pt)
            if i is None or parents[i]['geom'].distance(pt) > max_dist:
                continue
            u['pi'] = int(i)
        kept.append(u)
    return kept


def merge_group(units, target):
    """Merge the smallest unit into the neighbour sharing the longest border until len <= target."""
    units = list(units)
    while len(units) > target:
        k = min(range(len(units)), key=lambda i: units[i]['geom'].area)
        u = units.pop(k)
        ub = u['geom'].bounds
        best, best_len, near, near_d = None, 0, None, 1e9
        for v in units:
            vb = v['geom'].bounds
            if vb[0] > ub[2] + EPS or vb[2] < ub[0] - EPS or vb[1] > ub[3] + EPS or vb[3] < ub[1] - EPS:
                d = None
            else:
                d = u['geom'].distance(v['geom'])
            if d is None:
                if best is None:
                    dd = ((vb[0] + vb[2]) / 2 - (ub[0] + ub[2]) / 2) ** 2 + ((vb[1] + vb[3]) / 2 - (ub[1] + ub[3]) / 2) ** 2
                    if dd < near_d:
                        near, near_d = v, dd + 1e3
                continue
            if d <= EPS:
                try:
                    ln = u['geom'].boundary.intersection(v['geom'].buffer(EPS)).length
                except Exception:
                    ln = 1e-9
                if ln > best_len:
                    best, best_len = v, ln
            elif best is None and d < near_d:
                near, near_d = v, d
        v = best or near
        if v is None:
            units.append(u)
            break
        v['geom'] = shapely.make_valid(shapely.set_precision(
            shapely.make_valid(v['geom']).union(shapely.make_valid(u['geom'])), GRID))
        if u['best'] > v['best']:
            v['name'], v['best'] = u['name'], u['best']
        v['count'] += u['count']
    return units


def singular(label):
    return label[:-3] + 'y' if label.endswith('ies') else label[:-1] if label.endswith('s') else label


def finalize_names(units):
    for u in units:
        u['label'] = u['name'] if u['count'] == 1 else f"{u['name']} +{u['count'] - 1}"


def tol_for(geoms):
    minx = min(g.bounds[0] for g in geoms); maxx = max(g.bounds[2] for g in geoms)
    miny = min(g.bounds[1] for g in geoms); maxy = max(g.bounds[3] for g in geoms)
    diag = ((maxx - minx) ** 2 + (maxy - miny) ** 2) ** 0.5
    return max(0.004, min(0.03, diag / 700))


def build_country(iso, provs_by_a3, report):
    provs = provs_by_a3.get(iso)
    if not provs:
        print(iso, 'no provinces found, skipped')
        return
    country_name = provs[0]['props'].get('c', iso)
    pname = {p['props']['id']: p['props'].get('n', '') for p in provs}
    parents = [{'id': p['props']['id'], 'geom': p['geom']} for p in provs]
    levels_done = []
    prev = None  # previous built level: list of final units with id/geom
    for (lvl, gb, label, cap) in CFG[iso]:
        src = load_gb(iso, gb)
        if lvl == 3:
            par = parents
        else:
            par = [{'id': u['id'], 'geom': u['geom'], 'p': u['p']} for u in prev]
        src = assign_parents(src, par)
        groups = {}
        for u in src:
            groups.setdefault(par[u['pi']]['id'], []).append(u)
        total = len(src)
        factor = min(1.0, cap / max(1, total))
        final = []
        for pid, us in groups.items():
            target = max(1, int(round(len(us) * factor))) if factor < 1 else len(us)
            for m in merge_group(us, target):
                m['parent'] = pid
                final.append(m)
        finalize_names(final)
        for u in final:
            u['geom'] = clean(u['geom'])
        final.sort(key=lambda u: (u['parent'], u['label']))
        feats = []
        for i, u in enumerate(final):
            uid = f'{iso}-{lvl}-{i:04d}'
            u['id'] = uid
            if lvl == 3:
                u['p'] = u['parent']
                pn = pname.get(u['p'], '')
                props = {'id': uid, 'n': u['label'], 'p': u['p'], 'a3': iso, 't': singular(label),
                         'c': f'{pn}, {country_name}'}
            else:
                pu = next(x for x in prev if x['id'] == u['parent'])
                u['p'] = pu['p']
                pn = pname.get(u['p'], '')
                props = {'id': uid, 'n': u['label'], 'p': u['p'], 'p3': u['parent'], 'a3': iso,
                         't': singular(label), 'c': f"{pu['label']}, {pn}, {country_name}"}
            feats.append({'type': 'Feature', 'properties': props, 'geometry': mapping(u['geom'])})
        tol = tol_for([u['geom'] for u in final])
        topo = tp.Topology({'type': 'FeatureCollection', 'features': feats}, object_name='u',
                           prequantize=True, toposimplify=tol)
        path = os.path.join(OUT, f'{iso}-{lvl}.topo.json')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(topo.to_json())
        kb = os.path.getsize(path) // 1024
        print(f'{iso} L{lvl} {label}: {total} source -> {len(final)} units, tol {tol:.4f}, {kb} KB', flush=True)
        report.setdefault(iso, {'name': country_name, 'levels': []})['levels'].append(
            {'level': lvl, 'label': label, 'file': f'{iso}-{lvl}.topo.json', 'count': len(final)})
        prev = final


def build_continents():
    src = os.path.join(CACHE, 'ne_50m_admin_0_countries.geojson')
    if not os.path.exists(src):
        return
    m = {}
    for f in json.load(open(src, encoding='utf-8'))['features']:
        p = f['properties']
        c = p.get('CONTINENT') or 'Other'
        if c.startswith('Seven seas'):
            c = 'Other'
        for k in ('ADM0_A3', 'ISO_A3', 'SOV_A3'):
            if p.get(k) and p[k] != '-99':
                m.setdefault(p[k], c)
    with open(os.path.join(DATA, 'continents.json'), 'w', encoding='utf-8') as f:
        json.dump(m, f, separators=(',', ':'))
    print('continents', len(m))


def reindex(provs_by_a3):
    """Rebuild index.json from the files present in data/admin/."""
    report = {}
    for iso, levels in CFG.items():
        for (lvl, gb, label, cap) in levels:
            path = os.path.join(OUT, f'{iso}-{lvl}.topo.json')
            if not os.path.exists(path):
                continue
            t = json.load(open(path, encoding='utf-8'))
            n = len(t['objects']['u']['geometries'])
            name = provs_by_a3[iso][0]['props'].get('c', iso)
            report.setdefault(iso, {'name': name, 'levels': []})['levels'].append(
                {'level': lvl, 'label': label, 'file': f'{iso}-{lvl}.topo.json', 'count': n})
    return report


def main():
    only = sys.argv[1:]
    provs = decode_provinces(os.path.join(DATA, 'provinces.topo.json'))
    by_a3 = {}
    for p in provs:
        by_a3.setdefault(p['props']['a3'], []).append(p)
    index_path = os.path.join(OUT, 'index.json')
    for iso in CFG:
        if only and iso not in only:
            continue
        build_country(iso, by_a3, {})
    report = reindex(by_a3)
    with open(index_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, separators=(',', ':'), ensure_ascii=False)
    print('index:', {k: [l['count'] for l in v['levels']] for k, v in report.items()})
    build_continents()


if __name__ == '__main__':
    main()
