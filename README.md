# Torcidata: demo site

Fan data that brings sponsors to teams, and teams to sponsors: for professional teams in any sport, men’s and women’s.

- `index.html`: the landing page
- `studio/`: the live demo. A browser-only workbench with a fictional club (Kingsmere Athletic) built in. Click **Football club sample**.
- `data/kingsmere_athletic_dataset.zip`: the fictional demo dataset (13 CSV files and a data dictionary)

Everything runs in the visitor's browser. The site sets no cookies, loads nothing from third parties, and the studio's security policy blocks every network request, so no data can leave the page.

## Fan data coding in the studio

**Clean & protect** replaces emails, phones and customer numbers with codes before a club shares files. A code is `<kind>_<key ID>_<24 hex digits>` (`em` email, `ph` phone, `id` customer number, `or` order or ticket number, `nm` name), taken from HMAC-SHA256 of the cleaned value under a random 256-bit key. Only the club holds the key, in its own key file; the studio never stores it. Changing how values are cleaned or coded breaks the link with files coded earlier.

Audience files for Meta, Google and TikTok use standard SHA-256, because those platforms require it.

Test with `node tools/test_studio_coding.cjs` (needs Playwright and its Chromium).



## Languages

The home page is published in English (`/`), Arabic (`/ar/`), German (`/de/`), Spanish (`/es/`), French (`/fr/`), Italian (`/it/`), Norwegian (`/no/`) and Portuguese (`/pt/`). The translated pages and `sitemap.xml` are generated, so don't edit them by hand:

1. Edit `index.html` (English).
2. Run `python3 tools/build_i18n.py extract` to list the strings, and add any new or changed ones to every `i18n/<lang>.json`. A sentence that contains a link or bold text is one string, with the tags written as `<a1>…</a1>`, `<b1>…</b1>`; translations can move them anywhere in the sentence.
3. Run `python3 tools/build_i18n.py check` to see what is missing, then `python3 tools/build_i18n.py build`. It rewrites each `<lang>/index.html`, the language menu, hreflang tags, structured data and `sitemap.xml`. If any translation is missing it writes nothing and exits with an error.
