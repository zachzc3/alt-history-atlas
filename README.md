# Alt History Atlas

A browser map editor for alternate-history scenarios. Paint real-world provinces into your own nations, step through eras on a timeline, and keep your notes next to the map.

Companion site: [Empire Revival](https://zachzc3.github.io/empire-revival/) adds up what any state on these maps would hold today: population, GDP, religion and military power.

## Features

- **Province-level base map**: all 4,596 first-level regions (states, provinces, oblasts…) from Natural Earth, with modern country borders, coastlines and lakes.
- **Admin levels**: 0 continent, 1 country, 2 state/province (base map), 3 district (counties etc.), 4 sub-district. Under Map, pick a detail level per country: 150 countries have district layers: nearly every country with over half a million people, except a few that geoBoundaries does not split below their provinces (Libya, the UAE, Moldova and a handful more). The UK's come from ONS electoral wards (Open Government Licence v3.0), merged to about 1,500 units. Layers load on demand, and a country switches to districts by itself (marked *auto*) when the map on screen has borders inside its provinces. Very fine layers (e.g. thousands of municipalities) are merged into larger units inside each parent.
- **Painting across levels**: tools are Brush (what you see), District, Province, Country and Continent. Finer units inherit their parent owner until you paint them; painting a parent clears its overrides. Erasing a unit inside an owned parent marks it explicitly unowned.
- **Projections**: Winkel Tripel (default), Robinson, Equal Earth, Miller, Equirectangular, Mercator.
- **Painting tools**: adjustable-size round brush and eraser (`1` to `80px` in screen space, so zooming in makes it finer), District/Province/Country/Continent fills, Hand pan tool, picker, and undo/redo.
- **Nations**: name, colour and lore notes. Labels are placed and sized on the map automatically, with bold borders between nations.
- **Timeline**: dated snapshots, each its own map with a label and notes. "Next snapshot" copies the current map so you can edit the next era. A play button steps through them.
- **Real history**: 34 built-in world maps: AD 1, 500, 800 (Charlemagne), 1066 (Norman Conquest), 1279, 1492, 1530 (Charles V), every turn of the century, Westphalia (1648), Utrecht (1715), 1783, the Congress of Vienna (1815), the Republic of Texas (1836), 1861, 1870, the Congress of Berlin (1878), 1880, 1914, post-Versailles (1920), 1930, 1939, 1945, the Cold War (1949, the 1962 Cuban Missile Crisis, 1980, plus a 1980 map of the alliance blocs), 1960, 1989 and today. Where a historical border cuts through a modern province, the districts on each side get their own owner, in the 150 countries with district layers. Only states and civilizations are painted; ways of life, archaeological cultures and peoples without a state are left blank (`tools/non_states.py`). They play as one timeline. **Branch from this map** copies any of them into an editable scenario.
- **Population estimates**: every nation in the list shows its estimated population, and hovering a province shows its own. For a snapshot dated in the past, figures are scaled back to that year, so a 1914 map gives 1914 populations (about 1.8 billion worldwide). Works on the HOI4 and EU5 maps too. These are rough estimates; see *Population data* below.
- **Flag maps**: turn on *Flag map* to fill every nation with its flag, clipped to its territory. The real-history maps use period flags (34-star US flag in 1861, Imperial German flag in 1914, colonies under their empire's flag). In your own scenarios, pick a flag per nation or upload one.
- **Real borders**: on the maps from AD 1 to 1962, each state the source maps draw is filled with its real shape, clipped to today's coastline (on by default, under Map). Painting and branched scenarios still use provinces and districts.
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

`data/admin/` is built from [geoBoundaries](https://www.geoboundaries.org) gbOpen. Licences are set per country by the original publisher, mostly CC BY, CC0, public domain or ODbL, with a few CC BY-SA (Austria, Croatia, Algeria, Saudi Arabia) and the swisstopo licence (Switzerland); see each country's geoBoundaries page. Run `python tools/fetch_admin.py`, then `python tools/build_admin.py` (needs shapely and topojson). Edit CFG in the script to add countries or change merge caps. Unit ids can change if the data is rebuilt.

## Real-history data

`data/history/` is built by `tools/build_history.py` from [historical-basemaps](https://github.com/aourednik/historical-basemaps) by Aleš Ouředník (GPL-3.0). Each province goes to the state covering most of it. Where a border cuts through a province, its districts (from `data/admin/`) are assigned one by one instead, so borders follow district lines there and province lines elsewhere. Both are approximations. The source has its own errors; obvious ones are fixed in `FIXES`, and 1861, 1939, 1949, 1962, 1980, 1989 and 2000 are derived from neighbouring years with rules in the script. The 1836 map has no source of its own: `tools/make_1836.py` composes one from the 1815 and 1871 maps and known changes, and must run before `build_history.py`. `tools/fix_1815.py` corrects the Low Countries and the Cape in the 1815 source, and runs before both. `tools/fetch_flags.py` then downloads flags to `data/flags/`: historical ones from Wikimedia Commons (public domain), modern ones from [flag-icons](https://github.com/lipis/flag-icons) (MIT). Add or correct period flags in its `HISTORIC` table.

## Every Year data

`data/every-year.json` and `data/land.json`, used by `every-year.html`, are built by `tools/build_every_year.py` from [Cliopatria](https://github.com/Seshat-Global-History-Databank/cliopatria) by the Seshat Global History Databank ([paper](https://doi.org/10.1038/s41597-025-04516-9)), used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with coastlines from Natural Earth. Changes: coordinates rounded to 0.001 degrees, new colours and short names, and the date and shape corrections listed in `tools/every_year_names.py` (`STARTS`, `LATER`, `EXTENDS`, `ENDS`, `MOVES`, `SWAPS`, and for colonial Africa `PIECES`, `NOT_YET`, `RENAMES`). Colours, map labels and headlines are set there too. Borders before modern times are estimates, and the source samples certain years, so some changes are a few years late. Run `python tools/build_every_year.py <cliopatria.geojson.zip> <natural-earth folder> <folder with population.csv and maddison.csv>` (needs numpy and shapely; about four minutes the first time, one after that).

**Population and GDP** are estimates made by `tools/build_people.py`. Each state gets the part of every modern country's people that lives on its land (from this atlas's province populations), times that country's population in the year shown; GDP is those people times the country's GDP per person in 2011 international dollars. The spread of people inside each country is today's, except for rough settler-frontier shares in the United States, Canada and Russia, so figures before 1800 are broad guesses. Sources, both via [Our World in Data](https://ourworldindata.org) (CC BY 4.0): [population](https://ourworldindata.org/grapher/population) (HYDE, Gapminder, UN) and [GDP per person](https://ourworldindata.org/grapher/gdp-per-capita-maddison-project-database) (Maddison Project Database 2023).

**Editing** on that page is kept in the browser (`localStorage`, key `everyYear.changes`) as a list of renames, colours and land transfers, and can be shared in the link (`#1914&e=…`). `data/province-points.json` holds sample points for each atlas province, used to copy a year into the atlas editor.

## Game base maps

`data/game/hoi4.topo.json` and `data/game/eu5.topo.json` are traced by `tools/build_game_maps.py` from blank province-map images the site owner supplied and cleared for use. Every region bounded by border lines becomes a paintable province, and the image is fitted to real coastlines so all projections work. The source images are only 2,000 pixels wide, so dense areas (Europe especially) come out coarser than the games themselves; a full-resolution image traced the same way would give exact provinces.

Hearts of Iron IV and Europa Universalis V are trademarks of Paradox Interactive. This site is not affiliated with or endorsed by Paradox.

## Population data

`tools/build_population.py` adds a `pop` figure to every map unit and writes `data/population.json`:

- **Provinces**: the latest census figure for each province from Wikidata (CC0), scaled so each country adds up to its Natural Earth total (around 2019). Provinces without a figure share what is left by area and cities.
- **Districts and game regions**: each province's figure is shared among the districts or game regions inside it. Cities from Natural Earth's populated places go where they are; the rest is spread by area, weighted towards places near cities. Expect individual districts to be off; totals for nations are much closer.
- **Past years**: a unit's figure is multiplied by its world region's population in that year divided by today's, using Angus Maddison's regional series (*Contours of the World Economy*, 2007, table A.1). This keeps today's distribution within each region, so it can't show, for example, how much of the US population lived in the East in 1800.

## Map data

`data/` is built from [Natural Earth](https://www.naturalearthdata.com/) (public domain) by `tools/build_data.py`, which needs `pip install topojson shapely`. Set `TOLERANCE` in the script to trade detail for file size.

## Ideas / roadmap

- Import KML or GeoJSON (e.g. from Google My Maps) as overlay layers
- Draw custom shapes for fictional lands and split provinces
- Rivers, cities and capitals layer
- Historical population grids (for example HYDE) instead of scaling today's figures
- Wiki-style pages for nations and events, linked to the timeline
