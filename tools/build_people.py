"""Population and GDP for build_every_year.py.

A state's population in a year = for every modern country, the part of its people living on the state's land (from today's
province populations) times that country's population in that year. GDP = the same people times the country's GDP per person.
Population: HYDE / Gapminder / UN, GDP per person: Maddison Project Database 2023 (2011 dollars), both as published by
Our World in Data (CC BY 4.0): https://ourworldindata.org/grapher/population.csv and
https://ourworldindata.org/grapher/gdp-per-capita-maddison-project-database.csv
"""
import collections, csv, json, math, os
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import nearest_points, unary_union
from shapely.strtree import STRtree

YEARS = [-3400, -3000, -2000, -1000, -500, -200, 1, 200, 400, 600, 800, 1000, 1100, 1200, 1300, 1350, 1400, 1500, 1600, 1650, 1700, 1750,
         *range(1780, 1911, 10), 1913, 1918, 1920, 1929, 1933, 1939, 1945, 1950, *range(1955, 2021, 5), 2022]
CODE = {'KOS': 'OWID_KOS', 'SDS': 'SSD', 'PSX': 'PSE', 'SAH': 'ESH', 'KAB': 'KAZ', 'ALD': 'FIN', 'CYN': 'CYP', 'SOL': 'SOM', 'KAS': 'IND',
        'ESB': 'GBR', 'CNM': 'CYP', 'USG': 'CUB', 'BJN': 'COL', 'SER': 'COL', 'SCR': 'CHN', 'IOA': 'AUS', 'ATC': 'AUS', 'CSI': 'AUS', 'CLP': 'FRA',
        'BRT': 'IND', 'WSB': 'CYP'}
# Settler frontiers: the part of the country's people beyond the line, through time (census figures; rough before 1800).
FRONTIER = {
    'USA': (lambda x, y: x < -91, {1500: .55, 1700: .45, 1780: .2, 1800: .1, 1820: .07, 1840: .06, 1860: .15, 1880: .23, 1900: .28, 1950: .33, 2020: .43}),
    'CAN': (lambda x, y: x < -90, {1500: .5, 1700: .4, 1800: .2, 1870: .05, 1900: .13, 1920: .28, 1950: .27, 2020: .32}),
    'RUS': (lambda x, y: x > 60 or x < 0, {1: .12, 1500: .06, 1700: .04, 1800: .06, 1900: .11, 1930: .17, 1960: .21, 2020: .25}),
}


def people(shapes, now, data, folder):
    """For shapes (numbers in `now` are on today's map): their [country, parts per 10,000, ...], the countries' series, and points in every province."""
    def load(name):
        out = collections.defaultdict(dict)
        for r in list(csv.reader(open(os.path.join(folder, name), encoding='utf-8')))[1:]:
            if len(r) > 3 and r[3]:
                out[r[1] or r[0]][int(r[2])] = float(r[3])
        return out
    pop, gdp = load('population.csv'), load('maddison.csv')

    def at(s, year):
        ys = sorted(s)
        if year <= ys[0]:
            return s[ys[0]]
        if year >= ys[-1]:
            return s[ys[-1]]
        a = max(y for y in ys if y <= year)
        b = min(y for y in ys if y > year)
        t = (year - a) / (b - a)
        return s[a] if not s[a] or not s[b] else math.exp(math.log(s[a]) * (1 - t) + math.log(s[b]) * t)

    world = gdp['OWID_WRL']

    def per_person(c, year):   # before a country's first figure: the world's, times a lead over it that fades further back
        s = gdp.get(c)
        if not s:
            return at(world, year)
        first = min(s)
        return at(s, year) if year >= first else at(world, year) * (s[first] / at(world, first)) ** math.exp((year - first) / 250)

    topo = json.load(open(os.path.join(data, 'provinces.topo.json'), encoding='utf-8'))
    sx, sy = topo['transform']['scale']
    tx, ty = topo['transform']['translate']
    arcs = []
    for a in topo['arcs']:
        c = np.cumsum(np.array(a), axis=0)
        arcs.append([(x * sx + tx, y * sy + ty) for x, y in c.tolist()])

    def ring(r):
        out = []
        for i in r:
            out += (arcs[i] if i >= 0 else arcs[~i][::-1])[1 if out else 0:]
        return out
    names, xy, weight, owner = [], [], [], []
    for p in topo['objects']['provinces']['geometries']:
        polys = {'MultiPolygon': p.get('arcs'), 'Polygon': [p.get('arcs')]}.get(p['type']) or []
        g = unary_union([shapely.make_valid(Polygon(ring(q[0]), [ring(h) for h in q[1:] if len(ring(h)) > 3])) for q in polys if len(ring(q[0])) > 3])
        if g.is_empty or p['properties']['a3'] == 'ATA':
            continue
        x0, y0, x1, y1 = g.bounds
        step = max(0.12, math.sqrt(g.area / 25))
        gx, gy = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step))
        inside = shapely.contains_xy(g, gx.ravel(), gy.ravel())
        pts = list(zip(gx.ravel()[inside].tolist(), gy.ravel()[inside].tolist())) or [g.representative_point().coords[0]]
        names.append(p['properties'])
        for q in pts:
            xy.append(q)
            weight.append((p['properties'].get('pop') or 0) / len(pts))
            owner.append(len(names) - 1)
    # today's states cover all land, but their coast is drawn simply: pull points that fall off it back on
    map_now = [shapes[k] for k in now]
    tree = STRtree(map_now)
    P = shapely.points(xy)
    on = set(tree.query(P, predicate='intersects')[0].tolist())
    off = [i for i in range(len(P)) if i not in on]
    moved = 0
    for i in off:
        j = tree.query_nearest(P[i], max_distance=1.0)
        if len(j):
            t = map_now[j[0]]
            q = nearest_points(t, P[i])[0]
            inner = t.buffer(-0.03)
            if not inner.is_empty and inner.distance(q) < 0.1:
                q = nearest_points(inner, q)[0]
            P[i] = q
            moved += 1
    print(f'   {len(P)} points, {moved} of {len(off)} off the coast moved on')

    codes, part, total = [], [], collections.Counter()
    for i, (x, y) in enumerate(xy):
        c = names[owner[i]]['a3']
        c = CODE.get(c, c)
        if c in FRONTIER:
            c += '>' if FRONTIER[c][0](x, y) else '<'
        codes.append(c)
        total[c] += weight[i]
    order = sorted(c for c in total if total[c])
    num = {c: i for i, c in enumerate(order)}
    tree = STRtree(P)
    shares = []
    for g in shapes:
        shapely.prepare(g)
        s = collections.Counter()
        for i in tree.query(g, predicate='intersects'):
            if weight[i]:
                s[codes[i]] += weight[i]
        shares.append([v for c, w in s.items() for v in (num[c], round(w / total[c] * 1e4)) if round(w / total[c] * 1e4)])

    ratio = lambda y: at(pop['OWID_WRL'], y) / at(pop['OWID_WRL'], 2022)
    out = []
    for c in order:
        base = c.rstrip('<>')
        row_p, row_g = [], []
        for y in YEARS:
            n = at(pop[base], y) if base in pop else total[c] * ratio(y)
            if c != base:
                f = FRONTIER[base][1]
                w = at({k: v for k, v in f.items()}, y)
                n *= w if c[-1] == '>' else 1 - w
            row_p.append(float(f'{n:.4g}'))
            row_g.append(round(per_person(base, y)))
        out.append([c, [int(v) for v in row_p], row_g])
    missing = sorted(c for c in order if c.rstrip('<>') not in pop)
    print('   no population series, today scaled by the world:', missing)
    wp = [int(float(f"{at(pop['OWID_WRL'], y):.4g}")) for y in YEARS]
    points = {}
    for i, o in enumerate(owner):
        points.setdefault(names[o]['id'], []).append([round(shapely.get_x(P[i]), 2), round(shapely.get_y(P[i]), 2)])
    thin = {k: v if len(v) < 8 else v[::max(1, len(v) // 6)][:7] for k, v in points.items()}
    return shares, {'years': YEARS, 'countries': out, 'world': [wp, [round(at(world, y)) for y in YEARS]]}, thin
