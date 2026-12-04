# County-Wide Food Assistance Directory

Interactive directory of food pantries, soup kitchens, SNAP, WIC, senior meals, school programs, and farmers markets across Orange County, NY.

## What goes where

The project root is the website. These files are what visitors open:

- `index.html` — directory. Generated. Do not edit.
- `benefits.html` — benefits and programs. Generated. Do not edit.
- `sw.js` — offline cache. Edit this when the cached file list changes, and bump the cache name.
- `logo_county_seal.png`
- `thanksgiving.html` — redirect to the archived Thanksgiving page
- `archive/` — past seasonal pages, kept off the homepage

Edit files in `source/`, then rebuild:

- `source/page.template.html` and `source/benefits.template.html` — layout and copy, including the translated “updated” lines
- `source/directory.json` — the data both pages are built from, including `meta.updated`
- `source/Food Assistance Locations.xlsx` — location edits. Use the All Locations tab only.
- `source/town-directory-june-2026.pdf` — the June 2026 town directory this site started from
- `source/reference/` — older splits of the data (`sites.json`, `programs.json`, `program_locations.json`). The site does not read these.

## Update the directory

1. Edit only the All Locations tab in `source/Food Assistance Locations.xlsx` and save. Leave “ID (do not edit)” blank on a new row. Delete a row to remove a location.
2. From the project root:

```bash
python3 source/import_locations.py
python3 source/generate.py
```

`import_locations.py` updates only the `sites` list in `directory.json`. Change `meta` and `programs` in `directory.json` directly. When the content changes, set `meta.updated` and the same date in both templates, then run `generate.py`.

## Archive a seasonal page

Move the page into `archive/`, point its home links at `../index.html` and the seal at `../logo_county_seal.png`, and leave a short redirect at the old address. Do not add it to the homepage or to the precache list in `sw.js`.

## Analytics

See [ANALYTICS.md](ANALYTICS.md) for PostHog / GA4 custom events (`location_click`, `location_action`, and older helpers) and the GA4 custom dimensions to register.

## Leave out of the folder

Excel lock files (`~$*`), downloaded tool archives (`*.tgz`), and macOS `._*` files.
