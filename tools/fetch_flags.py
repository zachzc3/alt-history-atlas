"""Download flags into data/flags/ and attach them to the history atlas.

Run after build_history.py:
  python tools/fetch_flags.py <natural-earth folder with ne_10m_admin_0_countries.geojson>

Sources: modern flags from flag-icons (MIT, https://github.com/lipis/flag-icons);
historical flags from Wikimedia Commons (public domain files).

For each snapshot and nation the flag is, in order: an entry in HISTORIC for that name and year;
for 1815 and later, the modern flag of a country with the same name; else the overlord's flag.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

NE = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FLAGS = os.path.join(ROOT, 'data', 'flags')
ATLAS = os.path.join(ROOT, 'data', 'history', 'atlas.json')
os.makedirs(FLAGS, exist_ok=True)
UA = {'User-Agent': 'AltHistoryAtlas-build/1.0 (static map site flag fetcher)'}
FI = 'https://cdn.jsdelivr.net/gh/lipis/flag-icons@7.2.3/flags/4x3/{}.svg'

# name -> list of (first year, last year, flag). A flag is a Commons file name or 'iso:xx'.
HISTORIC = {
    'Roman Empire': [(-100, 500, 'Vexilloid of the Roman Empire.svg')],
    'Holy Roman Empire': [(1000, 1399, 'Banner of the Holy Roman Emperor (after 1400).svg'), (1400, 1806, 'Banner of the Holy Roman Emperor (after 1400).svg')],
    'Ottoman Empire': [(1300, 1843, 'Flag of the Ottoman Empire (1453-1844).svg'), (1844, 1922, 'Flag of the Ottoman Empire (1844–1922).svg')],
    'France': [(1300, 1789, 'Royal Standard of the King of France.svg'), (1790, 1813, 'Flag of France (1794–1815, 1830–1958).svg'),
               (1814, 1829, 'Flag of the Kingdom of France (1814-1830).svg'), (1830, 1957, 'Flag of France (1794–1815, 1830–1958).svg')],
    'Spain': [(1492, 1784, 'Flag of Cross of Burgundy.svg'), (1785, 1930, 'Flag of Spain (1785–1873, 1875–1931).svg'),
              (1939, 1944, 'Flag of Spain (1938–1945).svg'), (1945, 1977, 'Flag of Spain (1945–1977).svg')],
    'Spanish Habsburg': [(1500, 1800, 'Flag of Cross of Burgundy.svg')],
    'Portugal': [(1700, 1829, 'Flag of Portugal (1707).svg'), (1830, 1909, 'Flag of Portugal (1830).svg')],
    'England': [(1200, 1706, 'Flag of England.svg')],
    'United Kingdom': [(1707, 1800, 'Flag of Great Britain (1707–1800).svg')],
    'British East India Company': [(1700, 1874, 'Flag of the British East India Company (1801).svg')],
    'British Raj': [(1858, 1947, 'British Raj Red Ensign.svg')],
    'USSR': [(1917, 1921, 'Flag of the Russian Soviet Federative Socialist Republic (1918–1937).svg'), (1922, 1991, 'Flag of the Soviet Union.svg')],
    'Soviet Union': [(1922, 1991, 'Flag of the Soviet Union.svg')],
    'Russian Empire': [(1700, 1917, 'iso:ru')],
    'Germany': [(1871, 1918, 'Flag of Germany (1867–1918).svg'), (1933, 1945, 'Flag of Germany (1935–1945).svg')],
    'German Empire': [(1871, 1918, 'Flag of Germany (1867–1918).svg')],
    'North German Confederation': [(1867, 1871, 'Flag of Germany (1867–1918).svg')],
    'West Germany': [(1949, 1990, 'iso:de')],
    'East Germany': [(1949, 1990, 'Flag of East Germany.svg')],
    'Prussia': [(1700, 1870, 'Flag of the Kingdom of Prussia (1803-1892).svg')],
    'Bavaria': [(1700, 1918, 'Flag of Bavaria (lozengy).svg')],
    'Saxony': [(1700, 1918, 'Flag of Saxony.svg')],
    'Hanover': [(1814, 1866, 'Flag of Hanover 1837-1866.svg')],
    'Württemberg': [(1806, 1918, 'Flagge Königreich Württemberg.svg')],
    'Württemberg and Baden': [(1806, 1918, 'Flagge Königreich Württemberg.svg')],
    'Hesse': [(1800, 1918, 'Flag of Hesse.svg')],
    'Austrian Empire': [(1700, 1867, 'Flag of the Habsburg Monarchy.svg')],
    'Austria-Hungary': [(1867, 1918, 'Flag of Austria-Hungary (1869-1918).svg')],
    'Italy': [(1861, 1946, 'Flag of Italy (1861–1946).svg')],
    'Kingdom of Sardinia': [(1700, 1861, 'Flag of the Kingdom of Sardinia (1848-1851).svg')],
    'Papal States': [(1800, 1870, 'Flag of the Papal States (1825-1870).svg')],
    'Empire of Japan': [(1868, 1947, 'iso:jp')],
    'Manchu Empire': [(1862, 1888, 'Flag of China (1862–1889).svg'), (1889, 1912, 'Flag of China (1889–1912).svg')],
    'Qing Empire': [(1862, 1888, 'Flag of China (1862–1889).svg'), (1889, 1912, 'Flag of China (1889–1912).svg')],
    'China': [(1912, 1927, 'Flag of China (1912–1928).svg'), (1928, 1949, 'Flag of the Republic of China.svg')],
    'Iran': [(1925, 1964, 'State flag of Iran (1933–1964).svg')],
    'Persia': [(1800, 1925, 'Flag of Persia (1910-1925).svg')],
    'Ethiopia': [(1897, 1974, 'Flag of Ethiopia (1897-1936; 1941-1974).svg')],
    'Egypt': [(1922, 1953, 'Flag of Egypt (1922-1958).svg')],
    'United States': [(1777, 1794, 'Flag of the United States (1777–1795).svg'), (1795, 1817, 'US flag 15 stars.svg'),
                      (1836, 1837, 'US flag 25 stars.svg'),
                      (1861, 1862, 'US flag 34 stars.svg'), (1867, 1876, 'US flag 37 stars.svg'), (1877, 1890, 'US flag 38 stars.svg'),
                      (1896, 1907, 'US flag 45 stars.svg'), (1912, 1958, 'US flag 48 stars.svg')],
    'Confederate States': [(1861, 1865, 'Flag of the Confederate States of America (March 1861 – May 1861).svg')],
    'Republic of Texas': [(1836, 1845, 'Flag of Texas.svg')],
    'Mexico': [(1823, 1863, 'Flag of Mexico (1823-1864, 1867-1893).svg')],
    'Federal Republic of Central America': [(1823, 1840, 'Flag of the Federal Republic of Central America.svg')],
    'Peru–Bolivian Confederation': [(1836, 1839, 'Flag of the Peru-Bolivian Confederation.svg')],
    'Republic of New Granada': [(1834, 1861, 'Flag of New Granada.svg')],
    'Empire of Brazil': [(1822, 1869, 'Flag of Empire of Brazil (1822-1870).svg')],
    'Brazil': [(1870, 1889, 'Flag of Empire of Brazil (1870-1889).svg')],
    'Canada': [(1868, 1920, 'Canadian Red Ensign (1868–1921).svg'), (1921, 1956, 'Flag of Canada (1921–1957).svg'),
               (1957, 1964, 'Canadian Red Ensign (1957–1965).svg')],
    'Yugoslavia': [(1918, 1941, 'Flag of the Kingdom of Yugoslavia.svg'), (1945, 1991, 'Flag of SFR Yugoslavia.svg'), (1992, 2003, 'Flag of Serbia and Montenegro.svg')],
    'Czechoslovakia': [(1918, 1992, 'iso:cz')],
    'North Yemen': [(1962, 1990, 'Flag of North Yemen.svg')],
    'South Yemen': [(1967, 1990, 'Flag of South Yemen.svg')],
    'Netherlands': [(1600, 2100, 'iso:nl')], 'Sweden': [(1600, 2100, 'iso:se')], 'Denmark': [(1300, 2100, 'iso:dk')],
    'Denmark-Norway': [(1500, 1814, 'iso:dk')], 'Swiss Confederation': [(1800, 2100, 'iso:ch')],
    'Siam': [(1917, 1939, 'iso:th')], 'Ceylon': [(1948, 1972, 'iso:lk')],
    'Union of South Africa': [(1928, 1961, 'Flag of South Africa (1928–1982).svg')],
    'Dominion of Newfoundland': [(1907, 1949, 'Flag of Newfoundland (1904–1949).svg')],
    'Pacific Islands Trust (US)': [(1947, 1994, 'iso:us')],
    'NATO': [(1949, 2100, 'Flag of NATO.svg')],
    "People's Republic of China": [(1949, 2100, 'iso:cn')],
    'Republic of China': [(1928, 2100, 'Flag of the Republic of China.svg')],
    'North Korea': [(1948, 2100, 'iso:kp')], 'South Korea': [(1948, 2100, 'iso:kr')],
    'North Vietnam': [(1955, 1976, 'Flag of North Vietnam (1955–1976).svg')],
    'South Vietnam': [(1955, 1975, 'Flag of South Vietnam.svg')],
    'Japan (US occupation)': [(1945, 1952, 'iso:jp')],
    'Byzantine Empire': [(1000, 1453, 'Byzantine imperial flag, 14th century.svg')],
    'Congo-L\u00e9opoldville': [(1960, 1963, 'iso:cd')], 'Congo-Brazzaville': [(1959, 1970, 'iso:cg')],
}

# ------------------------------------------------------------------ modern flags by name
iso = {}
for f in json.load(open(os.path.join(NE, 'ne_10m_admin_0_countries.geojson'), encoding='utf-8'))['features']:
    p = f['properties']
    code = (p.get('ISO_A2_EH') or p.get('ISO_A2') or '').lower()
    if len(code) == 2 and code != '-9':
        for k in ('ADMIN', 'NAME', 'NAME_LONG', 'NAME_EN', 'FORMAL_EN'):
            if p.get(k):
                iso.setdefault(p[k], code)
iso.update({'Serbia': 'rs', 'Eswatini': 'sz', 'North Macedonia': 'mk', 'Czechia': 'cz', 'South Sudan': 'ss',
            "Côte d'Ivoire": 'ci', 'Guinea-Bissau': 'gw', 'Bahamas': 'bs', 'Palestine': 'ps', 'United States': 'us',
            'Russia': 'ru', 'China': 'cn', 'DR Congo': 'cd', 'Congo': 'cg', 'Timor-Leste': 'tl', 'Kosovo': 'xk',
            'Turkey': 'tr', 'Iran': 'ir', 'Japan': 'jp', 'Mongolia': 'mn', 'Korea': 'kr', 'Burma': 'mm',
            'Somaliland': 'so', 'Northern Cyprus': 'cy', 'Western Sahara (Morocco)': 'eh'})

need = {}  # flag key -> local file


def local_name(flag):
    if flag.startswith('iso:'):
        return flag[4:] + '.svg'
    stem = re.sub(r'[^a-z0-9]+', '-', flag.rsplit('.', 1)[0].lower()).strip('-')
    return 'h-' + stem[:80] + '.svg'


atlas = json.load(open(ATLAS, encoding='utf-8'))
nations = atlas['nations']
by_name = {n['name']: i for i, n in enumerate(nations)}


def flag_for(name, year, par, depth=0):
    # explicit flag for that year, then the overlord's flag (colonies), then a modern namesake
    for a, b, flag in HISTORIC.get(name, []):
        if a <= year <= b:
            return flag
    if name in par and depth < 3:
        f = flag_for(par[name], year, par, depth + 1)
        if f:
            return f
    if year >= 1815 and name in iso:
        return 'iso:' + iso[name]
    return None


for s in atlas['snapshots']:
    used = sorted({o for o in s['owners'] if o})
    par = {nations[int(k) - 1]['name']: v for k, v in s.get('parents', {}).items()}
    s['flags'] = {}
    for num in used:
        f = flag_for(nations[num - 1]['name'], s['year'], par)
        if f:
            s['flags'][str(num)] = local_name(f)
            need[f] = local_name(f)

# every modern flag too, for the nation flag picker
for name, code in iso.items():
    need.setdefault('iso:' + code, code + '.svg')


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


# resolve Commons files in batches
png_of = lambda fname: fname[:-4] + '.png'
commons = [f for f in need if not f.startswith('iso:') and not os.path.exists(os.path.join(FLAGS, need[f]))
           and not os.path.exists(os.path.join(FLAGS, png_of(need[f])))]
urls, thumbs, missing = {}, {}, []
for i in range(0, len(commons), 40):
    batch = commons[i:i + 40]
    q = urllib.parse.urlencode({'action': 'query', 'format': 'json', 'prop': 'imageinfo', 'iiprop': 'url', 'iiurlwidth': 600,
                                'titles': '|'.join('File:' + t for t in batch)})
    data = json.loads(get('https://commons.wikimedia.org/w/api.php?' + q))
    norm = {n['to']: n['from'] for n in data['query'].get('normalized', [])}
    for page in data['query']['pages'].values():
        title = norm.get(page['title'], page['title'])[5:]
        if 'imageinfo' in page:
            urls[title] = page['imageinfo'][0]['url']
            thumbs[title] = page['imageinfo'][0].get('thumburl')
        else:
            missing.append(title)
if missing:
    print('not on Commons:', missing)

ok = 0
for flag, fname in need.items():
    path = os.path.join(FLAGS, fname)
    if os.path.exists(path) or os.path.exists(os.path.join(FLAGS, png_of(fname))):
        ok += 1
        continue
    try:
        url = FI.format(flag[4:]) if flag.startswith('iso:') else urls.get(flag)
        if not url:
            continue
        data = get(url)
        if not data.lstrip(b'\xef\xbb\xbf \t\r\n').startswith(b'<'):
            raise ValueError('not an SVG')
        with open(path, 'wb') as fh:
            fh.write(data)
        ok += 1
        time.sleep(0.05 if flag.startswith('iso:') else 15)  # be gentle with Wikimedia
    except Exception as e:
        # The original file host rate-limits hard; a PNG thumbnail is the sanctioned fallback.
        try:
            if flag.startswith('iso:') or not thumbs.get(flag):
                raise
            time.sleep(3)
            data = get(thumbs[flag])
            with open(os.path.join(FLAGS, png_of(fname)), 'wb') as fh:
                fh.write(data)
            ok += 1
        except Exception as e2:
            print('  failed', flag, e2)
            missing.append(flag)

have = set(os.listdir(FLAGS))
pick = lambda v: v if v in have else png_of(v) if png_of(v) in have else None
for s in atlas['snapshots']:
    s['flags'] = {k: pick(v) for k, v in s['flags'].items() if pick(v)}
with open(ATLAS, 'w', encoding='utf-8') as fh:
    json.dump(atlas, fh, ensure_ascii=False, separators=(',', ':'))

names = {}
for name, code in sorted(iso.items()):
    if code + '.svg' in have:
        names.setdefault(code + '.svg', name)
historic = {}
for name, rules in HISTORIC.items():
    for a, b, flag in rules:
        if pick(local_name(flag)) and not flag.startswith('iso:'):
            historic[f'{name} ({a}–{b})'] = pick(local_name(flag))
with open(os.path.join(FLAGS, 'index.json'), 'w', encoding='utf-8') as fh:
    json.dump({'modern': {v: k for k, v in names.items()}, 'historic': historic}, fh, ensure_ascii=False, indent=0)
print(ok, 'flags ready;', len(missing), 'missing:', missing)
