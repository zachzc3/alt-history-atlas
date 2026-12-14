"""Add population estimates to every map unit, plus a table for scaling them back in time.

Writes a "pop" property (people, around 2019) into
  data/provinces.topo.json          from Wikidata census figures per province, scaled so each
                                    country adds up to its Natural Earth total (POP_EST)
  data/admin/*.topo.json            each province's figure shared among its districts by area
                                    and by the cities (Natural Earth populated places) inside them
  data/game/*.topo.json             the same, by overlap with real provinces; game regions also get "a3"
and writes data/population.json: regional population back to AD 1 (Maddison), used by the app
to scale a map's figures to the year of the snapshot. All of these are rough estimates.

Usage:
  python tools/build_population.py <natural-earth folder>
     needs ne_10m_admin_0_countries.geojson and ne_10m_admin_1_states_provinces.geojson there, and in
     tools/cache/: wikidata_adm1_population.json ({wikidata id: [population, year]}, from the Wikidata
     query service, property P1082) and ne_10m_populated_places_simple.geojson.
"""
import glob, json, os, sys
import numpy as np
import shapely
from shapely.geometry import Point, Polygon, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

NE = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
DATA = os.path.join(ROOT, 'data')
CACHE = os.path.join(HERE, 'cache')
load = lambda p: json.load(open(p, encoding='utf-8'))


# ---------------------------------------------------------------- topology helpers
def decode(t, name):
    """[(geometry dict, shapely geometry)] for every geometry of object `name`."""
    tf = t.get('transform')
    arcs = []
    for arc in t['arcs']:
        x = y = 0
        pts = []
        for a in arc:
            if tf:
                x += a[0]; y += a[1]
                pts.append((x * tf['scale'][0] + tf['translate'][0], y * tf['scale'][1] + tf['translate'][1]))
            else:
                pts.append((a[0], a[1]))
        arcs.append(pts)

    def ring(idxs):
        pts = []
        for i in idxs:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            pts.extend(a if not pts else a[1:])
        return pts

    out = []
    for g in t['objects'][name]['geometries']:
        polys = [g['arcs']] if g['type'] == 'Polygon' else g['arcs'] if g['type'] == 'MultiPolygon' else []
        parts = []
        for rings in polys:
            try:
                parts.append(Polygon(ring(rings[0]), [ring(r) for r in rings[1:]]).buffer(0))
            except Exception:
                pass
        out.append((g, unary_union(parts) if parts else Polygon()))
    return out


def write(path, t):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(t, f, ensure_ascii=False, separators=(',', ':'))


# ---------------------------------------------------------------- inputs
countries = {}
for f in load(os.path.join(NE, 'ne_10m_admin_0_countries.geojson'))['features']:
    p = f['properties']
    for k in ('ADM0_A3', 'ISO_A3', 'SOV_A3'):
        if p.get(k) and p[k] != '-99' and p.get('POP_EST'):
            countries.setdefault(p[k], float(p['POP_EST']))
wd = load(os.path.join(CACHE, 'wikidata_adm1_population.json'))
qid = {f['properties']['adm1_code']: f['properties'].get('wikidataid') for f in load(os.path.join(NE, 'ne_10m_admin_1_states_provinces.geojson'))['features']}

cities = []
for f in load(os.path.join(CACHE, 'ne_10m_populated_places_simple.geojson'))['features']:
    p = f['properties']
    if p.get('pop_min', 0) > 0:
        cities.append((Point(p['longitude'], p['latitude']), float(p['pop_min'])))
city_tree = STRtree([c[0] for c in cities])


def cities_in(g):
    return [cities[i] for i in city_tree.query(g, predicate='contains')]


# ---------------------------------------------------------------- provinces
prov_path = os.path.join(DATA, 'provinces.topo.json')
pt = load(prov_path)
provs = decode(pt, 'provinces')
by_a3 = {}
for gm, g in provs:
    by_a3.setdefault(gm['properties']['a3'], []).append((gm, g))

pop = {}
for a3, items in by_a3.items():
    known, unknown = {}, []
    for gm, g in items:
        v = wd.get(qid.get(gm['properties']['id']) or '')
        if v and v[0] > 0 and (v[1] == '0000' or int(v[1]) >= 1990):
            known[gm['properties']['id']] = v[0]
        else:
            unknown.append((gm, g))
    K = sum(known.values())
    P = countries.get(a3) or K
    if not P:
        for gm, _ in items:
            pop[gm['properties']['id']] = 0
        continue
    # unknown provinces: a share by area and by the cities inside them
    area = sum(g.area for _, g in items) or 1
    ua = sum(g.area for _, g in unknown)
    rest = P - K if K < 0.97 * P else P * 0.3 * ua / area
    if unknown:
        cpop = [sum(c[1] for c in cities_in(g)) for _, g in unknown]
        tc = sum(cpop)
        for (gm, g), c in zip(unknown, cpop):
            w = 0.5 * g.area / (ua or 1) + (0.5 * c / tc if tc else 0.5 * g.area / (ua or 1))
            pop[gm['properties']['id']] = rest * w
    scale = (P - (rest if unknown else 0)) / K if K else 0
    for k, v in known.items():
        pop[k] = v * scale

for gm, _ in provs:
    gm['properties']['pop'] = int(round(pop.get(gm['properties']['id'], 0)))
write(prov_path, pt)
print('provinces:', len(provs), 'world total', f"{sum(pop.values()) / 1e9:.2f} bn", flush=True)
prov_geom = {gm['properties']['id']: g for gm, g in provs}
prov_list = [(gm['properties']['id'], gm['properties']['a3'], g) for gm, g in provs]
prov_tree = STRtree([x[2] for x in prov_list])


CXY = np.array([[c[0].x, c[0].y] for c in cities])
CPOP = np.array([c[1] for c in cities])


def density(g):
    """How settled an area looks: city population near sample points, fading with distance (degrees)."""
    x0, y0, x1, y1 = g.bounds
    n = 1 if (x1 - x0) * (y1 - y0) < 0.05 else 4
    pts = [g.representative_point()]
    if n > 1:
        for i in range(n):
            for j in range(n):
                p = Point(x0 + (i + 0.5) * (x1 - x0) / n, y0 + (j + 0.5) * (y1 - y0) / n)
                if g.contains(p):
                    pts.append(p)
    tot = 0.0
    for p in pts:
        idx = city_tree.query(p.buffer(3.0))
        if len(idx):
            d = np.hypot(CXY[idx, 0] - p.x, CXY[idx, 1] - p.y)
            tot += float((CPOP[idx] * np.exp(-d / 0.35)).sum())
    return tot / len(pts) + 1.0


def share(total, parts, region):
    """Split `total` people among parts [(key, geometry)]: city people go to the part holding the
    city; the rest by area weighted by how close the part is to cities."""
    if not parts:
        return {}
    cp = [sum(c[1] for c in cities_in(g)) for _, g in parts]
    u = min(0.6, sum(cp) / total) if total else 0
    tc = sum(cp) or 1
    rw = [g.area * density(g) for _, g in parts]
    tr = sum(rw) or 1
    return {k: total * ((1 - u) * r / tr + u * c / tc) for (k, g), c, r in zip(parts, cp, rw)}


# ---------------------------------------------------------------- district layers
for path in sorted(glob.glob(os.path.join(DATA, 'admin', '*-*.topo.json'))):
    t = load(path)
    units = decode(t, 'u')
    by_parent = {}
    for gm, g in units:
        key = gm['properties'].get('p3') or gm['properties']['p']
        by_parent.setdefault(key, []).append((gm, g))
    lv4 = '-4.' in os.path.basename(path)
    parent_pop = {}
    if lv4:  # level 4 splits the level-3 units, so read those first
        for gm, _ in decode(load(path.replace('-4.', '-3.')), 'u'):
            parent_pop[gm['properties']['id']] = gm['properties'].get('pop', 0)
    for key, items in by_parent.items():
        total = parent_pop.get(key, 0) if lv4 else pop.get(key, 0)
        res = share(total, [(gm['properties']['id'], g) for gm, g in items], None)
        for gm, _ in items:
            gm['properties']['pop'] = int(round(res.get(gm['properties']['id'], 0)))
    write(path, t)
    print(os.path.basename(path), len(units), flush=True)

# ---------------------------------------------------------------- game base maps
for path in sorted(glob.glob(os.path.join(DATA, 'game', '*.topo.json'))):
    t = load(path)
    units = decode(t, 'provinces')
    got = {}
    country_area = {}
    for k, (gm, g) in enumerate(units):
        if gm['properties'].get('t') == 'sea' or g.is_empty:
            continue
        for i in prov_tree.query(g):
            pid, a3, pg = prov_list[i]
            if not pg.intersects(g):
                continue
            x = pg.intersection(g)
            if x.area <= 0:
                continue
            got.setdefault(pid, []).append((k, x))
            country_area.setdefault(k, {}).setdefault(a3, 0)
            country_area[k][a3] += x.area
    est = [0.0] * len(units)
    for pid, parts in got.items():
        # the traced coastline is a little off, so a province's people go to whatever game land covers it
        for k, v in share(pop.get(pid, 0), parts, None).items():
            est[k] += v
    # each country's total should match the real one
    by_c = {}
    for k, ca in country_area.items():
        a3 = max(ca.items(), key=lambda kv: kv[1])[0]
        units[k][0]['properties']['a3'] = a3
        by_c.setdefault(a3, []).append(k)
    for a3, ks in by_c.items():
        real = sum(pop.get(pid, 0) for pid, c, _ in prov_list if c == a3)
        have = sum(est[k] for k in ks)
        if have > 0 and real > 0:
            for k in ks:
                est[k] *= real / have
    for k, (gm, _) in enumerate(units):
        gm['properties']['pop'] = int(round(est[k]))
    write(path, t)
    print(os.path.basename(path), len(units), f"total {sum(est) / 1e9:.2f} bn", flush=True)

# ---------------------------------------------------------------- historical scaling table
# Angus Maddison, "Contours of the World Economy" (2007), table A.1: population in millions.
YEARS = [1, 1000, 1500, 1600, 1700, 1820, 1870, 1913, 1950, 1973, 2003]
SERIES = {
    'weu': ('Western Europe', [24.7, 25.4, 57.3, 73.8, 81.5, 133.0, 187.5, 261.0, 304.9, 358.8, 394.6]),
    'eeu': ('Eastern Europe', [4.8, 6.5, 13.5, 16.9, 18.8, 36.4, 53.6, 79.5, 87.7, 110.4, 121.4]),
    'sov': ('Former USSR', [3.9, 7.1, 16.9, 20.7, 26.6, 54.8, 88.7, 156.2, 179.6, 249.7, 287.6]),
    'off': ('US, Canada, Australia, New Zealand', [1.2, 1.9, 2.8, 2.3, 1.8, 11.2, 46.1, 111.4, 176.5, 250.9, 340.5]),
    'lat': ('Latin America', [5.6, 11.4, 17.5, 8.6, 12.1, 21.6, 40.4, 80.9, 165.9, 308.4, 541.0]),
    'jpn': ('Japan', [3.0, 7.5, 15.4, 18.5, 27.0, 31.0, 34.4, 51.7, 83.8, 108.7, 127.2]),
    'chn': ('China', [59.6, 59.0, 103.0, 160.0, 138.0, 381.0, 358.0, 437.1, 546.8, 881.9, 1288.4]),
    'sas': ('South Asia (India, Pakistan, Bangladesh)', [75.0, 75.0, 110.0, 135.0, 165.0, 209.0, 253.0, 303.7, 444.0, 722.0, 1338.0]),
    'oas': ('Rest of Asia and the Pacific', [36.6, 41.4, 55.4, 65.0, 71.8, 89.4, 119.6, 185.0, 307.5, 536.0, 824.0]),
    'afr': ('Africa', [16.5, 32.3, 46.6, 55.3, 61.1, 74.2, 90.5, 124.7, 227.3, 390.2, 853.4]),
}
EEU = 'ALB BGR CZE SVK HUN POL ROU SRB HRV SVN BIH MKD MNE KOS'.split()
SOV = 'RUS UKR BLR EST LVA LTU MDA GEO ARM AZE KAZ UZB TKM KGZ TJK KAB'.split()
cont = load(os.path.join(DATA, 'continents.json'))


def region(a3):
    c = cont.get(a3, '')
    if a3 in SOV: return 'sov'
    if a3 in EEU: return 'eeu'
    if a3 in ('USA', 'CAN', 'AUS', 'NZL'): return 'off'
    if a3 == 'JPN': return 'jpn'
    if a3 in ('CHN', 'HKG', 'MAC'): return 'chn'
    if a3 in ('IND', 'PAK', 'BGD', 'KAS'): return 'sas'
    if c == 'Europe' or a3 in ('GRL', 'FRO', 'ALD'): return 'weu'
    if c == 'Africa': return 'afr'
    if c == 'South America' or (c == 'North America' and a3 not in ('BMU', 'SPM')): return 'lat'
    return 'oas'


a3s = sorted({x[1] for x in prov_list})
regions = {a3: region(a3) for a3 in a3s}
now = {r: 0.0 for r in SERIES}
for pid, a3, _ in prov_list:
    now[regions[a3]] += pop.get(pid, 0)
out = {
    'note': 'Regional population (millions) from Angus Maddison, Contours of the World Economy (2007), table A.1. '
            'A map unit in year Y is estimated as its ~2019 population times region(Y) / region(now).',
    'now': 2019, 'years': YEARS,
    'regions': {k: {'name': n, 'pop': v, 'now': round(now[k] / 1e6, 1)} for k, (n, v) in SERIES.items()},
    'a3': regions,
}
write(os.path.join(DATA, 'population.json'), out)
print('population.json:', {k: v['now'] for k, v in out['regions'].items()})
