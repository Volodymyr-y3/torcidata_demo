# Torcidata: demo site

Actionable fan data for professional sports clubs and teams.

- `index.html`: the landing page
- `studio/`: the live demo. A browser-only workbench with a fictional club (Kingsmere Athletic) built in. Click **Football club sample**.
- `data/kingsmere_athletic_dataset.zip`: the fictional demo dataset (13 CSV files and a data dictionary)

Everything runs in the visitor's browser. The site sets no cookies, loads nothing from third parties, and the studio's security policy blocks every network request, so no data can leave the page.



## Languages

The home page is published in English (`/`), Arabic (`/ar/`), German (`/de/`), Spanish (`/es/`), French (`/fr/`), Italian (`/it/`), Norwegian (`/no/`) and Portuguese (`/pt/`). The translated pages are generated, so don't edit them by hand:

1. Edit `index.html` (English).
2. Run `python3 tools/build_i18n.py extract` to list the strings, and add any new or changed ones to every `i18n/<lang>.json`.
3. Run `python3 tools/build_i18n.py build`. It rewrites each `<lang>/index.html`, the language switcher and the hreflang tags, and stops if a translation is missing.
