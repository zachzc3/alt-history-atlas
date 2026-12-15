# What we built

Alt History Atlas is a free, browser-based map editor for alternate history. Live at https://zachzc3.github.io/alt-history-atlas/.

## Every Year: Africa, people and GDP, editing

- Colonial Africa now changes hands colony by colony in the year it happened, about 40 corrections: Tunisia 1881, Egypt 1882, Togo and South West Africa 1884, Madagascar 1896, northern Nigeria 1903, Libya 1911. The Mahdist State starts in 1885, Darfur is independent from 1899 to 1916, and the Congo is the Congo Free State until 1908. Mexico no longer vanishes during its revolution.
- Estimated population and GDP for every state in every year, in its card and as rankings.
- Countries can be edited: rename, recolour, or give one another's land from any year. Changes run through the whole film, can be undone one by one, and can be shared as a link. Any year can also be opened in the atlas to redraw its borders.

## Every Year: late dates corrected

- About 120 more changes now happen in their real year instead of the next year the source samples: the Soviet republics leave in 1991, Turkey begins in 1923, Saudi Arabia in 1932, the People's Republic of China in 1949, and so on back to the fall of Carthage. Czechia and Slovakia, which were early, split in 1993.
- Gaps filled: El Salvador from 1979 to 1991, Czechoslovakia from 1969 to 1992 (drawn as Soviet in the source) and Iraq from 2006 to 2013 (drawn as American).

## Every Year: all of history as a moving map

- New page, `every-year.html`: the world's borders from 3400 BC to 2024, played like a film. Five speeds, a timeline, names stretched across each state, a ranking of the largest powers, a log of what changed, and a card for any state with its area over time. Any year can be linked, e.g. `every-year.html#1492`.
- Data: Cliopatria (Seshat Global History Databank, CC BY 4.0). About 80 states start on their real date instead of the next sampled one, two swapped shapes (Persia and the Dutch East Indies, 1895 to 1897) are put right, and Alexander's empire is no longer filed under the Ptolemies.

## 1815 Low Countries corrected

- The source map for 1815 left the Netherlands unnamed and gave Belgium to Austria. They are now one Dutch kingdom, as they were from 1815 to 1830. The eastern Cape, labelled Dutch East Indies, joins the British Cape Colony. `tools/fix_1815.py` makes both corrections.
- The Aboriginal peoples of Australia, missed by the cleanup below, are left blank on the maps from 1600 to 1815 like other peoples without a state.

## 1836: the Republic of Texas

- New history map for the end of 1836. Texas is drawn with the borders it claimed, up the Rio Grande and north to today's Wyoming; it held only the eastern part. Also new: an independent Mexico, Central America and South America (with the Peru-Bolivian Confederation), the shared Oregon Country, Belgium, the first Greek kingdom, the Sikh Empire, and Muhammad Ali's Egypt with Syria. historical-basemaps has no 1836 map, so `tools/make_1836.py` composes one from 1815 and 1871. Approximate.

## 1939 Germany and Poland corrected

- The source map for 1938 gives southern East Prussia to Poland. The 1939 map now takes Poland's borders from the 1930 map, and its real borders add Memel to Germany and separate Slovakia and Hungarian Ruthenia from the Czech lands.

## Only states on the history maps

- Entries in the source maps that are not states are left blank: ways of life ("Plain bison hunters", "Savanna hunter-gatherers"), archaeological cultures ("Hopewell Culture", "Laurel complex") and peoples without a state of their own ("Slavonic tribes", "Khoisan", and the homelands of many Indigenous peoples). 295 names, listed in `tools/non_states.py`; `build_history.py` applies it.

## Real borders on the history maps

- On the built-in maps from AD 1 to 1962, every state the source maps draw is now filled with its real shape, clipped to today's coastline, instead of a mosaic of modern provinces and districts. Toggle it with "Real borders" under Map. Painting, branching and everything after 1962 still work on provinces and districts. The shapes are in `data/history/true/`, built by Empire Revival's `tools/build_true.py`.

## 1861 Germany from the 1815 map

- On the 1861 map, German and Polish lands now come from the 1815 source map (Kraków to Austria) instead of rules applied to 1871, so Hanover, Hesse, Holstein and the other German states appear with their real borders.

## 1. A province-level map editor (Dec 12, 2026)

The first version from another tool showed only countries and had never been tested, so the editor was rebuilt from scratch.

- **Base map:** all 4,596 states and provinces in the world (Natural Earth), with coastlines, lakes and modern country borders. The default projection is Winkel Tripel; Robinson, Equal Earth, Miller, Equirectangular and Mercator are also available.
- **Painting:** create nations with a name and colour, then paint provinces by clicking or dragging. Tools fill a whole province or country, erase, or pick a nation from the map. Undo and redo work for every stroke.
- **Readable maps:** nation names are placed and sized on the map automatically, and bold lines mark the borders between nations.
- **Organizing:** scenarios hold a point-of-divergence note. Each scenario has a timeline of dated snapshots with their own notes, and a play button steps through them.
- **Saving and sharing:** work saves in the browser automatically. Scenarios export and import as JSON, and maps export as PNG or SVG.
- **Bug fixed during testing:** oceans first rendered grey because simplifying the data had turned some provinces inside out. They are now repaired when the map loads.
- **Published** to GitHub Pages.

## 2. Finer detail and better tools (Dec 12, 2026)

- **Detail levels** from continent and country down to district and sub-district, with county-level layers for 14 countries (US, Canada, France, Germany, India, Brazil, Mexico, Russia, China, Australia, Italy, Spain, Japan, Indonesia). They load only when switched on.
- **Fill tools** for district, province, country and continent. Finer units inherit their parent's owner until painted.
- **Brush size** slider (1 to 80 px) with a cursor ring, plus a Hand tool for panning.

## 3. Real-history maps and flag maps (Dec 13, 2026)

- **Built-in history atlas:** real-world maps at milestone years, playable as one timeline from AD 1 to today. **Branch from this map** copies any of them into a new editable scenario, to start a "what if" from that moment.
- **Flag maps:** each nation filled with its flag, cut to the shape of its territory. The history maps use period flags, such as the 34-star US flag in 1861, the Imperial German flag in 1914 and the Soviet flag in 1989. Colonies show their empire's flag. In your own scenarios you can pick from about 300 flags or upload one.
- **True historical borders:** an optional red dashed overlay of the real borders, to compare with the province-snapped maps.

## 4. More milestones (Dec 13, 2026)

The atlas now has 33 maps:

| Era | Maps |
| --- | --- |
| Ancient and medieval | AD 1 (Rome), 500 (after Rome), 800 (Charlemagne), 1066 (Norman Conquest), 1279 (Mongols), 1492 |
| Early modern | 1500, 1530 (Charles V), 1600, 1648 (Westphalia), 1700, 1715 (Utrecht), 1783, 1800 |
| 19th century | 1815 (Congress of Vienna), 1861 (Civil War), 1870, 1878 (Congress of Berlin), 1880, 1900 |
| World wars | 1914, 1920 (post-Versailles), 1930, 1939, 1945 |
| Cold War | 1949 (Iron Curtain), 1960 (Year of Africa), 1962 (Cuban Missile Crisis), 1980, 1980 alliance blocs, 1989 |
| Today | 2000, present day |

## 5. Game-style base maps (Dec 13, 2026)

- Scenarios can be painted on **HOI4 provinces** or **EU5 locations** instead of real-world provinces, chosen under Scenario > Base map. Each base map keeps its own painting, so switching is safe.
- The maps were traced from the blank map images you supplied: every region between border lines became a province, with land, sea zones and wasteland told apart. They were then fitted to real coastlines (98% match for EU5, 91% for HOI4, which distorts the Americas), so every projection, label, flag map and export works on them.
- The images are 2,000 pixels wide, so Europe's densest provinces are merged into larger ones. A full-resolution map image would trace exactly.
- Fill tools act on single provinces on these maps, since they have no countries or states.

## 6. More detail, sharper history borders and population (Dec 14, 2026)

- **District layers for 75 countries**, up from 14: almost all of Europe, Turkey, Iran, the Arab world, Nigeria, Ethiopia, Kenya, South Africa and more of Africa, Pakistan, Bangladesh, Southeast Asia, Korea, Central Asia, Mongolia, and most of Latin America, plus New Zealand. They hold about 20,000 more paintable units.
- **Sharper history borders**: where a real border cut through a modern province, the history maps used to give the whole province to one side. Now the districts on each side get the right owner, so borders such as the partitions of Poland, Native nations in 1492 and 1700 North America, and the 1914 Balkans follow district lines. Countries with such borders switch to district view automatically (marked *auto* under Map), and you can still switch them back.
- **Population estimates**: each nation shows its estimated population, and hovering a province shows its own. On maps dated in the past, figures are scaled to that year (1914 gives about 1.8 billion people worldwide, 1492 about 425 million). They also work on HOI4 and EU5 maps.

## 7. Districts for 74 more countries (Dec 14, 2026)

- District layers for 74 more countries (149 in all), most of them in Africa, the Middle East, Central America, the Caribbean and Asia: Ghana, Mali, Nicaragua, Cuba, Yemen, Nepal, Taiwan, North Korea, Georgia, Armenia, Albania, Cyprus and more.
- The history maps use them: where a border cuts through a province in those countries, the districts on each side now get their own owner. Pre-1900 maps gain the most (1861 went from 714 refined districts to 1,292), and small states such as the Mosquito Coast now show up.
- Existing state numbers stay the same, so links to a state on a history map keep working; new states are added at the end.
- The UK gets wards from the Office for National Statistics (May 2024, Open Government Licence v3.0), merged to about 1,500 units inside the counties, since geoBoundaries stops at counties. The Anglo-Saxon kingdoms of 500 and 800 and the 1066 border with Scotland now follow ward lines.

## How accurate the history maps are

- Borders come from the open historical-basemaps dataset (GPL-3.0). Each modern province goes to whichever state covered most of it, or district by district where a border cuts through it, so borders follow today's province and district lines and are approximate.
- 1861, 1939, 1949, 1962, 1980, 1989 and 2000 have no source map. They are built from nearby years or today's borders with rules in `tools/build_history.py`, and each map's notes say how it was made.
- Errors spotted in the source were fixed, such as Cambodia under Japan in 1938 and colonies shown as independent in 1960. Others may remain.

## Rebuilding the data

- `tools/build_data.py`: base provinces and lakes
- `tools/fetch_admin.py`, `tools/build_admin.py`: district layers
- `tools/build_history.py`: the history atlas
- `tools/fetch_flags.py`: flags
- `tools/build_game_maps.py`: HOI4 and EU5 base maps from map images
- `tools/build_population.py`: population estimates (run after the others)

See the README for sources and licences.
