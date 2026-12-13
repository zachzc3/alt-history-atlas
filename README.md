# Alt History Atlas

A browser map editor for alternate-history scenarios. Paint real-world provinces into your own nations, step through eras on a timeline, and keep your notes next to the map.

## Features

- **Province-level base map**: all 4,596 first-level regions (states, provinces, oblasts…) from Natural Earth, with modern country borders, coastlines and lakes.
- **Admin levels**: 0 continent, 1 country, 2 state/province (base map), 3 district (counties etc.), 4 sub-district. Under Map, pick a detail level per country: USA, Canada, France, Germany, India, Brazil, Mexico, Russia, China, Australia, Italy, Spain, Japan and Indonesia. Layers load on demand. Very fine layers (e.g. thousands of municipalities) are merged into larger units inside each parent.
- **Painting across levels**: tools are Brush (what you see), District, Province, Country and Continent. Finer units inherit their parent owner until you paint them; painting a parent clears its overrides. Erasing a unit inside an owned parent marks it explicitly unowned.
- **Projections**: Winkel Tripel (default), Robinson, Equal Earth, Miller, Equirectangular, Mercator.
- **Painting tools**: brush (click or drag across provinces), whole-country fill, eraser, picker. Undo/redo.
- **Nations**: name, colour and lore notes. Labels are placed and sized on the map automatically, with bold borders between nations.
- **Timeline**: dated snapshots, each its own map with a label and notes. "Next snapshot" copies the current map so you can edit the next era. A play button steps through them.
- **Scenarios**: as many as you like, each with point-of-divergence notes. You can duplicate a scenario to branch it.
- **Saving**: autosaves in your browser. Export or import scenarios as JSON, and export maps as PNG or SVG.

## Controls

| Action | How |
| --- | --- |
| Paint | Click or drag on the map |
| Zoom | Scroll wheel |
| Pan | Right-drag, or hold Space and drag |
| Tools | **B** brush, **C** country, **E** eraser, **I** picker |
| Undo / redo | Ctrl+Z / Ctrl+Y |
| Reset view | **0** |

## Run locally

The page loads its map data with `fetch`, so it needs a web server; opening `index.html` directly won't work.

```
python -m http.server 8000
```

Then open http://localhost:8000.

## Deploy on GitHub Pages

Push the repo, then go to Settings → Pages → Deploy from branch → `main` / root.

## Detail data (levels 3-4)

data/admin/ is built from [geoBoundaries](https://www.geoboundaries.org) (CC BY 4.0): run python tools/fetch_admin.py then python tools/build_admin.py (needs shapely and topojson). Edit CFG in the script to add countries or change merge caps. Unit ids can change if the data is rebuilt.

## Map data

`data/` is built from [Natural Earth](https://www.naturalearthdata.com/) (public domain) by `tools/build_data.py`, which needs `pip install topojson shapely`. Set `TOLERANCE` in the script to trade detail for file size.

## Ideas / roadmap

- Import KML or GeoJSON (e.g. from Google My Maps) as overlay layers
- Draw custom shapes for fictional lands and split provinces
- Rivers, cities and capitals layer
- Wiki-style pages for nations and events, linked to the timeline
