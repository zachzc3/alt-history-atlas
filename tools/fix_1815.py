"""Correct plain errors in historical-basemaps' world_1815.geojson, in place. Safe to run twice.

- The United Kingdom of the Netherlands has a shape but a blank name, and Belgium, its southern half from 1815 to 1830,
  is a separate piece of the Austrian Empire. Both become one "Netherlands".
- The eastern Cape is labelled Dutch East Indies; Britain had held the whole Cape Colony since 1806.

Run before make_1836.py, build_history.py and Empire Revival's build_true.py, which all read the file.
Usage: python tools/fix_1815.py <historical-basemaps folder>
"""
import json, os, sys
from shapely.geometry import MultiPolygon, box, mapping, shape
from shapely.ops import unary_union

path = os.path.join(sys.argv[1], 'world_1815.geojson')
data = json.load(open(path, encoding='utf-8'))
feats = [f for f in data['features'] if f.get('geometry')]
name = lambda f: (f['properties'].get('NAME') or '').strip()


def cut(owner, area):
    """Take the pieces of `owner` that lie inside `area` off it, and return them."""
    got = []
    for f in [f for f in feats if name(f) == owner]:
        parts = list(getattr(shape(f['geometry']), 'geoms', [shape(f['geometry'])]))
        mine = [p for p in parts if area.contains(p)]
        if mine:
            got += mine
            rest = [p for p in parts if not area.contains(p)]
            if rest:
                f['geometry'] = mapping(MultiPolygon(rest))
            else:
                data['features'].remove(f); feats.remove(f)
    return got


def give(f, pieces):
    f['geometry'] = mapping(unary_union([shape(f['geometry']).buffer(0)] + [p.buffer(0) for p in pieces]).buffer(0.002).buffer(-0.002))


belgium = cut('Austrian Empire', box(2, 49, 7, 52))
if belgium:
    dutch = next(f for f in feats if not name(f) and f['properties'].get('SUBJECTO') == 'United Kingdom of Netherlands')
    dutch['properties'].update(NAME='Netherlands', SUBJECTO='Netherlands')
    give(dutch, belgium)
cape = cut('Dutch East Indies', box(15, -36, 30, -28))
if cape:
    give(next(f for f in feats if name(f) == 'Cape Colony'), cape)
for f in feats:
    if name(f) == 'Dutch East Indies':
        f['properties']['SUBJECTO'] = 'Netherlands'
    elif name(f) == 'Cape Colony':
        f['properties']['SUBJECTO'] = 'United Kingdom'
with open(path, 'w', encoding='utf-8') as fh:
    json.dump(data, fh, ensure_ascii=False)
print('Belgium pieces moved:', len(belgium), '; Cape pieces moved:', len(cape))
