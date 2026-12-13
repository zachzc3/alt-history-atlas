"""Trace a blank province map image (thin dark lines between regions) into a
paintable TopoJSON layer for the atlas.

    python tools/build_game_maps.py <image> <key> <ne_dir> [--delta N] [--sea-delta N]

Each region bounded by lines becomes a province. Lines are found as pixels
darker than their 3x3 neighbourhood's brightest value, so it works on white
land, blue sea and grey wasteland alike. The image is georeferenced by matching
its land shape against Natural Earth, so the provinces line up with
the real-world projections (approximately: game maps are not true projections).

Writes data/game/<key>.topo.json with properties {id, t} where t is
land / sea / waste (impassable or wasteland).
"""
import json
import sys
from pathlib import Path

import numpy as np
import scipy.ndimage as ndi
from PIL import Image, ImageDraw
from shapely.geometry import box, shape, mapping
from shapely.ops import unary_union
import topojson

ROOT = Path(__file__).resolve().parent.parent


def classify(rgb):
    r, g, b = [rgb[..., i].astype(int) for i in range(3)]
    lum = (r * 3 + g * 6 + b) / 10
    sea = (b - r > 45) & (b > 110)
    grey = (np.abs(r - g) < 18) & (np.abs(g - b) < 18)
    waste = grey & (lum < 150) & ~sea
    # Only solid grey areas are wasteland: in dense regions, packed border lines also average to grey.
    waste = ndi.binary_opening(waste, structure=np.ones((3, 3)))
    waste = ndi.binary_dilation(waste, iterations=1) & grey & (lum < 170)
    return lum, sea, waste


def segment(rgb, delta, sea_delta=None):
    lum, sea, waste = classify(rgb)
    bright = ndi.grey_dilation(lum, size=(3, 3))
    # Sea borders are dark blue on blue, so they need a lower threshold than land borders.
    near_sea = ndi.binary_dilation(sea, iterations=2) & ~ndi.binary_dilation(~sea & ~waste & (lum > 150), iterations=1)
    line = (bright - lum) > np.where(near_sea, sea_delta if sea_delta is not None else delta / 2, delta)
    # Wasteland is a solid dark fill, not a line: keep its interior.
    line &= ~ndi.binary_erosion(waste, iterations=1)
    cls = np.where(sea, 1, np.where(waste, 2, 0))
    labels = np.zeros(lum.shape, np.int32)
    n = 0
    for c in (0, 1, 2):
        lab, k = ndi.label((cls == c) & ~line)
        labels[lab > 0] = lab[lab > 0] + n
        n += k
    # Drop specks, then give every unlabelled pixel (lines, specks) to the nearest region.
    sizes = np.bincount(labels.ravel())
    labels[sizes[labels] < 4] = 0
    _, (iy, ix) = ndi.distance_transform_edt(labels == 0, return_indices=True)
    labels = labels[iy, ix]
    # Renumber densely; region type is its majority class.
    uniq, labels = np.unique(labels, return_inverse=True)
    labels = labels.reshape(lum.shape)
    counts = np.zeros((len(uniq), 3), np.int64)
    np.add.at(counts, (labels.ravel(), cls.ravel()), 1)
    return labels, counts.argmax(1), (cls != 1)


def land_raster(ne_dir, w, h):
    """Natural Earth land as a w x h equirectangular boolean grid."""
    img = Image.new('1', (w, h), 0)
    d = ImageDraw.Draw(img)
    gj = json.load(open(Path(ne_dir) / 'ne_10m_admin_0_countries.geojson', encoding='utf-8'))
    for f in gj['features']:
        g = shape(f['geometry'])
        for p in getattr(g, 'geoms', [g]):
            pts = [((x + 180) / 360 * w, (90 - y) / 180 * h) for x, y in p.exterior.coords]
            if len(pts) > 2:
                d.polygon(pts, fill=1)
    return np.array(img, bool)


def georeference(land, ne, n=9):
    """Fit monotone piecewise-linear lon(x) and lat(y), n knots each, by
    maximising pixel agreement between the image's land and Natural Earth land
    (coordinate descent on a downsampled grid). Returns knot positions (0..1)
    and the lon and lat at each knot."""
    h, w = land.shape
    H, W = ne.shape
    f = 4
    small = land[: h // f * f, : w // f * f].reshape(h // f, f, w // f, f).mean((1, 3)) > 0.5
    sh, sw = small.shape
    yy = (np.arange(sh) + 0.5) / sh
    xx = (np.arange(sw) + 0.5) / sw
    k = np.linspace(0, 1, n)

    def score(lon_k, lat_k):
        lon = np.interp(xx, k, lon_k)
        lat = np.interp(yy, k, lat_k)
        ci = (((lon + 180) % 360) / 360 * W).astype(int).clip(0, W - 1)
        ri = ((90 - lat) / 180 * H).astype(int).clip(0, H - 1)
        return (ne[ri][:, ci] == small).mean()

    def ok(arr, sign):
        seg = sign * np.diff(arr)
        return np.all(seg > 0) and seg.min() > 0.6 * seg.mean() and seg.max() < 1.6 * seg.mean()

    def descend(lon_k, lat_k, sc, linear):
        for step in (8, 4, 2, 1, 0.5, 0.25):
            improved = True
            while improved:
                improved = False
                if linear:
                    moves = [(a, i) for a in (0, 1) for i in (0, n - 1)]
                else:
                    moves = [(a, i) for a in (0, 1) for i in range(n)]
                for a, i in moves:
                    for d in (-step, step):
                        L, T = lon_k.copy(), lat_k.copy()
                        arr = L if a == 0 else T
                        arr[i] += d
                        if linear:
                            arr[:] = np.linspace(arr[0], arr[-1], n)
                        if not (ok(L, 1) and ok(T, -1)):
                            continue
                        s2 = score(L, T)
                        if s2 > sc:
                            lon_k, lat_k, sc, improved = L, T, s2, True
        return lon_k, lat_k, sc

    best = None
    for top in (85, 80, 75, 70):
        for bot in (-45, -50, -56, -62):
            for lon0 in (-180, -175, -170):
                lon_k, lat_k = np.linspace(lon0, lon0 + 360, n), np.linspace(top, bot, n)
                sc = score(lon_k, lat_k)
                if best is None or sc > best[0]:
                    best = (sc, lon_k, lat_k)
    sc, lon_k, lat_k = best
    lon_k, lat_k, sc = descend(lon_k, lat_k, sc, True)

    # Refine all knots on blurred rasters (a smooth score) with Powell's method, coarse to fine.
    from scipy.optimize import minimize
    for sigma in (6, 3, 1.5):
        a_img = ndi.gaussian_filter(small.astype(float), sigma)
        b_img = ndi.gaussian_filter(ne.astype(float), sigma * H / sh / 1.5)

        def loss(v):
            L, T = v[:n], v[n:]
            if not (ok(L, 1) and ok(T, -1)):
                return 1.0
            lon = np.interp(xx, k, L)
            lat = np.interp(yy, k, T)
            ci = (((lon + 180) % 360) / 360 * W).astype(int).clip(0, W - 1)
            ri = ((90 - lat) / 180 * H).astype(int).clip(0, H - 1)
            return float(((b_img[ri][:, ci] - a_img) ** 2).mean())

        r = minimize(loss, np.concatenate([lon_k, lat_k]), method='Powell',
                     options={'xtol': 0.05, 'ftol': 1e-7, 'maxfev': 20000})
        L, T = r.x[:n], r.x[n:]
        if ok(L, 1) and ok(T, -1) and score(L, T) > sc:
            lon_k, lat_k, sc = L, T, score(L, T)
    print(f'  georeference agreement {sc:.3f}; lon {np.round(lon_k, 1).tolist()}; lat {np.round(lat_k, 1).tolist()}')
    return k, lon_k, lat_k


def polygons(labels):
    """Exact pixel-edge polygons per label, from horizontal runs."""
    h, w = labels.shape
    runs = {}
    for y in range(h):
        r = labels[y]
        cut = np.flatnonzero(np.diff(r)) + 1
        starts = np.concatenate([[0], cut])
        ends = np.concatenate([cut, [w]])
        for s, e in zip(starts, ends):
            runs.setdefault(int(r[s]), []).append(box(s, y, e, y + 1))
    return {k: unary_union(v) for k, v in runs.items()}


def main():
    img, key, ne_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    arg = lambda name, d: float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else d
    delta = arg('--delta', 22)
    rgb = np.array(Image.open(img).convert('RGB'))
    labels, types, landmask = segment(rgb, delta, arg('--sea-delta', delta / 2))
    h, w = labels.shape
    print(f'{key}: {len(types)} regions ({(types == 0).sum()} land, {(types == 1).sum()} sea, {(types == 2).sum()} waste)')
    ne = land_raster(ne_dir, 3600, 1800)
    knots, lon_k, lat_k = georeference(landmask, ne)

    def to_geo(x, y):
        return float(np.interp(x / w, knots, lon_k)), float(np.interp(y / h, knots, lat_k))

    names = {0: 'land', 1: 'sea', 2: 'waste'}
    feats = []
    for k, g in polygons(labels).items():
        g = g.simplify(0.0)
        parts = getattr(g, 'geoms', [g])
        geo = []
        for p in parts:
            ext = [to_geo(x, y) for x, y in p.exterior.coords]
            holes = [[to_geo(x, y) for x, y in r.coords] for r in p.interiors]
            geo.append([ext] + holes)
        # Clockwise exteriors for d3 (spherical): pixel y grows downward, which already flips orientation.
        feats.append({'type': 'Feature', 'properties': {'id': f'{key}{k}', 't': names[int(types[k])]},
                      'geometry': {'type': 'MultiPolygon', 'coordinates': geo}})
    fc = {'type': 'FeatureCollection', 'features': feats}
    topo = topojson.Topology(fc, object_name='provinces', prequantize=1e6, toposimplify=360 / w * 0.6)
    out = ROOT / 'data' / 'game' / f'{key}.topo.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(topo.to_json(), encoding='utf-8')
    print(f'  wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB)')


if __name__ == '__main__':
    main()
