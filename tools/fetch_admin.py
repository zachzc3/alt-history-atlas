"""Download geoBoundaries (gbOpen, simplified) layers + Natural Earth countries into tools/cache/.

Usage: python tools/fetch_admin.py            (downloads everything in WANT)
"""
import json, os, sys, urllib.request

WANT = {
    'USA': ['ADM2'], 'CAN': ['ADM2', 'ADM3'], 'FRA': ['ADM3', 'ADM4'], 'DEU': ['ADM3'],
    'IND': ['ADM2', 'ADM3'], 'BRA': ['ADM2'], 'MEX': ['ADM2'], 'RUS': ['ADM2'], 'CHN': ['ADM2'],
    'AUS': ['ADM2'], 'ITA': ['ADM4'], 'ESP': ['ADM3'], 'JPN': ['ADM2'], 'IDN': ['ADM2'],
    'IRL': ['ADM2'],
    'PRT': ['ADM2'],
    'NLD': ['ADM2'],
    'BEL': ['ADM3'],
    'CHE': ['ADM2'],
    'AUT': ['ADM2'],
    'POL': ['ADM2'],
    'CZE': ['ADM2'],
    'SVK': ['ADM2'],
    'HUN': ['ADM2'],
    'ROU': ['ADM2'],
    'BGR': ['ADM2'],
    'GRC': ['ADM3'],
    'SRB': ['ADM2'],
    'HRV': ['ADM2'],
    'BIH': ['ADM3'],
    'UKR': ['ADM2'],
    'BLR': ['ADM2'],
    'LTU': ['ADM2'],
    'LVA': ['ADM2'],
    'EST': ['ADM2'],
    'SWE': ['ADM2'],
    'NOR': ['ADM2'],
    'FIN': ['ADM2'],
    'DNK': ['ADM2'],
    'TUR': ['ADM2'],
    'IRN': ['ADM2'],
    'IRQ': ['ADM2'],
    'SYR': ['ADM2'],
    'SAU': ['ADM2'],
    'EGY': ['ADM2'],
    'MAR': ['ADM2'],
    'DZA': ['ADM3'],
    'NGA': ['ADM2'],
    'ETH': ['ADM3'],
    'KEN': ['ADM2'],
    'TZA': ['ADM2'],
    'ZAF': ['ADM3'],
    'COD': ['ADM2'],
    'AGO': ['ADM2'],
    'PAK': ['ADM3'],
    'BGD': ['ADM3'],
    'AFG': ['ADM2'],
    'VNM': ['ADM2'],
    'THA': ['ADM2'],
    'PHL': ['ADM3'],
    'KOR': ['ADM2'],
    'MMR': ['ADM3'],
    'MYS': ['ADM2'],
    'KAZ': ['ADM2'],
    'UZB': ['ADM2'],
    'MNG': ['ADM2'],
    'ARG': ['ADM2'],
    'COL': ['ADM2'],
    'PER': ['ADM2'],
    'CHL': ['ADM3'],
    'VEN': ['ADM2'],
    'BOL': ['ADM3'],
    'ECU': ['ADM2'],
    'NZL': ['ADM2'],
    'SDN': ['ADM2'],
    # Dec 2026: 74 more countries
    'GHA': ['ADM2'],
    'MOZ': ['ADM3'],
    'YEM': ['ADM2'],
    'NPL': ['ADM3'],
    'MDG': ['ADM2'],
    'CMR': ['ADM3'],
    'CIV': ['ADM3'],
    'PRK': ['ADM2'],
    'TWN': ['ADM2'],
    'NER': ['ADM3'],
    'LKA': ['ADM3'],
    'BFA': ['ADM3'],
    'MLI': ['ADM3'],
    'MWI': ['ADM3'],
    'ZMB': ['ADM2'],
    'GTM': ['ADM2'],
    'KHM': ['ADM2'],
    'SEN': ['ADM3'],
    'TCD': ['ADM2'],
    'ZWE': ['ADM2'],
    'GIN': ['ADM3'],
    'RWA': ['ADM3'],
    'BEN': ['ADM3'],
    'TUN': ['ADM2'],
    'BDI': ['ADM2'],
    'CUB': ['ADM2'],
    'HTI': ['ADM3'],
    'SDS': ['ADM2'],
    'DOM': ['ADM2'],
    'SOM': ['ADM2'],
    'JOR': ['ADM2'],
    'HND': ['ADM2'],
    'TJK': ['ADM2'],
    'ISR': ['ADM2'],
    'PNG': ['ADM3'],
    'TGO': ['ADM2'],
    'SLE': ['ADM3'],
    'LAO': ['ADM2'],
    'PRY': ['ADM2'],
    'LBN': ['ADM2'],
    'NIC': ['ADM2'],
    'KGZ': ['ADM2'],
    'SLV': ['ADM2'],
    'ERI': ['ADM2'],
    'TKM': ['ADM2'],
    'COG': ['ADM2'],
    'CRI': ['ADM3'],
    'OMN': ['ADM2'],
    'LBR': ['ADM2'],
    'CAF': ['ADM3'],
    'MRT': ['ADM2'],
    'PAN': ['ADM3'],
    'KWT': ['ADM2'],
    'GEO': ['ADM2'],
    'URY': ['ADM2'],
    'ARM': ['ADM2'],
    'JAM': ['ADM3'],
    'ALB': ['ADM3'],
    'QAT': ['ADM2'],
    'NAM': ['ADM2'],
    'GMB': ['ADM3'],
    'GAB': ['ADM2'],
    'LSO': ['ADM2'],
    'GNB': ['ADM2'],
    'GNQ': ['ADM2'],
    'TLS': ['ADM2'],
    'CYP': ['ADM2'],
    'SWZ': ['ADM2'],
    'GUY': ['ADM2'],
    'BTN': ['ADM2'],
    'SLB': ['ADM3'],
    'LUX': ['ADM3'],
    'SUR': ['ADM2'],
    'BRN': ['ADM2'],
}
GB_ISO = {'SDS': 'SSD'}  # Natural Earth code -> geoBoundaries code
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
os.makedirs(CACHE, exist_ok=True)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def fetch_uk_wards():
    """UK electoral wards (May 2024, super-generalised) from the ONS Open Geography Portal, Open Government Licence v3.0.
    geoBoundaries stops at counties for the UK, which is the level the base map already has."""
    out = os.path.join(CACHE, 'GBR_WARDS.geojson')
    if os.path.exists(out):
        return
    base = ('https://services1.arcgis.com/ESMARspQHYMw9BZ9/ArcGIS/rest/services/'
            'Wards_May_2024_Boundaries_UK_BSC/FeatureServer/0/query')
    feats, off = [], 0
    while True:
        q = f'?where=1%3D1&outFields=WD24CD,WD24NM&outSR=4326&f=geojson&resultOffset={off}&resultRecordCount=2000'
        page = json.loads(get(base + q))['features']
        if not page:
            break
        for ft in page:
            ft['properties']['shapeName'] = ft['properties']['WD24NM']
        feats += page
        off += len(page)
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump({'type': 'FeatureCollection', 'features': feats}, fh)
    print('GBR wards', len(feats), flush=True)


def main():
    only = sys.argv[1:]
    for iso, levels in WANT.items():
        if only and iso not in only:
            continue
        for lvl in levels:
            out = os.path.join(CACHE, f'{iso}_{lvl}.geojson')
            if os.path.exists(out):
                continue
            meta = json.loads(get(f'https://www.geoboundaries.org/api/current/gbOpen/{GB_ISO.get(iso, iso)}/{lvl}/'))
            data = get(meta['simplifiedGeometryGeoJSON'])
            with open(out, 'wb') as f:
                f.write(data)
            print(iso, lvl, meta.get('admUnitCount'), len(data) // 1024, 'KB', flush=True)
    if not only or 'GBR' in only:
        fetch_uk_wards()
    out = os.path.join(CACHE, 'ne_50m_admin_0_countries.geojson')
    if not os.path.exists(out):
        data = get('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson')
        with open(out, 'wb') as f:
            f.write(data)
        print('ne countries', len(data) // 1024, 'KB')


main()
