"""List geoBoundaries levels (and unit counts) available for a set of countries."""
import json, sys, urllib.request


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


for iso in sys.argv[1:]:
    row = []
    for lvl in ['ADM1', 'ADM2', 'ADM3', 'ADM4']:
        try:
            meta = json.loads(get(f'https://www.geoboundaries.org/api/current/gbOpen/{iso}/{lvl}/'))
            row.append(f"{lvl}={meta.get('admUnitCount')}({meta.get('boundaryCanonical')})")
        except Exception as e:
            row.append(f'{lvl}=n/a')
    print(iso, ' '.join(row), flush=True)
