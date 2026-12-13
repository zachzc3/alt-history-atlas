"""Download geoBoundaries (gbOpen, simplified) layers + Natural Earth countries into tools/cache/.

Usage: python tools/fetch_admin.py            (downloads everything in WANT)
"""
import json, os, sys, urllib.request

WANT = {
    'POL': ['ADM2'], 'TUR': ['ADM2'], 'ZAF': ['ADM2'],
    'USA': ['ADM2'], 'CAN': ['ADM2', 'ADM3'], 'FRA': ['ADM3', 'ADM4'], 'DEU': ['ADM3'],
    'IND': ['ADM2', 'ADM3'], 'BRA': ['ADM2'], 'MEX': ['ADM2'], 'RUS': ['ADM2'], 'CHN': ['ADM2'],
    'AUS': ['ADM2'], 'ITA': ['ADM4'], 'ESP': ['ADM3'], 'JPN': ['ADM2'], 'IDN': ['ADM2'],
}
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
os.makedirs(CACHE, exist_ok=True)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def main():
    only = sys.argv[1:]
    for iso, levels in WANT.items():
        if only and iso not in only:
            continue
        for lvl in levels:
            out = os.path.join(CACHE, f'{iso}_{lvl}.geojson')
            if os.path.exists(out):
                continue
            meta = json.loads(get(f'https://www.geoboundaries.org/api/current/gbOpen/{iso}/{lvl}/'))
            data = get(meta['simplifiedGeometryGeoJSON'])
            with open(out, 'wb') as f:
                f.write(data)
            print(iso, lvl, meta.get('admUnitCount'), len(data) // 1024, 'KB', flush=True)
    out = os.path.join(CACHE, 'ne_50m_admin_0_countries.geojson')
    if not os.path.exists(out):
        data = get('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson')
        with open(out, 'wb') as f:
            f.write(data)
        print('ne countries', len(data) // 1024, 'KB')


main()
