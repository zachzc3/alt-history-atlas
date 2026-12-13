# Alt History Atlas

A browser map editor for alternate-history scenarios. Paint real-world provinces into your own nations, step through eras on a timeline, and keep your notes next to the map.

## Features

- **Province-level base map**: all 4,596 first-level regions (states, provinces, oblasts…) from Natural Earth, with modern country borders, coastlines and lakes.
- **Admin levels**: 0 continent, 1 country, 2 state/province (base map), 3 district (counties etc.), 4 sub-district. Under Map, pick a detail level per country: USA, Canada, France, Germany, India, Brazil, Mexico, Russia, China, Australia, Italy, Spain, Japan and Indonesia. Layers load on demand. Very fine layers (e.g. thousands of municipalities) are merged into larger units inside each parent.
- **Painting across levels**: tools are Brush (what you see), District, Province, Country and Continent. Finer units inherit their parent owner until you paint them; painting a parent clears its overrides. Erasing a unit inside an owned parent marks it explicitly unowned.
- **Projections**: Winkel Tripel (default), Robinson, Equal Earth, Miller, Equirectangular, Mercator.
- **Painting tools**: adjustable-size round brush and eraser (`1` to `80px` in screen space, so zooming in makes it finer), District/Province/Country/Continent fills, Hand pan tool, picker, and undo/redo.
- **Nations**: name, colour and lore notes. Labels are placed and sized on the map automatically, with bold borders between nations.
- **Timeline**: dated snapshots, each its own map with a label and notes. "Next snapshot" copies the current map so you can edit the next era. A play button steps through them.
- **Real history**: 33 built-in world maps: AD 1, 500, 800 (Charlemagne), 1066 (Norman Conquest), 1279, 1492, 1530 (Charles V), every turn of the century, Westphalia (1648), Utrecht (1715), 1783, the Congress of Vienna (1815), 1861, 1870, the Congress of Berlin (1878), 1880, 1914, post-Versailles (1920), 1930, 1939, 1945, the Cold War (1949, the 1962 Cuban Missile Crisis, 1980, plus a 1980 map of the alliance blocs), 1960, 1989 and today. They play as one timeline. **Branch from this map** copies any of them into an editable scenario.
- **Flag maps**: turn on *Flag map* to fill every nation with its flag, clipped to its territory. The real-history maps use period flags (34-star US flag in 1861, Imperial German flag in 1914, colonies under their empire's flag). In your own scenarios, pick a flag per nation or upload one.
- **True historical borders**: an optional red dashed overlay of the real borders, to compare with the province-snapped version.
- **Game-style base maps**: paint a scenario on HOI4 provinces (about 8,200 land provinces and 3,250 sea zones) or EU5 locations (about 10,500 locations, 4,400 sea zones and wastelands) instead of real-world provinces. Pick one under Scenario > Base map; each base map keeps its own painting.
- **Scenarios**: as many as you like, each with point-of-divergence notes. You can duplicate a scenario to branch it.
- **Saving**: autosaves in your browser. Export or import scenarios as JSON, and export maps as PNG or SVG.

## Controls

| Action | How |
| --- | --- |
| Paint | Click or drag on the map |
| Zoom | Scroll wheel |
| Pan | **Hand tool (H)**, right-drag, or hold Space and drag |
| Tools | **B** brush, **D** district, **S** province, **C** country, **N** continent, **E** eraser, **I** picker |
| Brush size | Toolbar slider, or **[** / **]** |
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

## Real-history data

`data/history/` is built by `tools/build_history.py` from [historical-basemaps](https://github.com/aourednik/historical-basemaps) by Aleš Ouředník (GPL-3.0). Each province goes to the state covering most of it, so borders follow modern province lines and are approximate. The source has its own errors; obvious ones are fixed in `FIXES`, and 1861, 1939, 1949, 1962, 1980, 1989 and 2000 are derived from neighbouring years with rules in the script. `tools/fetch_flags.py` then downloads flags to `data/flags/`: historical ones from Wikimedia Commons (public domain), modern ones from [flag-icons](https://github.com/lipis/flag-icons) (MIT). Add or correct period flags in its `HISTORIC` table.

## Game base maps

`data/game/hoi4.topo.json` and `data/game/eu5.topo.json` are traced by `tools/build_game_maps.py` from blank province-map images the site owner supplied and cleared for use. Every region bounded by border lines becomes a paintable province, and the image is fitted to real coastlines so all projections work. The source images are only 2,000 pixels wide, so dense areas (Europe especially) come out coarser than the games themselves; a full-resolution image traced the same way would give exact provinces.

Hearts of Iron IV and Europa Universalis V are trademarks of Paradox Interactive. This site is not affiliated with or endorsed by Paradox.

## Map data

`data/` is built from [Natural Earth](https://www.naturalearthdata.com/) (public domain) by `tools/build_data.py`, which needs `pip install topojson shapely`. Set `TOLERANCE` in the script to trade detail for file size.

## Ideas / roadmap

- Import KML or GeoJSON (e.g. from Google My Maps) as overlay layers
- Draw custom shapes for fictional lands and split provinces
- Rivers, cities and capitals layer
- Wiki-style pages for nations and events, linked to the timeline
