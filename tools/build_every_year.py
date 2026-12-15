"""Build data/every-year.json and data/land.json for every-year.html: world borders, year by year, 3400 BC to today.

Source: Cliopatria (Seshat Global History Databank), CC BY 4.0, https://github.com/Seshat-Global-History-Databank/cliopatria
(Scientific Data, 2025, doi 10.1038/s41597-025-04516-9). Land and coastline: Natural Earth.

Neighbours share exact vertices in Cliopatria, within a year and between years, so all of history becomes one topology:
every border line ("arc") is stored once, rings are lists of arcs, and a state's shape for a span of years is a list of rings.

Usage: python tools/build_every_year.py <cliopatria.geojson.zip> <natural-earth folder> <folder with population.csv and maddison.csv>
"""
import collections, colorsys, gzip, hashlib, json, math, os, re, sys, time, zipfile
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from every_year_names import ANCHORS, EMPIRES, ENDS, EXTENDS, HEADLINES, LABELS, LATER, MOVES, NOT_YET, PIECES, RENAMES, STARTS, SWAPS

SRC, NE = sys.argv[1], sys.argv[2]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
t0 = time.time()
log = lambda *a: print(f'[{time.time() - t0:5.0f}s]', *a, flush=True)
fix = lambda g: g if g.is_valid else shapely.make_valid(g).buffer(0)

feats = json.load(zipfile.ZipFile(SRC).open('cliopatria.geojson'))['features']
# "(X)" rows are unions of their members: the members are drawn, and say which overlord they belong to
rows = [f for f in feats if f['properties']['Name'][0] != '(' and f['properties']['Type'] == 'POLITY' and f.get('geometry')]
for a, b, y0, y1 in SWAPS:
    one, two = ([f for f in rows if f['properties']['Name'] == n and (f['properties']['FromYear'], f['properties']['ToYear']) == (y0, y1)][0] for n in (a, b))
    one['geometry'], two['geometry'] = two['geometry'], one['geometry']
    one['properties']['Area'], two['properties']['Area'] = two['properties']['Area'], one['properties']['Area']
for a, last, b in MOVES:   # give a's shapes up to that year to b
    for f in [f for f in rows if f['properties']['Name'] == a and f['properties']['ToYear'] <= last]:
        p = f['properties']
        parts = [f]
        for g in [g for g in rows if g['properties']['Name'] == b]:
            q = g['properties']
            if q['FromYear'] <= p['ToYear'] and q['ToYear'] >= p['FromYear']:
                if (q['FromYear'], q['ToYear']) != (p['FromYear'], p['ToYear']):
                    sys.exit(f'MOVES: years differ: {p} {q}')
                parts.append(g)
                rows.remove(g)
        f['geometry'] = json.loads(json.dumps(shapely.geometry.mapping(unary_union([fix(shape(g['geometry'])) for g in parts]))))
        f['properties'] = {**p, 'Name': b, 'Area': sum(g['properties']['Area'] for g in parts),
                           'Wikipedia': next((g['properties']['Wikipedia'] for g in rows if g['properties']['Name'] == b), '')}
bad, claimed = [], []   # claimed: name, first and last year, shape
of = lambda n: [f for f in rows if f['properties']['Name'] == n]
for n, old, new in STARTS:
    first = [f for f in of(n) if f['properties']['FromYear'] == old]
    if len(first) != 1 or new >= old:
        bad.append(f'STARTS: {n} has no change in {old}')
        continue
    claimed.append((n, new, old - 1, fix(shape(first[0]['geometry']))))
    for f in of(n):   # the new shape begins on time, and cuts short whatever the state had before
        p = f['properties']
        if f is first[0]:
            p['FromYear'] = new
        elif p['FromYear'] < old:
            p['ToYear'] = min(p['ToYear'], new - 1)
for n, old, new in LATER:
    for f in of(n):
        if f['properties']['ToYear'] >= old:
            f['properties']['FromYear'] = max(f['properties']['FromYear'], new)
    if not any(f['properties']['FromYear'] == new for f in of(n)):
        bad.append(f'LATER: {n} {old}')
for n, old, new in EXTENDS:
    final = [f for f in of(n) if f['properties']['ToYear'] == old]
    if len(final) != 1:
        bad.append(f'EXTENDS: {n} does not end in {old}')
        continue
    final[0]['properties']['ToYear'] = new
    claimed.append((n, old + 1, new, fix(shape(final[0]['geometry']))))
for n, last in ENDS.items():
    if not of(n):
        bad.append(f'ENDS: no {n}')
    for f in of(n):
        f['properties']['ToYear'] = min(f['properties']['ToYear'], last)
if bad:
    sys.exit('\n'.join(bad))
rows = [f for f in rows if f['properties']['FromYear'] <= f['properties']['ToYear']]
km2 = lambda g: shapely.transform(g, lambda c: np.c_[np.radians(c[:, 0]) * 6371, np.sin(np.radians(c[:, 1])) * 6371]).area
as_json = lambda g: json.loads(json.dumps(shapely.geometry.mapping(g)))


def cut(g, y0, y1, who):
    """Take the land g, in those years, from every state that who() picks."""
    for f in rows[:]:
        p = f['properties']
        lo, hi = max(p['FromYear'], y0), min(p['ToYear'], y1)
        if lo > hi or not who(p['Name']):
            continue
        h = fix(shape(f['geometry']))
        if h.intersection(g).area < 0.05:
            continue
        rest = h.difference(g)
        rest = [q for q in getattr(rest, 'geoms', [rest]) if q.geom_type == 'Polygon' and q.area > 0.01]
        left = sum(q.area for q in rest) / h.area
        if left < 0.04 and left * p['Area'] < 30000:   # scraps along the edge, not a state
            rest = []
        rows.remove(f)
        if p['FromYear'] < lo:
            rows.append({**f, 'properties': {**p, 'ToYear': lo - 1}})
        if p['ToYear'] > hi:
            rows.append({**f, 'properties': {**p, 'FromYear': hi + 1}})
        if rest:
            rows.append({'geometry': as_json(shapely.MultiPolygon(rest)), 'properties': {**p, 'FromYear': lo, 'ToYear': hi, 'Area': p['Area'] * left}})


def give(n, g, y0, y1, like):
    """Add the land g to state n in those years; in years n does not exist, it exists with just that land."""
    cut(g, y0, y1, lambda o: o != n)
    free = set(range(y0, y1 + 1))
    for f in of(n):
        p = f['properties']
        lo, hi = max(p['FromYear'], y0), min(p['ToYear'], y1)
        if lo > hi:
            continue
        free -= set(range(lo, hi + 1))
        u = shapely.union_all([fix(shape(f['geometry'])), g])
        u = shapely.MultiPolygon([q for q in getattr(u, 'geoms', [u]) if q.geom_type == 'Polygon'])
        rows.remove(f)
        if p['FromYear'] < lo:
            rows.append({**f, 'properties': {**p, 'ToYear': lo - 1}})
        if p['ToYear'] > hi:
            rows.append({**f, 'properties': {**p, 'FromYear': hi + 1}})
        rows.append({'geometry': as_json(u), 'properties': {**p, 'FromYear': lo, 'ToYear': hi, 'Area': km2(u)}})
    while free:
        lo = hi = min(free)
        while hi + 1 in free:
            hi += 1
        free -= set(range(lo, hi + 1))
        rows.append({'geometry': as_json(g), 'properties': {**like, 'FromYear': lo, 'ToYear': hi, 'Area': km2(g)}})


for n, y0, y1, g in claimed:   # for the years added, cut the state out of whoever held its land
    cut(g, y0, y1, lambda o: o != n)

today = collections.defaultdict(list)
for f in json.load(open(os.path.join(NE, 'ne_10m_admin_0_countries.geojson'), encoding='utf-8'))['features']:
    today[f['properties']['ADM0_A3']].append(fix(shape(f['geometry'])))
land_of = lambda codes: unary_union([g for c in codes.split() for g in today[c]]).simplify(0.01).buffer(0.12)
at = lambda n, y: next((f for f in of(n) if f['properties']['FromYear'] <= y <= f['properties']['ToYear']), None)
shapes = []
for n, (src, y), codes, y0, y1 in PIECES:   # every shape is read before any is changed
    f = at(src, y)
    if not f or (codes and any(c not in today for c in codes.split())):
        sys.exit(f'PIECES: {src} {y} {codes}')
    g = fix(shape(f['geometry']))
    if codes:
        g = g.intersection(land_of(codes))
        g = shapely.MultiPolygon([q for q in getattr(g, 'geoms', [g]) if q.geom_type == 'Polygon' and q.area > 0.02])
    if g.area < 0.1:
        sys.exit(f'PIECES: {src} {y} {codes}: nothing there')
    kin = min(of(n), key=lambda f: abs(f['properties']['FromYear'] - y0))
    shapes.append((n, g, y0, y1, dict(kin['properties'])))
for n, codes, y0, y1 in NOT_YET:
    cut(land_of(codes), y0, y1, lambda o: o == n)
for x in shapes:
    give(*x)
for a, y0, y1, b in RENAMES:
    for f in of(a):
        p = f['properties']
        if p['FromYear'] <= y1 < p['ToYear']:
            rows.append({**f, 'properties': {**p, 'FromYear': y1 + 1}})
            p['ToYear'] = y1
        if p['FromYear'] >= y0 and p['ToYear'] <= y1:
            p.update(Name=b, Wikipedia=b)
rows.sort(key=lambda f: (f['properties']['FromYear'], -f['properties']['Area']))
log(len(rows), 'rows')

# ------------------------------------------------------------------ topology
Q = 1000   # grid: 0.001 degree
verts, vid = [], {}


def vertex(x, y):
    k = (round(x * Q), round(y * Q))
    if k not in vid:
        vid[k] = len(verts)
        verts.append(k)
    return vid[k]


ring_ids, rings, row_rings = {}, [], []   # unique rings, outer ones anticlockwise and holes clockwise
for f in rows:
    g, mine = f['geometry'], []
    for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
        for n, r in enumerate(poly):
            v = []
            for p in r[:-1]:
                i = vertex(p[0], p[1])
                if not v or v[-1] != i:
                    v.append(i)
            while len(v) > 1 and v[0] == v[-1]:
                v.pop()
            if len(v) < 3:
                continue
            a = sum(verts[v[k - 1]][0] * verts[v[k]][1] - verts[v[k]][0] * verts[v[k - 1]][1] for k in range(len(v)))
            if a == 0:
                continue
            if (a > 0) == (n > 0):
                v.reverse()
            m = v.index(min(v))
            v = tuple(v[m:] + v[:m])
            if v not in ring_ids:
                ring_ids[v] = len(rings)
                rings.append(v)
            mine.append(ring_ids[v])
    row_rings.append(mine)
edges = {}   # undirected edge -> bit 1: used low->high, bit 2: used high->low
for v in rings:
    for a, b in zip(v, v[1:] + v[:1]):
        e = (a, b) if a < b else (b, a)
        edges[e] = edges.get(e, 0) | (1 if a < b else 2)
log(len(verts), 'vertices,', len(edges), 'edges,', len(rings), 'rings')

# land, and which border edges are really coast (never shared with a neighbour, and by the sea)
land = unary_union([fix(shape(f['geometry'])) for f in json.load(open(os.path.join(NE, 'ne_10m_admin_0_countries.geojson'), encoding='utf-8'))['features']
                    if f['properties']['ADM0_A3'] != 'ATA'])
land = unary_union([p for p in land.buffer(0.001).geoms if p.area > 0.002])
coast = []
for p in land.geoms:
    for r in [p.exterior, *p.interiors]:
        c = list(r.simplify(0.02).coords)
        coast += [LineString(c[k:k + 20]) for k in range(0, len(c) - 1, 19)]
ctree = STRtree(coast)
E = list(edges)
mid = shapely.points([((verts[a][0] + verts[b][0]) / 2 / Q, (verts[a][1] + verts[b][1]) / 2 / Q) for a, b in E])
dist = np.full(len(E), 9.0)
(q, _), d = ctree.query_nearest(mid, max_distance=0.6, return_distance=True, all_matches=False)
dist[q] = d
shapely.prepare(land)
insea = ~shapely.contains(land, mid)
is_coast = {e: bool(edges[e] != 3 and (insea[k] or dist[k] < 0.25)) for k, e in enumerate(E)}
log('coast edges', sum(is_coast.values()), 'inland one-sided', sum(1 for e in E if edges[e] != 3 and not is_coast[e]))

# cut rings into arcs wherever lines meet, or where coast turns into border
nb = collections.defaultdict(list)
for e in E:
    nb[e[0]].append(e)
    nb[e[1]].append(e)
node = {v for v, es in nb.items() if len(es) != 2 or is_coast[es[0]] != is_coast[es[1]]}
arcs, arc_of, arc_coast = [], {}, []


def arcs_for(v):
    """A ring as signed arc numbers (~n = backwards)."""
    cuts = [k for k, x in enumerate(v) if x in node] or [0]   # a lone loop is cut at its lowest vertex
    out = []
    for c, k in enumerate(cuts):
        k2 = cuts[(c + 1) % len(cuts)]
        seq = v[k:k2 + 1] if k2 > k else v[k:] + v[:k2 + 1]
        key = (seq[0], seq[1], seq[-1], len(seq))
        back = (seq[-1], seq[-2], seq[0], len(seq))
        if key in arc_of:
            out.append(arc_of[key])
        elif back in arc_of:
            out.append(~arc_of[back])
        else:
            arc_of[key] = len(arcs)
            out.append(len(arcs))
            arcs.append(seq)
            arc_coast.append(int(is_coast[(min(seq[:2]), max(seq[:2]))]))
    return out


ring_arcs = [arcs_for(v) for v in rings]
log(len(arcs), 'arcs;', sum(map(len, ring_arcs)), 'arc uses')

# ------------------------------------------------------------------ states
names = list(dict.fromkeys(f['properties']['Name'] for f in rows))
num = {n: i for i, n in enumerate(names)}
by = collections.defaultdict(list)
for k, f in enumerate(rows):
    by[f['properties']['Name']].append(k)
Y = lambda k: (rows[k]['properties']['FromYear'], rows[k]['properties']['ToYear'])
A = lambda k: rows[k]['properties']['Area']
NM = lambda k: rows[k]['properties']['Name']
R = 6371.0
seen = {}


def equal_area(k):
    """Row k's shape on an equal-area map, in km."""
    key = tuple(row_rings[k])
    if key not in seen:
        pos, neg = [], []
        for r in key:
            p = Polygon([(math.radians(verts[i][0] / Q) * R, math.sin(math.radians(verts[i][1] / Q)) * R) for i in rings[r]])
            (pos if p.exterior.is_ccw else neg).append(fix(p))
        g = unary_union(pos)
        seen[key] = fix(g.difference(unary_union(neg))) if neg else g
    return seen[key]


def overlord(k):
    for m in rows[k]['properties']['MemberOf'].split(';'):
        if m.strip('()') in EMPIRES:
            return m.strip('()')
    return None


family = {}
for n in names:
    for rx, fam, col in ANCHORS:
        if re.search(rx, n):
            family[n] = (fam, col)
            break
ended = collections.defaultdict(list)
for n, ks in by.items():
    ended[max(Y(k)[1] for k in ks)].append(n)
claims = []
for n, ks in by.items():
    y = Y(ks[0])[0]
    g = equal_area(ks[0])
    for m in ended.get(y - 1, []):
        h = equal_area(by[m][-1])
        i = g.intersection(h).area
        if i:
            same = family.get(n, (1,))[0] == family.get(m, (2,))[0]
            iou = i / (g.area + h.area - i)
            if iou > (0.15 if same else 0.5):
                claims.append((iou + same, m, n))
heir, parent = {}, {}
for s, m, n in sorted(claims, reverse=True):   # one heir per state, one parent per heir
    if m not in heir and n not in parent:
        heir[m], parent[n] = n, m
log(len(names), 'states,', len(parent), 'direct successions')

# ------------------------------------------------------------------ events
change = sorted({Y(k)[0] for k in range(len(rows))} | {Y(k)[1] + 1 for k in range(len(rows))})
active = lambda y: [k for k in range(len(rows)) if Y(k)[0] <= y <= Y(k)[1]]
unit = lambda k: overlord(k) or NM(k)
events = []   # [year, kind, state, other state, km2]; n: appears, s: succeeds, e: absorbed, v: vanishes, g: gains land from
known, prev = set(), []
for y in change:
    cur = active(y)
    if prev and cur:
        pn, cn = {NM(k): k for k in prev}, {NM(k): k for k in cur}
        ptree, ntree = STRtree([equal_area(k) for k in prev]), STRtree([equal_area(k) for k in cur])
        for n, k in cn.items():
            old = pn.get(n)
            if old is None:
                if n not in known:
                    events.append([y, 's', num[n], num[parent[n]], A(k)] if n in parent else [y, 'n', num[n], -1, A(k)])
                old = pn.get(parent.get(n))
            if old is None or row_rings[k] == row_rings[old]:
                continue
            new = fix(equal_area(k).difference(equal_area(old)))
            if new.area < 15000:
                continue
            for j in ptree.query(new):
                o = prev[j]
                on = NM(o)
                if o == old or unit(o) == unit(k) or on == n or heir.get(on) == n or (on not in cn and on not in heir):
                    continue
                a = new.intersection(equal_area(o)).area
                if a > 60000 or (a > 15000 and a > 0.2 * A(o)):
                    events.append([y, 'g', num[n], num[on], a])
        for n, k in pn.items():
            if n not in cn and n not in heir:
                g, best = equal_area(k), (0, None)
                for j in ntree.query(g):
                    a = g.intersection(equal_area(cur[j])).area
                    if a > best[0]:
                        best = (a, NM(cur[j]))
                events.append([y, 'e', num[n], num[best[1]], A(k)] if best[0] > 0.35 * g.area else [y, 'v', num[n], -1, A(k)])
    known |= {NM(k) for k in cur}
    prev = cur
for e in events:
    e[4] = round(e[4])
log(len(events), 'events', collections.Counter(e[1] for e in events))

# ------------------------------------------------------------------ labels: anchor, angle, room along and across
K = (1.0148, 0.23185, -0.14499, 0.02406)   # Patterson projection, in degrees


def py(lat):
    p = math.radians(lat)
    p2 = p * p
    return math.degrees(p * (K[0] + p2 * p2 * (K[1] + p2 * (K[2] + K[3] * p2))))


lab = {}
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache', 'labels.json')
spots = json.load(open(CACHE)) if os.path.exists(CACHE) else {}


def label(k):
    """Where a name fits best: [x, y, angle, length, height] on the projected map."""
    best = None
    for r in row_rings[k]:
        p = Polygon([(verts[i][0] / Q, py(verts[i][1] / Q)) for i in rings[r]])
        if p.exterior.is_ccw and (best is None or p.area > best[0]):
            best = (p.area, r, p)
    r, p = best[1], fix(best[2])
    if r in lab:
        return lab[r]
    code = hashlib.md5(repr([verts[i] for i in rings[r]]).encode()).hexdigest()
    if code in spots:   # found in an earlier run
        lab[r] = spots[code]
        return lab[r]
    if p.geom_type != 'Polygon':
        p = max(p.geoms, key=lambda q: q.area)
    c = shapely.maximum_inscribed_circle(p, tolerance=max(0.02, math.sqrt(p.area) / 40))
    cx, cy = c.coords[0]
    rad = c.length
    pts = [(cx, cy)]
    cen = p.centroid
    if p.contains(cen):
        pts += [(cen.x, cen.y), ((cen.x + cx) / 2, (cen.y + cy) / 2)]
    win = None
    for x, y in pts:
        for deg in range(-60, 61, 12):
            dx, dy = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            for h in (rad * 0.5, rad * 0.9, rad * 1.3):   # the longest band of this height through the point
                span = None
                for off in (-h / 2, 0, h / 2):
                    ox, oy = x - dy * off, y + dx * off
                    cut = LineString([(ox - dx * 200, oy - dy * 200), (ox + dx * 200, oy + dy * 200)]).intersection(p)
                    at = Point(ox, oy)
                    seg = next((s for s in getattr(cut, 'geoms', [cut]) if s.geom_type == 'LineString' and s.distance(at) < 1e-6), None)
                    if seg is None:
                        span = None
                        break
                    t = [(a - x) * dx + (b - y) * dy for a, b in (seg.coords[0], seg.coords[-1])]
                    span = (max(span[0], min(t)), min(span[1], max(t))) if span else (min(t), max(t))
                if not span or span[1] <= span[0]:
                    continue
                L = span[1] - span[0]
                score = min(L / 5.5, h) * (1 - abs(deg) / 220)   # the letter size a ten-letter name would get
                if win is None or score > win[0]:
                    m = (span[0] + span[1]) / 2
                    win = (score, [round(x + dx * m, 2), round(y + dy * m, 2), deg, round(L, 2), round(h, 2)])
    spots[code] = lab[r] = win[1] if win else [round(cx, 2), round(cy, 2), 0, round(rad * 2, 2), round(rad, 2)]
    return lab[r]


labels = [label(k) for k in range(len(rows))]
os.makedirs(os.path.dirname(CACHE), exist_ok=True)
json.dump(spots, open(CACHE, 'w'))
log(len(lab), 'label spots')


# ------------------------------------------------------------------ colours
def oklab(h):
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    l, m, s = (x ** (1 / 3) for x in (0.4122 * r + 0.5363 * g + 0.0515 * b, 0.2119 * r + 0.6807 * g + 0.1074 * b, 0.0883 * r + 0.2817 * g + 0.6300 * b))
    return (0.2105 * l + 0.7936 * m - 0.0041 * s, 1.978 * l - 2.4286 * m + 0.4506 * s, 0.0259 * l + 0.7828 * m - 0.8087 * s)


hsl = lambda h, s, l: '#%02x%02x%02x' % tuple(round(c * 255) for c in colorsys.hls_to_rgb(h / 360, l, s))
PALETTE = [hsl(h, s, l) for h in range(0, 360, 18) for s, l in ((0.42, 0.60), (0.34, 0.70), (0.46, 0.50 if h < 216 or h > 306 else 0.64))]
used = collections.Counter()


def fam(n):
    while n in parent and n not in family:
        n = parent[n]
    return family[n][0] if n in family else n


fams = {n: fam(n) for n in names}
color = {f: col for f, col in family.values()}
weight = collections.Counter()
for k in range(len(rows)):
    weight[fams[NM(k)]] += A(k) * (Y(k)[1] - Y(k)[0] + 1)
touch = collections.defaultdict(collections.Counter)   # families that share borders at the same time
for y in change:
    use = collections.defaultdict(set)
    for k in active(y):
        for r in row_rings[k]:
            for a in ring_arcs[r]:
                use[a if a >= 0 else ~a].add(fams[NM(k)])
    for a, s in use.items():
        if len(s) > 1:
            for p in s:
                for o in s:
                    if o != p:
                        touch[p][o] += len(arcs[a])
for f in sorted(weight, key=lambda f: -weight[f]):
    if f not in color:
        near = [(oklab(color[o]), w) for o, w in touch[f].items() if o in color]
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        cost = lambda i: (sum(math.sqrt(w) / (0.004 + sum((a - b) ** 2 for a, b in zip(oklab(PALETTE[i]), l))) for l, w in near)
                          * (1 + (h >> i & 7) / 12) * (1 + used[i] / 12) + (h >> i & 63) / 1000)
        best = min(range(len(PALETTE)), key=cost)
        used[best] += 1
        color[f] = PALETTE[best]

KIND = (r"(Grand Principality|Principality|Grand Duchy|Duchy|Kingdom|Republic|Empire|County|Sultanate|Emirate|Khanate|Crown|Margraviate|Landgraviate|Commonwealth|"
        r"Union|Confederation|House|Regency|Beylik|Electorate|Imamate|Federated Republic|Federal Republic|People's Republic|People's Democratic Republic|"
        r"Democratic Republic|Socialist Republic|Socialist Federal Republic|Islamic Republic)")


def short(n):
    if n in LABELS:
        return LABELS[n]
    n = re.sub(r'^.* Dynasty of Egypt$', 'Egypt', n)
    s = re.sub(r'^(Old |First |Second |Third |Early |Later )?' + KIND + r' of (the )?', '', n)
    s = re.sub(r' (Dynasty|Sultanate|Khanate|Khaganate|Caliphate|Kingdom|[Cc]onfederation|confederacy|minor kingdoms)$', '', s)
    return s if len(s) > 2 else n


# ------------------------------------------------------------------ people: which part of each modern country's population lives in each shape
from build_people import people


def lonlat(key):
    """A list of rings as one shape in degrees."""
    ps = [Polygon([(verts[i][0] / Q, verts[i][1] / Q) for i in rings[r]]) for r in key]
    return fix(unary_union([fix(p) for p in ps if p.exterior.is_ccw]).difference(unary_union([fix(p) for p in ps if not p.exterior.is_ccw])))


keys = list(dict.fromkeys(map(tuple, row_rings)))
now = {tuple(row_rings[k]) for k in active(2024)}
shares, series, points = people([lonlat(k) for k in keys], [i for i, k in enumerate(keys) if k in now], OUT, sys.argv[3])
share_of = {key: s for key, s in zip(keys, shares)}
log('people')

# ------------------------------------------------------------------ write
overs = sorted({overlord(k) for k in range(len(rows))} - {None})
anchor = lambda n: next((col for rx, _, col in ANCHORS if re.search(rx, n)), None)


def delta(seq):
    out, px, qy = [], 0, 0
    for i in seq:
        x, y = verts[i]
        out += [x - px, y - qy]
        px, qy = x, y
    return out


data = {
    'source': 'Cliopatria, Seshat Global History Databank, CC BY 4.0', 'q': Q,
    # name, map label, colour, Wikipedia page, the state it succeeded, the state that succeeded it
    'states': [[n, short(n), color[fams[n]], rows[by[n][-1]]['properties']['Wikipedia'] or '', num.get(parent.get(n), -1), num.get(heir.get(n), -1)] for n in names],
    'empires': [[o, short(o), anchor(o) or color.get(fams.get(o)) or '#8899aa'] for o in overs],
    # state, first year, last year, empire or -1, km2, label, rings, [country, part per 10,000 of its people, ...]
    'rows': [[num[NM(k)], *Y(k), overs.index(overlord(k)) if overlord(k) else -1, round(A(k)), labels[k], row_rings[k], share_of[tuple(row_rings[k])]] for k in range(len(rows))],
    'rings': ring_arcs, 'arcs': [delta(a) for a in arcs], 'coast': ''.join(map(str, arc_coast)),
    'people': series, 'events': events, 'headlines': sorted(HEADLINES),
}
path = os.path.join(OUT, 'every-year.json')
with open(path, 'w', encoding='utf-8') as fh:
    json.dump(data, fh, ensure_ascii=False, separators=(',', ':'))
log('every-year.json', os.path.getsize(path) // 1024, 'KB,', len(gzip.compress(open(path, 'rb').read(), 6)) // 1024, 'KB compressed')

with open(os.path.join(OUT, 'province-points.json'), 'w', encoding='utf-8') as fh:
    json.dump(points, fh, separators=(',', ':'))
polys = []
for p in land.simplify(0.03).geoms:
    if p.area > 0.01:
        polys.append([[[round(x, 2), round(y, 2)] for x, y in r.coords] for r in [p.exterior, *[i for i in p.interiors if Polygon(i).area > 0.05]]])
with open(os.path.join(OUT, 'land.json'), 'w') as fh:
    json.dump(polys, fh, separators=(',', ':'))
log('land.json', os.path.getsize(os.path.join(OUT, 'land.json')) // 1024, 'KB')
