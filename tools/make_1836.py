"""Compose world_1836.geojson, a source map historical-basemaps does not have.

It starts from world_1815, takes the Americas, the Low Countries and a few others from world_1871, and applies what
had changed by the end of 1836 with Natural Earth provinces or short outlines. Approximate, like its sources.
build_history.py (and Empire Revival's build_true.py) then read it like any other year.

Usage: python tools/make_1836.py <natural-earth folder> <historical-basemaps folder>
Writes world_1836.geojson into the historical-basemaps folder (a derivative of that data, GPL-3.0).
"""
import json, os, sys
import shapely
from shapely.geometry import Polygon, box, mapping, shape
from shapely.ops import unary_union

NE, HIST = sys.argv[1], sys.argv[2]
load = lambda p: json.load(open(p, encoding='utf-8'))


def polys(g):
    """Only the areas of g, made valid."""
    g = shapely.force_2d(g)
    if not g.is_valid:
        g = shapely.make_valid(g)
    return unary_union([p for p in getattr(g, 'geoms', [g]) if p.geom_type in ('Polygon', 'MultiPolygon')]).buffer(0)


def read(year):
    return [[(f['properties'].get('NAME') or '').strip(), (f['properties'].get('SUBJECTO') or '').strip(), polys(shape(f['geometry']))]
            for f in load(os.path.join(HIST, f'world_{year}.geojson'))['features'] if f.get('geometry')]


world = [f for f in read('1815') if f[0]]
later = read('1871')
P = [(f['properties']['adm0_a3'], f['properties']['name'], polys(shape(f['geometry'])).simplify(0.005))
     for f in load(os.path.join(NE, 'ne_10m_admin_1_states_provinces.geojson'))['features'] if f.get('geometry')]


def prov(a3, *names):
    got = [(n, g) for a, n, g in P if a == a3 and (not names or n in names)]
    assert got and (not names or set(names) == {n for n, _ in got}), (a3, set(names) - {n for n, _ in got})
    return unary_union([g for _, g in got])


def old(*names):
    """Land of these states in 1815 (as the map stands now)."""
    got = [g for n, _, g in world if n in names]
    assert got, names
    return unary_union(got)


def y1871(*names):
    got = [g for n, _, g in later if n in names]
    assert got, names
    return unary_union(got)


def trim(g, cut, w=0.06):
    """Drop the narrow slivers a cut leaves along its edge, where two sources draw one border differently."""
    rest = g.difference(g.buffer(-w).buffer(w * 1.1))
    thin = [q for q in getattr(rest, 'geoms', [rest]) if not q.is_empty and q.distance(cut) < 1e-6]
    return g.difference(unary_union(thin)) if thin else g


def blank(g):
    for f in world:
        if f[2].intersects(g):
            f[2] = polys(trim(polys(f[2].difference(g)), g))


def put(name, g, subject=''):
    g = polys(g)
    assert not g.is_empty, name
    blank(g)
    world.append([name, subject or name, g])


def drop(*names):
    assert set(names) <= {f[0] for f in world}, names
    world[:] = [f for f in world if f[0] not in names]


UK = 'United Kingdom'
# ------------------------------------------------------------------ the Americas
new_spain = old('Viceroyalty of New Spain')
us = unary_union([old('United States'), old('Florida (Spain)')])   # Florida: 1821
canada = old('Canada')
paraguay = old('Paraguay')
hispaniola = unary_union([old('Haiti'), prov('DOM')])
drop('Viceroyalty of New Spain', 'Viceroyalty of New Granada', 'Viceroyalty of Peru', 'Viceroyalty of Brazil', 'Guiana', 'Mayas',
     'United Provinces of the Río de la Plata', 'Florida (Spain)', 'United States', 'Canada', 'Paraguay')
put('Haiti', hispaniola)   # ruled the whole island 1822-44
put(UK, prov('BLZ'))
put('Mexico', unary_union([new_spain.intersection(box(-130, 22, -80, 43)), y1871('Mexico'), y1871('Mayas').difference(prov('BLZ'))]))
put('Federal Republic of Central America', y1871('Guatemala', 'Honduras', 'El Salvador', 'Nicaragua', 'Costa Rica'))   # 1823-40
put('Republic of New Granada', y1871('Colombia'))
put('Venezuela', y1871('Venezuela'))
put('Ecuador', y1871('Ecuador'))
put('Peru–Bolivian Confederation', y1871('Peru', 'Bolivia'))   # proclaimed 28 October 1836
put('Chile', y1871('Chile'))
put('Argentina', y1871('Argentina'))
put('Uruguay', y1871('Uruguay'))
put('Empire of Brazil', y1871('Kingdom of Brazil'))
put('Paraguay', paraguay.difference(y1871('Kingdom of Brazil', 'Argentina')))
put('British Guiana', y1871('British Guiana'), UK)
put('Dutch Guiana', y1871('Dutch Guiana'), 'Netherlands')
put('French Guiana', y1871('French Guiana'), 'France')

# Oregon Country: west of the continental divide, 42° to 54°40' N, shared by Britain and the United States from 1818
OREGON = Polygon([(-108.9, 42.0), (-108.9, 42.35), (-109.6, 43.2), (-110.0, 44.0), (-110.8, 44.4), (-111.5, 44.6), (-112.8, 44.4), (-113.5, 45.1),
                  (-113.9, 45.7), (-113.0, 45.9), (-112.4, 46.3), (-112.5, 47.2), (-113.0, 48.0), (-113.9, 49.0), (-114.7, 50.0), (-115.6, 51.0),
                  (-116.5, 51.8), (-117.4, 52.4), (-118.3, 52.9), (-119.5, 53.5), (-120.4, 54.2), (-121.0, 54.67), (-130.7, 54.67), (-136, 54.67),
                  (-136, 42.0)])
put('United States', us)
put('British North America (UK)', canada, UK)
put('Oregon Country', unary_union([us, canada]).intersection(OREGON))

# The Republic of Texas as it claimed itself: today's Texas, up the Rio Grande to its source, north to the 42nd parallel, back to
# the source of the Arkansas, along that river to the 100th meridian and south to the Red River. Rivers follow their main towns.
CLAIM = Polygon([(-106.53, 31.78), (-106.75, 32.3), (-107.0, 33.0), (-106.9, 33.6), (-106.9, 34.2), (-106.65, 35.1), (-106.3, 35.6), (-106.05, 36.05),
                 (-105.75, 36.5), (-105.75, 37.0), (-105.85, 37.5), (-106.35, 37.68), (-107.0, 37.7), (-107.4, 37.8), (-107.4, 42.0), (-106.3, 42.0),
                 (-106.3, 39.25), (-106.0, 38.53), (-105.24, 38.44), (-104.6, 38.27), (-103.54, 38.0), (-102.62, 38.09), (-101.5, 38.0),
                 (-100.87, 37.97), (-100.0, 37.75), (-100.0, 34.56), (-100.0, 32.0), (-104.0, 31.0)])
texas = unary_union([prov('USA', 'Texas'), CLAIM]).buffer(0.01).buffer(-0.01)
# scraps of New Spain left east of the claim belong to the United States (the Adams-Onís line of 1819)
east = old('Mexico').difference(texas).intersection(unary_union([box(-106.3, 37.5, -90, 43), box(-100.0, 29.5, -90, 43)])).difference(y1871('Mexico'))
put('United States', unary_union([old('United States'), east]))
# and world_1815 runs the United States too far west below the 42nd parallel
put('Mexico', unary_union([old('Mexico'), old('United States').intersection(box(-112, 37, -107.3, 42))]))
put('Republic of Texas', texas)

# ------------------------------------------------------------------ Europe
put('Belgium', y1871('Belgium'))          # 1830
put('Netherlands', y1871('Netherlands'))
cyclades = prov('GRC', 'Notio Aigaio').intersection(box(23, 36, 26.15, 38.5))
put('Greece', unary_union([prov('GRC', 'Stereá Elláda', 'Attiki', 'Peloponnisos', 'Dytiki Ellada'), cyclades]))   # the kingdom of 1832
put('Ionian Islands (UK)', prov('GRC', 'Ionioi Nisoi'), UK)
put('Russian Empire', unary_union([prov('MDA'), prov('ARM'), prov('AZE'),   # Bessarabia 1812; the Caucasus by 1813 and 1828
                                   unary_union([g for a, n, g in P if a == 'GEO' and n != 'Ajaria']),
                                   old('Ottoman Empire').intersection(prov('UKR'))]))
blank(box(49, 40.5, 53, 46).intersection(old('Persia')))   # a stray scrap on the far shore of the Caspian

# ------------------------------------------------------------------ the Middle East and Africa
put('Ottoman Empire', old('Tripolitania', 'Cyrenaica'))   # direct rule again from 1835
drop('Tripolitania', 'Cyrenaica')
sudan = y1871('Egypt').intersection(prov('SDN')).difference(prov('SDN', 'Central Darfur', 'Southern Darfur', 'Western Darfur', 'Eastern Darfur', 'North Darfur'))
hejaz = old('Ottoman Empire').intersection(prov('SAU')).intersection(box(30, 10, 45, 35))
syria = unary_union([old('Ottoman Empire').intersection(unary_union([prov(a) for a in ('SYR', 'LBN', 'ISR', 'PSX', 'JOR')])),
                     prov('TUR', 'Adana', 'Mersin', 'Osmaniye', 'Hatay'), prov('GRC', 'Kriti')])
# Muhammad Ali's Egypt: Sudan from 1821, Crete from 1830, Syria and Cilicia from 1831-33, and the Hejaz
put('Egypt', unary_union([old('Egypt'), sudan, hejaz, syria]), 'Ottoman Empire')
algiers = old('Algiers')
drop('Algiers')
west = box(-3, 25, 4.6, 38)
put('Emirate of Abdelkader', algiers.intersection(west))
put('Beylik of Constantine', algiers.difference(west))   # Ahmed Bey, until 1837
put('Algeria (France)', prov('DZA', 'Alger', 'Oran', 'Mostaganem', 'Annaba', 'Béjaïa'), 'France')
put('Cape Colony', unary_union([old('Cape Colony'), old('Dutch East Indies').intersection(box(10, -40, 40, -20))]), UK)
put('Merina Kingdom', unary_union([old('Merina Kingdom'), y1871('Imerina')]))
put('Liberia', y1871('Liberia'))
put('Gambia', y1871('Gambia'), UK)

# ------------------------------------------------------------------ Asia and Oceania
EIC = 'British East India Company'
marathas = old('Maratha Confederacy')      # broken up in 1818
drop('Maratha Confederacy')
put(EIC, unary_union([marathas.difference(unary_union([prov('PAK'), prov('KAS')])), old('Assam', 'Arakan'),   # Assam and Arakan: 1826
                      prov('IND', 'Assam', 'Meghalaya'), prov('MMR', 'Rakhine', 'Mon', 'Tanintharyi')]))
drop('Assam', 'Arakan')
SUTLEJ = Polygon([(73.0, 29.9), (73.9, 30.3), (74.55, 30.95), (74.95, 31.17), (75.8, 30.98), (76.5, 31.0), (76.5, 31.4), (77.1, 31.5), (77.6, 32.3),
                  (76.5, 33.5), (73.0, 33.5)])
put('Sikh Empire', unary_union([prov('PAK', 'Punjab', 'F.C.T.', 'K.P.', 'Azad Kashmir'), prov('IND', 'Jammu and Kashmir', 'Ladakh'),
                                prov('IND', 'Punjab', 'Himachal Pradesh').intersection(SUTLEJ)]))
put('Sindh', prov('PAK', 'Sind'))
put('Khanate of Kalat', prov('PAK', 'Baluchistan'))
put('Annam', old('Annam', 'Cochin China'))
drop('Cochin China')
blank(prov('IDN'))
put('Dutch East Indies', y1871('Netherlands Indies').difference(unary_union([prov('IDN', 'Aceh', 'Bali', 'Papua', 'Papua Barat'), prov('TLS')])), 'Netherlands')
put('Aceh', prov('IDN', 'Aceh'))
put('Bali', prov('IDN', 'Bali'))
put('Portuguese Timor', prov('TLS'), 'Portugal')
put('Manchu Empire', prov('TWN'))
drop('New South Wales')
blank(prov('AUS'))
sa = box(132, -39, 141, -26)
main = unary_union([prov('AUS', n) for n in ('Northern Territory', 'Queensland', 'New South Wales', 'Victoria', 'South Australia', 'Australian Capital Territory')])
put('New South Wales (UK)', main.difference(sa), UK)
put('South Australia (UK)', main.intersection(sa), UK)   # proclaimed 28 December 1836
put('Western Australia (UK)', prov('AUS', 'Western Australia'), UK)
put("Van Diemen's Land (UK)", prov('AUS', 'Tasmania'), UK)

# one feature per state, so each is matched as a whole
out = {}
for n, s, g in world:
    if not g.is_empty:
        key = {'United Kingdom of Great Britain and Ireland': UK}.get(n, n)
        out.setdefault(key, [s if s != n else key, []])[1].append(g)
fc = {'type': 'FeatureCollection', 'features': [
    {'type': 'Feature', 'properties': {'NAME': n, 'SUBJECTO': s}, 'geometry': mapping(polys(unary_union(gs)))} for n, (s, gs) in out.items()]}
with open(os.path.join(HIST, 'world_1836.geojson'), 'w', encoding='utf-8') as fh:
    json.dump(fc, fh, ensure_ascii=False)
print(len(out), 'states;', 'Texas', round(texas.area, 1), 'sq deg')
