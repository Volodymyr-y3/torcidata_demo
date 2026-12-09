#!/usr/bin/env python3
"""Build the translated home pages from index.html.

    python3 tools/build_i18n.py extract   # list every English string that needs a translation
    python3 tools/build_i18n.py build     # write <lang>/index.html for every i18n/<lang>.json

Edit the English page, run `extract` to see new or changed strings, add them to each
i18n/<lang>.json (keys are the exact English text), then run `build`. The build stops
if any string is missing, so a translated page never mixes in English by accident.
"""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://torcidata.com"
# url dir, html lang, hreflang, og:locale, label in its own language, rtl
LANGS = [
    ("",   "en-GB", "en", "en_GB", "English",   False),
    ("ar", "ar",    "ar", "ar_AR", "العربية",    True),
    ("de", "de",    "de", "de_DE", "Deutsch",   False),
    ("es", "es",    "es", "es_ES", "Español",   False),
    ("fr", "fr",    "fr", "fr_FR", "Français",  False),
    ("it", "it",    "it", "it_IT", "Italiano",  False),
    ("no", "nb",    "no", "nb_NO", "Norsk",     False),
    ("pt", "pt-PT", "pt", "pt_PT", "Português", False),
]
TRANSLATED_ATTRS = ("alt", "title", "aria-label")
TRANSLATED_META = ("description", "og:title", "og:description", "og:image:alt",
                   "twitter:title", "twitter:description", "twitter:image:alt")
# Text that stays the same in every language.
KEEP = {"Torcidata", "Klaviyo", "Mailchimp", "Brevo", "HubSpot", "Meta Ads", "Google Ads",
        "TikTok Ads", "Shopify", "sales@torcidata.com", "data@torcidata.com", "01", "02", "03"}

SWITCH_START, SWITCH_END = "<!-- lang-switch -->", "<!-- /lang-switch -->"
FOOT_START, FOOT_END = "<!-- lang-footer -->", "<!-- /lang-footer -->"
ALT_START, ALT_END = "<!-- hreflang -->", "<!-- /hreflang -->"


def url(d):
    return f"{SITE}/{d + '/' if d else ''}"


def split_page(src):
    head, body = src.split("<body>", 1)
    return head, body


def text_nodes(fragment):
    """Yield (match, text) for text between tags, skipping comments."""
    for m in re.finditer(r">([^<]+)<", fragment):
        t = m.group(1)
        if t.strip():
            yield m, t


def strings(src):
    head, body = split_page(src)
    out = []
    t = re.search(r"<title>(.*?)</title>", head).group(1)
    out.append(html.unescape(t))
    for m in re.finditer(r'<meta (?:name|property)="([^"]+)" content="([^"]*)">', head):
        if m.group(1) in TRANSLATED_META:
            out.append(html.unescape(m.group(2)))
    body = strip_generated(body)
    for _, t in text_nodes(body):
        out.append(html.unescape(t.strip()))
    for m in re.finditer(r'\b(%s)="([^"]+)"' % "|".join(TRANSLATED_ATTRS), body):
        out.append(html.unescape(m.group(2)))
    seen, uniq = set(), []
    for s in out:
        if s not in seen and s not in KEEP:
            seen.add(s); uniq.append(s)
    return uniq


def strip_generated(body):
    for a, b in ((SWITCH_START, SWITCH_END), (FOOT_START, FOOT_END)):
        body = re.sub(r"\n*" + re.escape(a) + ".*?" + re.escape(b), "", body, flags=re.S)
    return body


def tr(s, table, missing):
    key = html.unescape(s)
    if key in KEEP:
        return s
    if key not in table:
        missing.add(key)
        return s
    return html.escape(table[key], quote=True).replace("&#x27;", "’")


def hreflang_block(prefix):
    lines = [ALT_START]
    for d, _, hl, *_ in LANGS:
        lines.append(f'<link rel="alternate" hreflang="{hl}" href="{url(d)}">')
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{url("")}">')
    lines.append(ALT_END)
    return "\n".join(lines)


UI = {"en": ("Language", "Languages"), "ar": ("اللغة", "اللغات"), "de": ("Sprache", "Sprachen"),
      "es": ("Idioma", "Idiomas"), "fr": ("Langue", "Langues"), "it": ("Lingua", "Lingue"),
      "no": ("Språk", "Språk"), "pt": ("Idioma", "Idiomas")}


def switcher(cur, prefix):
    """No-JS language menu for the nav (details/summary)."""
    code = cur[2].upper()
    items = []
    for d, lang, hl, _, label, _ in LANGS:
        href = prefix + (d + "/" if d else "")
        if not href:
            href = "./"
        here = ' aria-current="page"' if d == cur[0] else ""
        items.append(f'<a href="{href}" hreflang="{hl}" lang="{lang}"{here} class="lang-item">{label}</a>')
    return (f'{SWITCH_START}<details class="lang-switch"><summary aria-label="{UI[cur[2]][0]}: {cur[4]}">'
            f'<span aria-hidden="true">{code}</span></summary><div class="lang-menu">'
            + "".join(items) + f"</div></details>{SWITCH_END}")


def footer_langs(cur, prefix):
    items = []
    for d, lang, hl, _, label, _ in LANGS:
        href = prefix + (d + "/" if d else "") or "./"
        style = "color: #f2f4f1; font-weight: 600; text-decoration: none" if d == cur[0] else "color: #c9cfca; text-decoration: none"
        here = ' aria-current="page"' if d == cur[0] else ""
        items.append(f'<a href="{href}" hreflang="{hl}" lang="{lang}"{here} style="{style}">{label}</a>')
    return (f'{FOOT_START}<nav aria-label="{UI[cur[2]][1]}" style="display: flex; flex-wrap: wrap; gap: 8px 20px; '
            f'margin-top: 48px; padding-top: 24px; border-top: 1px solid #2a312d">' + "".join(items) + f"</nav>{FOOT_END}")


RTL_CSS = """
[dir=rtl] *{letter-spacing:0 !important}
[dir=rtl] div{font-family:'Noto Sans Arabic','Segoe UI',Tahoma,system-ui,sans-serif}
[dir=rtl] h1,[dir=rtl] h2,[dir=rtl] h3{font-family:'Noto Sans Arabic','Segoe UI',Tahoma,system-ui,sans-serif !important;line-height:1.3 !important}
"""


def localise(src, cur, table):
    d, lang, hl, locale, label, rtl = cur
    prefix = "../" if d else ""
    missing = set()
    head, body = split_page(src)

    # Paths: translated pages sit one folder down.
    if d:
        for p in ("assets/", "studio/", "data/", "opening/"):
            head = head.replace(f'href="{p}', f'href="../{p}').replace(f"url({p}", f"url(../{p}")
            body = body.replace(f'href="{p}', f'href="../{p}').replace(f'src="{p}', f'src="../{p}')
        head = re.sub(r'<script type="application/ld\+json">.*?</script>\n', "", head, flags=re.S)

    head = head.replace('<html lang="en-GB">', f'<html lang="{lang}"' + (' dir="rtl"' if rtl else "") + ">")
    head = re.sub(r"<title>(.*?)</title>", lambda m: f"<title>{tr(m.group(1), table, missing)}</title>", head)
    head = re.sub(r'(<meta (?:name|property)="([^"]+)" content=")([^"]*)(">)',
                  lambda m: m.group(1) + (tr(m.group(3), table, missing) if m.group(2) in TRANSLATED_META else m.group(3)) + m.group(4),
                  head)
    head = head.replace('<meta property="og:locale" content="en_GB">', f'<meta property="og:locale" content="{locale}">')
    head = head.replace(f'<link rel="canonical" href="{SITE}/">', f'<link rel="canonical" href="{url(d)}">')
    head = head.replace(f'<meta property="og:url" content="{SITE}/">', f'<meta property="og:url" content="{url(d)}">')
    if rtl:
        head = head.replace("html{scroll-behavior:smooth}", "html{scroll-behavior:smooth}" + RTL_CSS)

    body = strip_generated(body)
    body = re.sub(r">([^<]+)<", lambda m: ">" + (re.sub(r"^(\s*)(.*?)(\s*)$", lambda n: n.group(1) + tr(n.group(2), table, missing) + n.group(3), m.group(1), flags=re.S) if m.group(1).strip() else m.group(1)) + "<", body)
    body = re.sub(r'\b(%s)="([^"]+)"' % "|".join(TRANSLATED_ATTRS),
                  lambda m: f'{m.group(1)}="{tr(m.group(2), table, missing)}"', body)
    if rtl:
        body = body.replace("→", "←")
    return head + "<body>" + body, missing


def add_shared(page, cur):
    """Insert hreflang links, nav switcher and footer language list (all languages, English too)."""
    prefix = "../" if cur[0] else ""
    page = re.sub(re.escape(ALT_START) + ".*?" + re.escape(ALT_END) + "\n", "", page, flags=re.S)
    page = page.replace('<link rel="icon"', hreflang_block(prefix) + '\n<link rel="icon"', 1)
    page = strip_generated(page)
    # nav: the switcher sits inside .nav-actions, before the "Talk to us" button
    page, n1 = re.subn(r'(<div class="nav-actions"[^>]*>)', lambda m: m.group(1) + "\n" + switcher(cur, prefix), page, count=1)
    # footer: language list at the very bottom, inside the wrap
    page, n2 = re.subn(r'(</div>\n</footer>)', lambda m: footer_langs(cur, prefix) + "\n" + m.group(1), page, count=1)
    assert n1 == 1 and n2 == 1, "nav or footer anchor not found"
    return page


SWITCH_CSS = """
.lang-switch{position:relative}
.lang-switch summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:0 12px;border:1px solid rgba(242,244,241,.35);border-radius:999px;font-size:14px;font-weight:600;color:#f2f4f1}
.lang-switch summary::-webkit-details-marker{display:none}
.lang-switch summary::after{content:'';width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(45deg) translateY(-2px)}
.lang-menu{position:absolute;inset-inline-end:0;top:calc(100% + 8px);z-index:10;background:#0b0f0d;border:1px solid #2a312d;border-radius:12px;padding:6px;display:flex;flex-direction:column;min-width:160px;box-shadow:0 12px 32px rgba(0,0,0,.35)}
.lang-item{color:#f2f4f1 !important;text-decoration:none;padding:10px 12px;border-radius:8px;font-size:15px}
.lang-item:hover{background:#1a221e}
.lang-item[aria-current]{color:#c8f25a !important}
"""


def ensure_switch_css(page):
    if ".lang-switch{" in page:
        return page
    return page.replace("html{scroll-behavior:smooth}", "html{scroll-behavior:smooth}" + SWITCH_CSS.rstrip("\n"), 1)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    src_path = os.path.join(ROOT, "index.html")
    src = open(src_path, encoding="utf-8").read()
    if mode == "extract":
        print(json.dumps(strings(src), ensure_ascii=False, indent=1))
        return
    # English page: shared parts only.
    en = ensure_switch_css(add_shared(src, LANGS[0]))
    open(src_path, "w", encoding="utf-8").write(en)
    failed = False
    for cur in LANGS[1:]:
        table = json.load(open(os.path.join(ROOT, "i18n", cur[0] + ".json"), encoding="utf-8"))
        page, missing = localise(en, cur, table)
        page = add_shared(page, cur)
        if missing:
            failed = True
            print(f"{cur[0]}: {len(missing)} missing", file=sys.stderr)
            for m in sorted(missing):
                print("   ", m, file=sys.stderr)
            continue
        os.makedirs(os.path.join(ROOT, cur[0]), exist_ok=True)
        open(os.path.join(ROOT, cur[0], "index.html"), "w", encoding="utf-8").write(page)
        print("wrote", cur[0] + "/index.html")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
