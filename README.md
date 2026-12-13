# Alt History Atlas

A browser map editor for alternate-history scenarios. Paint real-world provinces into your own nations, step through eras on a timeline, and keep your notes next to the map.

## Features

- **Province-level base map**: all 4,596 first-level regions (states, provinces, oblasts…) from Natural Earth, with modern country borders, coastlines and lakes.
- **US counties** (optional): tick *US counties* under Layers to swap the US states for ~3,100 counties (loaded from us-atlas on demand). The **State** tool (S) fills every county in a state. County and state assignments are stored separately. Borders with Canada/Mexico are drawn per state, so a state split between nations may show the full border segment.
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

## Map data

`data/` is built from [Natural Earth](https://www.naturalearthdata.com/) (public domain) by `tools/build_data.py`, which needs `pip install topojson shapely`. Set `TOLERANCE` in the script to trade detail for file size.

## Ideas / roadmap

- Import KML or GeoJSON (e.g. from Google My Maps) as overlay layers
- Draw custom shapes for fictional lands and split provinces
- Rivers, cities and capitals layer
- Wiki-style pages for nations and events, linked to the timeline
