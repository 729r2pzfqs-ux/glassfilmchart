# glassfilmchart.com

Window tint and glass film reference: tint visualiser, tint percentage pages,
VLT calculator and home window film guides.

## Build

    python3 generate.py

Reads `data/*.yaml`, copies `static/` and writes the site to `docs/`, which
GitHub Pages serves from `main`. Needs Python 3 with PyYAML. No Node, no framework.

The build fails if a meta description is not unique or not 120 to 160
characters, if a title repeats, or if an internal link is broken.

## Layout

- `generate.py`: layout, the inline SVG tint visualiser, all page builders, QC
- `data/tints.yaml`: tint percentage pages and the look/privacy/night bands
- `data/guides.yaml`: film type and home film guides
- `static/`: CSS, JS, fonts, images (copied verbatim)
- `docs/`: generated output, do not edit by hand

## Rules

- No invented numbers. State tint law figures are only added after checking
  the state's own statute or agency page, with a source link and date.
- Analytics, AdSense and the Amazon tag are switched off until their IDs are
  set at the top of `generate.py`. With `GA_ID` set, the consent defaults are
  emitted first in `<head>`.
