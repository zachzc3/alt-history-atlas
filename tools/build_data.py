"""Build the map data in data/ from Natural Earth GeoJSON (public domain).

Usage:
  python tools/build_data.py <folder containing
      ne_10m_admin_1_states_provinces.geojson and ne_50m_lakes.geojson>

Download those from https://github.com/nvkelso/natural-earth-vector/tree/master/geojson

Writes:
  data/provinces.topo.json  TopoJSON, object "provinces"; properties:
                            id (adm1 code), n (name), c (country), a3 (country code), t (type)
  data/lakes.geo.json       GeoJSON of large lakes, drawn in water colour on top
"""
import json, os, sys
import topojson as tp
from shapely.geometry import shape, mapping

TOLERANCE = 0.015  # degrees; smaller = more detail, bigger file

src = sys.argv[1]
outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
os.makedirs(outdir, exist_ok=True)


def load(name):
    with open(os.path.join(src, name), encoding='utf-8') as f:
        return json.load(f)['features']


provs = []
for f in load('ne_10m_admin_1_states_provinces.geojson'):
    p = f['properties']
    if not f.get('geometry'):
        continue
    provs.append({
        'type': 'Feature',
        'geometry': f['geometry'],
        'properties': {
            'id': p['adm1_code'],
            'n': p.get('name') or p.get('name_en') or p.get('admin'),
            'c': p['admin'],
            'a3': p['adm0_a3'],
            't': p.get('type_en') or '',
        },
    })

print(f'{len(provs)} provinces; building topology...', flush=True)
topo = tp.Topology({'type': 'FeatureCollection', 'features': provs},
                   object_name='provinces', prequantize=True, toposimplify=TOLERANCE)
path = os.path.join(outdir, 'provinces.topo.json')
with open(path, 'w', encoding='utf-8') as f:
    f.write(topo.to_json())
print('wrote', path, os.path.getsize(path) // 1024, 'KB')


def rnd(o):
    if isinstance(o, float):
        return round(o, 3)
    if isinstance(o, (list, tuple)):
        return [rnd(x) for x in o]
    return o


lakes = []
for f in load('ne_50m_lakes.geojson'):
    if f['properties'].get('scalerank', 9) <= 3:
        g = shape(f['geometry']).simplify(TOLERANCE, preserve_topology=True)
        m = mapping(g)
        lakes.append({'type': 'Feature', 'properties': {}, 'geometry': {'type': m['type'], 'coordinates': rnd(m['coordinates'])}})
path = os.path.join(outdir, 'lakes.geo.json')
with open(path, 'w', encoding='utf-8') as f:
    json.dump({'type': 'FeatureCollection', 'features': lakes}, f, separators=(',', ':'))
print('wrote', path, os.path.getsize(path) // 1024, 'KB')
