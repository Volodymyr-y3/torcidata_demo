# Torcidata: demo site

Fan data that brings sponsors to teams, and teams to sponsors: for professional teams in any sport, men’s and women’s.

- `index.html`: the landing page
- `studio/`: the live demo. A browser-only workbench with a fictional club (Kingsmere Athletic) built in. Click **Football club sample**.
- `data/kingsmere_athletic_dataset.zip`: the fictional demo dataset (13 CSV files and a data dictionary)

Everything runs in the visitor's browser. The site sets no cookies, loads nothing from third parties, and the studio's security policy blocks every network request, so no data can leave the page.



## Languages

The home page is published in English (`/`), Arabic (`/ar/`), German (`/de/`), Spanish (`/es/`), French (`/fr/`), Italian (`/it/`), Norwegian (`/no/`) and Portuguese (`/pt/`). The translated pages and `sitemap.xml` are generated, so don't edit them by hand:

1. Edit `index.html` (English).
2. Run `python3 tools/build_i18n.py extract` to list the strings, and add any new or changed ones to every `i18n/<lang>.json`. A sentence that contains a link or bold text is one string, with the tags written as `<a1>…</a1>`, `<b1>…</b1>`; translations can move them anywhere in the sentence.
3. Run `python3 tools/build_i18n.py check` to see what is missing, then `python3 tools/build_i18n.py build`. It rewrites each `<lang>/index.html`, the language menu, hreflang tags, structured data and `sitemap.xml`. If any translation is missing it writes nothing and exits with an error.

## Guides and AI search

- `guides/` holds short English pages that each answer one question teams or brands ask. Edit them as plain HTML. When you add a guide, link it from `guides/index.html` and the footer of `index.html`, add it to `EXTRA_SITEMAP` in `tools/build_i18n.py`, and list it in `llms.txt`.
- `llms.txt` is a plain summary of the company and its pages for AI assistants.
