# Torcidata: demo site

Actionable fan data for professional sports clubs and teams.

- `index.html`: the landing page
- `studio/`: the live demo. A browser-only workbench with a fictional club (Kingsmere Athletic) built in. Click **Football club sample**.
- `data/kingsmere_athletic_dataset.zip`: the fictional demo dataset (13 CSV files and a data dictionary)

Everything runs in the visitor's browser. The site sets no cookies, loads nothing from third parties, and the studio's security policy blocks every network request, so no data can leave the page.

## Publish on GitHub Pages (free)

1. Create a new **public** repository on GitHub, for example `torcidata-demo`.
2. Upload the contents of this folder to the repository root: **Add file → Upload files**, then drag everything in, including the hidden `.nojekyll` file.
3. Go to **Settings → Pages → Build and deployment**, set Source to **Deploy from a branch**, Branch to **main** and folder to **/ (root)**, then **Save**.
4. After a minute the site is live at `https://<your-username>.github.io/torcidata-demo/`, with the demo at `/studio/`.

Before sharing, replace `[FOUNDER NAME]` and `[YOUR EMAIL]` in `index.html`.

Fonts: Inter and Space Grotesk (SIL Open Font License, licence files in `assets/fonts`). Libraries in the studio: AlaSQL and SheetJS (licences in their headers).
