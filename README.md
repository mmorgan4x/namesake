# Namesake

Swipe through baby names. Namesake learns what you like from the tags on every name (sound, how it looks written down, spelling, popularity, era, origin, style) and keeps a ranked shortlist.

This is the first version: a single-page web app with no backend. Ratings are saved in the browser's `localStorage`, and there is no partner linking yet (see [docs/roadmap.md](docs/roadmap.md)).

## What it does

- **Swipe:** left for no, right for like, up for love. The arrow keys work too, and `Z` undoes. A big LIKE / NOPE / LOVE stamp shows on the card, and the screen edge glows green, red or gold.
- **Girls, Boys or Both:** the app turns pink for girls and blue for boys.
- **No waiting:** the next name is already loaded behind the card, so fast swipes never stall.
- **Reasons on a "no" (optional):** *Too common*, *Too unusual*, *Don't like the sound*, *Not my style*, *Spelling*, *Know someone*. Each reason limits what the app learns from that swipe. *Know someone* teaches it nothing.
- **Learns your taste:** each card says why it was picked ("ends in -a · 2 syllables · vintage comeback"). About one card in eight is a **wildcard** from territory you haven't rated much.
- **Avoids near-duplicates:** spelling variants are grouped into families (Kaitlyn / Caitlin / Katelyn). It also avoids rhymes, same-letter streaks and nickname pairs appearing back to back.
- **Separate taste per gender:** girls and boys get their own profiles. Style-type tastes (popularity, era, origin) carry over between them at about half weight, but sound tags like "ends in -a" don't.
- **My list:** likes and loves ranked by stars, with a separate Top 5 for girls and boys and a "Which do you like more?" picker (always the same gender) to settle ties.
- **Reset all:** the ↺ button in the header erases all ratings and lists, after a second tap to confirm.
- **My taste:** what the app has learned, which kinds of tags matter to you, and your like rate for specific values.
- **Last name preview:** see every name with your surname.

## Run it

```bash
npm start            # serves web/ at http://localhost:8000
```

Or open `web/` with any static file server. Opening `index.html` directly from disk won't work, because the page fetches `names.json`.

## Rebuild the name data

```bash
pip install -r pipeline/requirements.txt
npm run data         # fetch raw data, then write web/names.json and web/meta.json
```

`fetch_data.py` tries the official Social Security Administration file first, which has the newest year. If that download fails, it falls back to a copy that ends in 2017. The committed `web/names.json` was built from the fallback, so **popularity ranks are as of 2015–2017**. Run `npm run data` on a machine that can reach ssa.gov to update them.

## Test

```bash
npm install && npx playwright install chromium   # first time only
npm test
```

The test drives the app in a headless browser as a simulated user who only likes short names ending in -a. It checks that the app learns that taste (at least 20 of the last 30 cards are likes), never repeats a name, shows at most two names from one spelling family, never shows three names in a row with the same first letter, and keeps girls' and boys' tastes apart (girls: ends in -a; boys: ends in -n). It also checks for separate Top 5s and that reset needs two taps.

## Project layout

```
web/            the app (static files, deployable anywhere)
  index.html      UI + recommendation engine, no build step
  names.json      2,458 names with ~20 tags each (generated)
  meta.json       data year range (generated)
pipeline/       builds names.json from raw data
  fetch_data.py   downloads SSA names + CMU Pronouncing Dictionary
  build.py        computes features, spelling families, writes web/names.json
  tags.py         hand-curated origin, style and nickname lists
tests/          headless-browser simulation test
docs/           how it works
```

## Docs

- [docs/algorithm.md](docs/algorithm.md): how taste is learned, how cards are picked, what counts as "too similar"
- [docs/data.md](docs/data.md): every tag, where it comes from, and the `names.json` format
- [docs/roadmap.md](docs/roadmap.md): what's next, including partner linking, and the competitive landscape

## Data sources

- US baby names: Social Security Administration (public domain), via the official zip or the [hadley/babynames](https://github.com/hadley/babynames) package
- Pronunciations: [CMU Pronouncing Dictionary](https://github.com/cmusphinx/cmudict) (BSD-style license)
- Origin, style and nickname tags: hand-curated in `pipeline/tags.py`
