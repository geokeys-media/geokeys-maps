# Town map

Name a town. Get a poster of it.

| Mthatha, South Africa | Gqeberha, South Africa | Budapest, Hungary |
|---|---|---|
| ![Map poster of Mthatha](examples/mthatha.svg) | ![Map poster of Gqeberha](examples/gqeberha.svg) | ![Map poster of Budapest](examples/budapest.svg) |

It is free. There is nothing to sign up for and nothing to install except Python.

## What you get

- **A poster**, as an SVG file. It opens in any web browser and stays sharp at any size. The shape is 1080x1350 for a post, or 1080x1920 for a story.
- **The map data**, as a GeoJSON file. You can redraw from it without internet, or open it in a mapping tool such as QGIS.

The map shows roads by size, railways, rivers, lakes, the sea, beaches and green space. It adds buildings when you zoom in to 2 km or less, and the town boundary when the place search returns one.

## 3 ways to use it

First, download this repo: press the green **Code** button on GitHub, then **Download ZIP**, and unzip it.

### 1. Claude Code

Copy the `town-map` folder into `.claude/skills/` in your project, or into `~/.claude/skills/` to have it everywhere. Then type:

> Make a map of Mthatha, South Africa

### 2. Claude or ChatGPT in the browser

Upload these 3 files to a chat: `SKILL.md`, `town_map.py` and `bebas_neue_glyphs.json`. Then type:

> Read SKILL.md and make a map of Mthatha, South Africa.

These chats often cannot reach the internet. If so, the assistant will give you a few steps to fetch the data yourself and upload it. You can also upload a `.geojson` that you made with way 3, and ask for new colours, sizes or titles.

### 3. Your own computer

You need Python 3.9 or newer. Open a terminal in the `town-map` folder and run:

```
python3 town_map.py "Mthatha, South Africa"
```

On Windows, type `py` instead of `python3`. Some more to try:

```
python3 town_map.py "Budapest, Hungary" --theme jacaranda --radius 5
python3 town_map.py "Kotor, Montenegro" --size story --radius 1.8
python3 town_map.py --input mthatha.geojson --theme lagoon --title "Home"
```

`--radius` is the distance in km from the centre to the left and right edge. There are 3 themes: `veld`, `lagoon` and `jacaranda`. Run `python3 town_map.py --help` to see every option.

To get a PNG, open the SVG in a browser and take a screenshot, or export it from a free tool such as Inkscape.

## The credit you must keep

The map data comes from [OpenStreetMap](https://www.openstreetmap.org), made by volunteers. It is under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). This is what that means for you. It is a plain summary, not legal advice.

- **Posting or printing the poster.** You may, also for business. Keep "© OpenStreetMap contributors" readable on the map or right next to it. In print, also show the address openstreetmap.org/copyright. The poster already has both.
- **In a video.** If the map is a major part of the video, keep the credit on the map long enough to read. Also put openstreetmap.org/copyright in the end credits or the description.
- **Sharing the data file.** If you publish the `.geojson`, or a changed version of it, it must stay under the ODbL. Keep the credit and the link to the licence.
- **If someone asks.** When you publish a poster, people who receive it can ask for the map data behind it. Keep the `.geojson`.

Sources: [OpenStreetMap attribution guidelines](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines) and [licence FAQ](https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ), read on 24 December 2026.

The letters are from Bebas Neue by Dharma Type, under the SIL Open Font License. The licence text is in `BebasNeue-OFL.txt`.

## Be kind to the free servers

- **Place search** uses Nominatim, run by the OpenStreetMap Foundation. Its [rules](https://operations.osmfoundation.org/policies/nominatim/) allow at most 1 search a second for all users of an app together. Bulk searching is discouraged, and autocomplete and scraping are forbidden. Do not type private information into a search. This tool spaces its searches and remembers the answers for 30 days. If you build it into something with many users, run your own search server and set it with `--nominatim`.
- **Map data** comes from the Overpass server run by [Private.coffee](https://overpass.private.coffee/). If that is busy, the tool tries [dresel.systems](https://ovp.dresel.systems/), which covers most of the world. A few border areas and small islands have no second server, so there the tool asks you to try again later. Both are free. Downloads are remembered for 14 days.
- The best known Overpass server, overpass-api.de, strongly discourages use by apps, so this tool leaves it alone.

## If something goes wrong

| Message | What to do |
|---|---|
| Could not find the place | Check the spelling and add the country |
| Wrong town | Add the province or country, or use `--lat` and `--lon` |
| Servers could not help right now | Wait a few minutes, or use a smaller `--radius` |
| Python could not check the secure connection | On a Mac, run `Install Certificates.command` in Applications > Python |

## Known limits

- The map is only as complete as OpenStreetMap. A blank area can mean nobody has mapped it yet.
- Many towns have no boundary in OpenStreetMap, or the place search does not return it. Then none is drawn.
- If a coastline or lake is broken in the data, the tool leaves it out and tells you.
- Places close to the poles, or across the 180 degree line in the Pacific, are not supported.
- Place names are in English when OpenStreetMap has one. Use `--title` for another name.

To run the tests: `python3 -m unittest discover -s tests`
