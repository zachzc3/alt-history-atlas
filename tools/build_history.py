"""Build the built-in "Real-world history" atlas: data/history/atlas.json (+ borders/*.json).

Each milestone map is turned into province ownership: every Natural Earth province goes to the
historical state that covers most of it. Borders therefore follow modern province lines, so the
result is approximate; the true historical borders ship alongside as an optional reference overlay.

Usage:
  python tools/build_history.py <natural-earth folder> <historical-basemaps folder>

  natural-earth folder: ne_10m_admin_1_states_provinces.geojson
  historical-basemaps:  world_<year>.geojson from https://github.com/aourednik/historical-basemaps (GPL-3.0)
"""
import colorsys, hashlib, json, os, re, sys
import topojson as tp
from shapely import force_2d
from shapely.geometry import shape
from shapely.strtree import STRtree

NE, HIST = sys.argv[1], sys.argv[2]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'data', 'history')
os.makedirs(os.path.join(OUT, 'borders'), exist_ok=True)

# ------------------------------------------------------------------ milestones
# key, year shown, source file (None = derived), label, notes
MILESTONES = [
    ('ad1', 1, 'bc1', 'Rome under Augustus', 'The Roman Empire, Han China and the Parthians divide much of the known world.'),
    ('1279', 1279, '1279', 'The Mongol Empire', 'The Mongol khanates at their greatest extent, the year the Song dynasty falls.'),
    ('1492', 1492, '1492', 'Columbus reaches the Americas', 'The fall of Granada and the first Spanish voyage west.'),
    ('1500', 1500, '1500', 'Turn of the 16th century', ''),
    ('1600', 1600, '1600', 'Turn of the 17th century', ''),
    ('1650', 1648, '1650', 'Peace of Westphalia', 'The Holy Roman Empire and Europe after the Thirty Years\' War (map from 1650 data).'),
    ('1700', 1700, '1700', 'Turn of the 18th century', ''),
    ('1783', 1783, '1783', 'Treaty of Paris', 'Britain recognises the independence of the United States.'),
    ('1800', 1800, '1800', 'Turn of the 19th century', 'Napoleonic France on the rise.'),
    ('1815', 1815, '1815', 'Congress of Vienna', 'Post-Napoleonic Europe: the German Confederation and the restored monarchies.'),
    ('1861', 1861, None, 'American Civil War begins', 'Derived from the 1871 map: the Confederacy, a divided Germany and Italy before Venetia and Rome. Approximate.'),
    ('1871', 1870, '1871', 'North German Confederation', 'Prussia leads the north; Bavaria, Württemberg and Baden are still separate (map from 1871 data, before unification).'),
    ('1880', 1880, '1880', 'After German unification', 'The German Empire, proclaimed at Versailles in 1871.'),
    ('1900', 1900, '1900', 'Turn of the 20th century', 'High imperialism: Africa almost entirely partitioned.'),
    ('1914', 1914, '1914', 'Eve of World War I', ''),
    ('1920', 1920, '1920', 'Post-Versailles', 'Europe after the Treaties of Versailles, Saint-Germain and Trianon.'),
    ('1939', 1939, None, 'Eve of World War II', 'Derived from the 1938 map: Germany after the Anschluss, Sudetenland and Bohemia-Moravia; Italy holds Albania. Approximate.'),
    ('1945', 1945, '1945', 'End of World War II', 'Allied occupation zones in Germany, Austria, Korea and Japan.'),
    ('1960', 1960, '1960', 'Year of Africa', 'Seventeen African states gain independence.'),
    ('1989', 1989, None, 'Before the fall of the Berlin Wall', 'The Cold War world: two Germanys, the USSR, Yugoslavia and Czechoslovakia.'),
    ('2000', 2000, None, 'Turn of the 21st century', ''),
    ('now', 2026, None, 'Present day', 'Current borders (Natural Earth).'),
]

# ------------------------------------------------------------------ name clean-up
RENAME = {
    'United Kingdom of Great Britain and Ireland': 'United Kingdom', 'UK': 'United Kingdom', 'Great Britain': 'United Kingdom',
    'Russia': 'Russian Empire', 'French Indochina': 'French Indo-China', 'Netherlands Indies': 'Dutch East Indies',
    'Algeria (FR)': 'Algeria (France)', 'Gold Coast (GB)': 'Gold Coast', 'Habsburg Austria': 'Austrian Empire',
    'Kingdom of Italy': 'Italy', 'Austro-Hungarian Empire': 'Austria-Hungary', 'Austria Hungary': 'Austria-Hungary', 'East Prussia': 'Germany', 'Libya (IT)': 'Libya (Italy)', 'Cyraneica (UK Lybia)': 'Cyrenaica (UK)',
    'Tripolitana (UK Lybia)': 'Tripolitania (UK)', 'Fezzan (Frech Lybia)': 'Fezzan (France)', 'USA': 'United States', 'United States of America': 'United States',
}
# Parts that are really the same state: (overlord, part) -> merged into the overlord.
MERGE_INTO_PARENT = {'USSR', 'Russian Empire', 'Spanish Habsburg', 'Spain'}
MERGE_EXCEPT = {'Spanish Guinea', 'Spanish Morocco', 'Spanish Sahara', 'Rio De Oro', 'Florida (Spain)', 'Luisiana',
                'Viceroyalty of New Granada', 'Viceroyalty of New Spain', 'Viceroyalty of Peru',
                'Viceroyalty of the Río de la Plata', 'United Provinces of the Río de la Plata',
                'Cuba (Spain)', 'Hispaniola (Spain)', 'Milan', 'Naples', 'Sardinia', 'Sicily', 'Franche-Comté', 'Florida',
                'Germany (Soviet)', 'Korea (USSR)', 'Grand Duchy of Finland'}
NOT_A_PARENT = {'3', '(Russian and Japanese claim)', 'Andean hunter-gatherers', 'Papu', 'Gros Ventre'}

# ------------------------------------------------------------------ colours
BASE_COLORS = {
    'United Kingdom': '#e07a8a', 'England': '#e07a8a', 'British East India Company': '#e07a8a',
    'France': '#2f5aa8', 'Spain': '#e3b53b', 'Spanish Habsburg': '#e3b53b', 'Portugal': '#2f8f5b',
    'Netherlands': '#f08a24', 'Belgium': '#b8952a', 'Denmark': '#b03a2e', 'Denmark-Norway': '#b03a2e',
    'Sweden': '#4fa3d9', 'Norway': '#7d3c98', 'Germany': '#5f6b73', 'German Empire': '#5f6b73', 'Prussia': '#5f6b73',
    'Austrian Empire': '#e8d58c', 'Austria-Hungary': '#e8d58c', 'Austria': '#e8d58c', 'Holy Roman Empire': '#e8c97a',
    'Russian Empire': '#3f9b5c', 'USSR': '#c0392b', 'Soviet Union': '#c0392b', 'Russia': '#3f9b5c',
    'Ottoman Empire': '#9a5b2a', 'Turkey': '#9a5b2a', 'Italy': '#7bb661', 'Papal States': '#f4e7a1',
    'United States': '#5b84c4', 'Confederate States': '#8c8c8c', 'Mexico': '#9fc5e8', 'Brazil': '#44b39b',
    'Argentina': '#8cc7ec', 'Chile': '#c6727c', 'Peru': '#d9a35b', 'Colombia': '#e8d36c', 'Canada': '#d96a7c',
    'Empire of Japan': '#c94f7c', 'Japan': '#c94f7c', 'China': '#e5b25d', 'Qing Empire': '#e5b25d', 'Manchu Empire': '#e5b25d',
    'Ming Chinese Empire': '#e5b25d', 'Song Empire': '#e5b25d', 'Han Empire': '#e5b25d', 'Mongol Empire': '#8e6c3a',
    'Great Khanate': '#8e6c3a', 'Roman Empire': '#8b1a1a', 'Parthian Empire': '#b7950b', 'Persia': '#a374c2', 'Iran': '#a374c2',
    'Mughal Empire': '#58a55c', 'India': '#f0a35e', 'Poland': '#d98880', 'Poland-Lithuania': '#d98880',
    'Ethiopia': '#f2d16b', 'Saudi Arabia': '#57a773', 'Egypt': '#d4b483', 'Australia': '#e07a8a', 'Yugoslavia': '#6c7bd1',
    'Czechoslovakia': '#7fb3d5', 'East Germany': '#8a8f96', 'West Germany': '#5f6b73', 'Hungary': '#8fbf73', 'Romania': '#e9c46a',
}


def hashed_color(name):
    h = int(hashlib.md5(name.encode('utf-8')).hexdigest(), 16)
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, 0.52 + (h >> 9) % 18 / 100, 0.38 + (h >> 17) % 25 / 100)
    return '#%02x%02x%02x' % (int(r * 255), int(g * 255), int(b * 255))


def lighten(hexc, t=0.3):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % tuple(int(c + (255 - c) * t) for c in (r, g, b))


# ------------------------------------------------------------------ provinces
order = [g['properties']['id'] for g in json.load(open(os.path.join(ROOT, 'data', 'provinces.topo.json'), encoding='utf-8'))['objects']['provinces']['geometries']]
src = {}
for f in json.load(open(os.path.join(NE, 'ne_10m_admin_1_states_provinces.geojson'), encoding='utf-8'))['features']:
    if not f.get('geometry'):
        continue
    p = f['properties']
    g = shape(f['geometry'])
    if not g.is_valid:
        g = g.buffer(0)
    src[p['adm1_code']] = {'g': g.simplify(0.01), 'a3': p['adm0_a3'], 'c': p['admin'], 'n': p['name'], 'region': p.get('region')}
provs = [dict(src[i], id=i) for i in order]
print(len(provs), 'provinces', flush=True)


def by(pred):
    return [i for i, p in enumerate(provs) if pred(p)]


# ------------------------------------------------------------------ historical -> province owners
parents = {}


def clean(name):
    name = (name or '').strip()
    return RENAME.get(name, name)


def from_file(fname):
    feats = json.load(open(os.path.join(HIST, f'world_{fname}.geojson'), encoding='utf-8'))['features']
    geoms, names, par = [], [], {}
    for f in feats:
        p = f['properties']
        n, s = clean(p.get('NAME')), clean(p.get('SUBJECTO'))
        if not n or not f.get('geometry'):
            continue
        if s and s != n and s not in NOT_A_PARENT:
            if s in MERGE_INTO_PARENT and n not in MERGE_EXCEPT:
                n = s
            else:
                parents.setdefault(n, s)
                par[n] = s
        g = force_2d(shape(f['geometry']))
        if not g.is_valid:
            g = g.buffer(0)
        if g.is_empty:
            continue
        geoms.append(g)
        names.append(n)
    tree = STRtree(geoms)
    owners = []
    for p in provs:
        area = p['g'].area
        if area == 0:
            owners.append(None)
            continue
        cover = {}
        for k in tree.query(p['g']):
            a = geoms[k].intersection(p['g']).area if geoms[k].intersects(p['g']) else 0
            if a:
                cover[names[k]] = cover.get(names[k], 0) + a
        best = max(cover.items(), key=lambda kv: kv[1], default=(None, 0))
        owners.append(best[0] if best[1] >= 0.2 * area else None)
    return owners, geoms, names, par


SUFFIX_PARENT = {'UK': 'United Kingdom', 'GB': 'United Kingdom', 'US': 'United States', 'USA': 'United States', 'United States of America': 'United States',
                 'France': 'France', 'Portugal': 'Portugal', 'Spain': 'Spain', 'Italy': 'Italy', 'Belgium': 'Belgium',
                 'Netherlands': 'Netherlands', 'South Africa': 'South Africa', 'Morocco': 'Morocco', 'Soviet': 'USSR',
                 'USSR': 'USSR', 'British Raj': 'United Kingdom', 'Japan': 'Empire of Japan', 'Dutch': 'Netherlands'}


def suffix_parents(owners, par):
    out = dict(par)
    for n in set(o for o in owners if o):
        m = re.search(r'\(([^)]+)\)\s*$', n)
        if n not in out and m and m.group(1) in SUFFIX_PARENT:
            out[n] = SUFFIX_PARENT[m.group(1)]
    return {n: v for n, v in out.items() if n in set(owners)}


def modern():
    names = {'SRB': 'Serbia', 'SWZ': 'Eswatini', 'MKD': 'North Macedonia', 'CZE': 'Czechia', 'SDS': 'South Sudan',
             'CIV': "Côte d'Ivoire", 'GNB': 'Guinea-Bissau', 'BHS': 'Bahamas', 'PSX': 'Palestine', 'HKG': 'China',
             'MAC': 'China', 'ALD': 'Finland', 'ESB': 'United Kingdom', 'KAB': 'Kazakhstan', 'KAS': 'India',
             'IOA': 'Australia', 'ATC': 'Australia', 'CSI': 'Australia', 'USA': 'United States', 'RUS': 'Russia',
             'CHN': 'China', 'ATA': None, 'PGA': None, 'COD': 'DR Congo', 'COG': 'Congo', 'TLS': 'Timor-Leste'}
    return [names.get(p['a3'], p['c']) if p['a3'] in names else p['c'] for p in provs]


def apply(owners, rules):
    out = list(owners)
    for idx, to in rules:
        for i in idx:
            out[i] = to
    return out


a3in = lambda *codes: by(lambda p: p['a3'] in codes)
named = lambda a3, *names: by(lambda p: p['a3'] == a3 and p['n'] in names)
region = lambda a3, *regs: by(lambda p: p['a3'] == a3 and p['region'] in regs)


def derive_1989(now):
    east = ['Brandenburg', 'Berlin', 'Mecklenburg-Vorpommern', 'Sachsen', 'Sachsen-Anhalt', 'Thüringen']
    return apply(now, [
        (a3in('RUS', 'UKR', 'BLR', 'EST', 'LVA', 'LTU', 'MDA', 'GEO', 'ARM', 'AZE', 'KAZ', 'UZB', 'TKM', 'KGZ', 'TJK', 'KAB'), 'Soviet Union'),
        (a3in('SRB', 'HRV', 'SVN', 'BIH', 'MKD', 'MNE', 'KOS'), 'Yugoslavia'),
        (a3in('CZE', 'SVK'), 'Czechoslovakia'),
        (a3in('DEU'), 'West Germany'), (named('DEU', *east), 'East Germany'),
        (a3in('YEM'), 'North Yemen'), (named('YEM', 'Abyan', 'Al Mahrah', 'Hadramawt', 'Lahij', 'Shabwah', '`Adan', "Al Dali'"), 'South Yemen'),
        (a3in('NAM'), 'South West Africa (South Africa)'), (a3in('ERI'), 'Ethiopia'), (a3in('SDS'), 'Sudan'),
        (a3in('TLS'), 'Indonesia'), (a3in('SOL'), 'Somalia'), (a3in('SAH'), 'Western Sahara (Morocco)'),
        (a3in('HKG'), 'Hong Kong (UK)'), (a3in('MAC'), 'Macau (Portugal)'), (a3in('PLW', 'MHL', 'FSM'), 'Pacific Islands Trust (US)'),
        (a3in('PSX'), 'Israel'),
    ])


def derive_2000(now):
    return apply(now, [
        (a3in('SRB', 'MNE', 'KOS'), 'Yugoslavia'), (a3in('SDS'), 'Sudan'), (a3in('TLS'), 'East Timor (UN)'),
        (a3in('SOL'), 'Somalia'),
    ])


def derive_1861(b1871):
    ger = lambda *n: named('DEU', *n)
    rules = [
        # Confederacy, June 1861; Alaska is still Russian
        (named('USA', 'South Carolina', 'Mississippi', 'Florida', 'Alabama', 'Georgia', 'Louisiana', 'Texas', 'Virginia',
               'Arkansas', 'North Carolina', 'Tennessee', 'West Virginia'), 'Confederate States'),
        (named('USA', 'Alaska'), 'Russian Empire'),
        # The German Confederation, before Prussia's wars
        ([i for i, o in enumerate(b1871) if o in ('Germany', 'German Empire', 'North German Confederation')], 'Prussia'),
        ([i for i in a3in('DEU') if b1871[i] not in ('North German Confederation', 'Germany', 'German Empire', 'Bavaria', None)], 'Prussia'),
        (ger('Bayern'), 'Bavaria'), (ger('Sachsen'), 'Saxony'), (ger('Baden-Württemberg'), 'Württemberg and Baden'),
        (ger('Niedersachsen', 'Bremen'), 'Hanover'), (ger('Hessen'), 'Hesse'), (ger('Thüringen'), 'Thuringian states'),
        (ger('Schleswig-Holstein', 'Hamburg'), 'Denmark'), (ger('Mecklenburg-Vorpommern'), 'Mecklenburg'),
        (named('FRA', 'Bas-Rhin', 'Haut-Rhin', 'Moselle'), 'France'),
        # Italy before Venetia (1866) and Rome (1870)
        (region('ITA', 'Veneto', 'Friuli-Venezia Giulia'), 'Austrian Empire'), (region('ITA', 'Lazio'), 'Papal States'),
        ([i for i, o in enumerate(b1871) if o == 'Austria-Hungary'], 'Austrian Empire'),
        ([i for i, o in enumerate(b1871) if o == 'Canada'], 'British North America (UK)'),
    ]
    out = apply(b1871, rules)
    parents.setdefault('British North America (UK)', 'United Kingdom')
    return out


def derive_1939(b1938):
    cz = [i for i, o in enumerate(b1938) if o == 'Czechoslovakia']
    slovakia = [i for i in cz if provs[i]['a3'] == 'SVK']
    ruthenia = [i for i in cz if provs[i]['a3'] == 'UKR']
    bohemia = [i for i in cz if provs[i]['a3'] == 'CZE']
    return apply(b1938, [
        (a3in('AUT'), 'Germany'), (bohemia, 'Germany'), (slovakia, 'Slovakia'), (ruthenia, 'Hungary'),
        (a3in('ALB'), 'Italy'), (named('LTU', 'Klaipedos'), 'Germany'),
    ])


# Obvious errors in the source data (province picks by modern country).
FIXES = {
    '1938': lambda o: apply(o, [(a3in('KHM'), 'French Indo-China'), (a3in('VNM'), 'French Indo-China'), (a3in('LAO'), 'French Indo-China'),
                                (a3in('ISR', 'PSX'), 'Mandatory Palestine (GB)'), (a3in('IND', 'PAK', 'BGD'), 'British Raj')]),
}

# ------------------------------------------------------------------ build
snapshots, built = [], {}
now = modern()
for key, year, fname, label, notes in MILESTONES:
    print('building', key, flush=True)
    geoms = names = None
    par = {}
    if fname:
        owners, geoms, names, par = from_file(fname)
        if key in FIXES or fname in FIXES:
            owners = FIXES.get(key, FIXES.get(fname))(owners)
    elif key == 'now':
        owners = now
    elif key == '2000':
        owners = derive_2000(now)
    elif key == '1989':
        owners = derive_1989(now)
    elif key == '1861':
        b, _, _, par = from_file('1871')
        owners = derive_1861(b)
        par = dict(par, **{'British North America (UK)': 'United Kingdom'})
    elif key == '1939':
        b, _, _, par = from_file('1938')
        owners = derive_1939(FIXES['1938'](b))
    built[key] = owners
    for i, p in enumerate(provs):  # Antarctica stays blank
        if p['a3'] == 'ATA':
            owners[i] = None
    snapshots.append({'key': key, 'year': year, 'label': label, 'notes': notes, 'owners': owners, 'parents': suffix_parents(owners, par),
                      'source': f'historical-basemaps world_{fname}' if fname else ('Natural Earth' if key in ('now', '2000', '1989') else 'derived')})
    # reference overlay with the true historical borders
    if geoms:
        fc = {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'geometry': g.__geo_interface__, 'properties': {'n': n}} for g, n in zip(geoms, names)]}
        t = tp.Topology(fc, object_name='b', prequantize=True, toposimplify=0.04)
        with open(os.path.join(OUT, 'borders', key + '.json'), 'w', encoding='utf-8') as fh:
            fh.write(t.to_json())

# nation registry
nation_names = []
for s in snapshots:
    for o in s['owners']:
        if o and o not in nation_names:
            nation_names.append(o)
idx = {n: i for i, n in enumerate(nation_names)}


def color_of(n):
    if n in BASE_COLORS:
        return BASE_COLORS[n]
    par = parents.get(n)
    if par in BASE_COLORS:
        return lighten(BASE_COLORS[par], 0.32)
    return hashed_color(n)


atlas = {
    'format': 'alt-history-atlas/history', 'version': 1,
    'provIds': order,
    'nations': [{'name': n, 'color': color_of(n), **({'parent': parents[n]} if n in parents else {})} for n in nation_names],
    'snapshots': [{**{k: v for k, v in s.items() if k not in ('owners', 'parents')},
                   'parents': {str(idx[n] + 1): v for n, v in s['parents'].items()},
                   'owners': [idx[o] + 1 if o else 0 for o in s['owners']]} for s in snapshots],
}
with open(os.path.join(OUT, 'atlas.json'), 'w', encoding='utf-8') as fh:
    json.dump(atlas, fh, ensure_ascii=False, separators=(',', ':'))
print(len(nation_names), 'nations;', os.path.getsize(os.path.join(OUT, 'atlas.json')) // 1024, 'KB')

# summary for checking
with open(os.path.join(OUT, '..', '..', 'tools', 'cache', 'history_summary.txt'), 'w', encoding='utf-8') as fh:
    for s in snapshots:
        cnt = {}
        for i, o in enumerate(s['owners']):
            if o:
                cnt.setdefault(o, set()).add(provs[i]['a3'])
        fh.write(f"== {s['key']}\n")
        for o, a3s in sorted(cnt.items(), key=lambda kv: -len(kv[1])):
            fh.write(f"  {o}: {' '.join(sorted(a3s))}\n")
