#!/usr/bin/env python3
"""Build the translated home pages and sitemap.xml from index.html.

    python3 tools/build_i18n.py extract   # list every English string that needs a translation
    python3 tools/build_i18n.py check     # report missing or unused translations, write nothing
    python3 tools/build_i18n.py build     # write index.html, <lang>/index.html and sitemap.xml

Workflow: edit the English page, run `extract` to see new or changed strings, add them
to every i18n/<lang>.json (keys are the exact English text), then run `build`.

How strings are cut:
- Plain text between tags is one string.
- An element whose text contains inline markup (<a>, <b>, <strong>, <em>) is one whole
  string, with the inline tags written as numbered placeholders: <a1>…</a1>, <b1>…</b1>.
  Translations may move the placeholders anywhere in the sentence; the build puts the
  original tag (with its attributes) back.
- alt, title and aria-label attributes, the <title>, the translated meta tags and the
  subject of mailto: links are strings too.

The build checks every language before it writes anything. If a single string is
missing it writes no file at all and exits with status 1.
"""
import datetime, html, json, os, re, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://torcidata.com"
# url dir, html lang (= hreflang), og:locale, label in its own language, short code shown in the menu, rtl
LANGS = [
    ("",   "en", "en_GB", "English",   "EN", False),
    ("ar", "ar", "ar_AR", "العربية",    "AR", True),
    ("de", "de", "de_DE", "Deutsch",   "DE", False),
    ("es", "es", "es_ES", "Español",   "ES", False),
    ("fr", "fr", "fr_FR", "Français",  "FR", False),
    ("it", "it", "it_IT", "Italiano",  "IT", False),
    ("no", "nb", "nb_NO", "Norsk",     "NO", False),
    ("pt", "pt", "pt_PT", "Português", "PT", False),
]
EXTRA_SITEMAP = ["studio/", "guides/", "guides/fan-data-analytics/", "guides/season-ticket-renewals/",
                 "guides/sponsorship-with-fan-data/", "guides/womens-sports-sponsorship/",
                 "guides/fan-data-privacy/"]  # English-only pages listed in sitemap.xml
TRANSLATED_ATTRS = ("alt", "title", "aria-label")
TRANSLATED_META = ("description", "og:title", "og:description", "og:image:alt",
                   "twitter:title", "twitter:description", "twitter:image:alt")
INLINE = ("a", "b", "strong", "em")
URL_ATTRS = ("href", "src", "srcset", "poster", "action", "data")
# Text that stays the same in every language.
KEEP = {"Torcidata", "Klaviyo", "Mailchimp", "Brevo", "HubSpot", "Meta Ads", "Google Ads",
        "TikTok Ads", "Shopify", "sales@torcidata.com", "data@torcidata.com", "01", "02", "03",
        "Volodymyr", "Olena", "Bundesliga", "Premier League", "Ligue 1", "LaLiga", "Serie A", "Liga Portugal"}
UI = {"en": ("Language", "Languages"), "ar": ("اللغة", "اللغات"), "de": ("Sprache", "Sprachen"),
      "es": ("Idioma", "Idiomas"), "fr": ("Langue", "Langues"), "it": ("Lingua", "Lingue"),
      "nb": ("Språk", "Språk"), "pt": ("Idioma", "Idiomas")}

SWITCH_START, SWITCH_END = "<!-- lang-switch -->", "<!-- /lang-switch -->"
FOOT_START, FOOT_END = "<!-- lang-footer -->", "<!-- /lang-footer -->"
ALT_START, ALT_END = "<!-- hreflang -->", "<!-- /hreflang -->"

SWITCH_CSS = """
.lang-switch{position:relative}
.lang-switch summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:0 12px;border:1px solid rgba(242,244,241,.35);border-radius:999px;font-size:14px;font-weight:600;color:#f2f4f1}
.lang-switch summary::-webkit-details-marker{display:none}
.lang-switch summary::after{content:'';width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(45deg) translateY(-2px)}
.lang-menu{position:absolute;inset-inline-end:0;top:calc(100% + 8px);z-index:10;background:#0b0f0d;border:1px solid #2a312d;border-radius:12px;padding:6px;display:flex;flex-direction:column;min-width:160px;box-shadow:0 12px 32px rgba(0,0,0,.35)}
.lang-item{color:#f2f4f1 !important;text-decoration:none;padding:10px 12px;border-radius:8px;font-size:15px}
.lang-item:hover{background:#1a221e}
.lang-item[aria-current]{color:#c8f25a !important}"""

# Latin brand fonts stay first so Latin letters and digits keep the brand look; the browser
# falls back glyph by glyph to the Arabic fonts. !important is needed to beat inline styles.
RTL_CSS = """
[dir=rtl] *{letter-spacing:0 !important;font-family:Inter,'Noto Sans Arabic','Segoe UI',Tahoma,system-ui,sans-serif !important}
[dir=rtl] h1,[dir=rtl] h2,[dir=rtl] h3,[dir=rtl] b{font-family:'Space Grotesk','Noto Sans Arabic','Segoe UI',Tahoma,system-ui,sans-serif !important}
[dir=rtl] h1,[dir=rtl] h2,[dir=rtl] h3{line-height:1.3 !important}"""


class Missing(Exception):
    pass


def url(d):
    return f"{SITE}/{d + '/' if d else ''}"


def esc(s):
    return html.escape(s, quote=True).replace("&#x27;", "’")


# ---------- generated blocks ----------

def strip_generated(page):
    for a, b in ((SWITCH_START, SWITCH_END), (FOOT_START, FOOT_END), (ALT_START, ALT_END)):
        page = re.sub(r"\n*" + re.escape(a) + ".*?" + re.escape(b), "", page, flags=re.S)
    page = page.replace(SWITCH_CSS, "").replace(RTL_CSS, "")
    return page


def link(cur, d, prefix):
    return (prefix + (d + "/" if d else "")) or "./"


def hreflang_block():
    lines = [ALT_START]
    for d, hl, *_ in LANGS:
        lines.append(f'<link rel="alternate" hreflang="{hl}" href="{url(d)}">')
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{url("")}">')
    lines.append(ALT_END)
    return "\n".join(lines)


def switcher(cur, prefix):
    """No-JS language menu for the nav (details/summary)."""
    items = []
    for d, hl, _, label, _, _ in LANGS:
        here = ' aria-current="page"' if d == cur[0] else ""
        items.append(f'<a href="{link(cur, d, prefix)}" hreflang="{hl}" lang="{hl}"{here} class="lang-item">{label}</a>')
    return (f'{SWITCH_START}<details class="lang-switch"><summary aria-label="{UI[cur[1]][0]}: {cur[3]}">'
            f'<span aria-hidden="true">{cur[4]}</span></summary><div class="lang-menu">'
            + "".join(items) + f"</div></details>{SWITCH_END}")


def footer_langs(cur, prefix):
    items = []
    for d, hl, _, label, _, _ in LANGS:
        style = ("color: #f2f4f1; font-weight: 600; text-decoration: none" if d == cur[0]
                 else "color: #c9cfca; text-decoration: none")
        here = ' aria-current="page"' if d == cur[0] else ""
        items.append(f'<a href="{link(cur, d, prefix)}" hreflang="{hl}" lang="{hl}"{here} style="{style}">{label}</a>')
    return (f'{FOOT_START}<nav aria-label="{UI[cur[1]][1]}" style="display: flex; flex-wrap: wrap; gap: 8px 20px; '
            f'margin-top: 48px; padding-top: 24px; border-top: 1px solid #2a312d">' + "".join(items) + f"</nav>{FOOT_END}")


def add_shared(page, cur):
    """hreflang links, nav switcher, footer language list and switcher CSS, on every page."""
    prefix = "../" if cur[0] else ""
    page, n0 = re.subn(r'(\n<link rel="icon")', lambda m: "\n" + hreflang_block() + m.group(1), page, count=1)
    page, n1 = re.subn(r'(<div class="nav-actions"[^>]*>)', lambda m: m.group(1) + "\n" + switcher(cur, prefix), page, count=1)
    page, n2 = re.subn(r"(\n</div>\n</footer>)", lambda m: "\n" + footer_langs(cur, prefix) + m.group(1), page, count=1)
    page, n3 = re.subn(r"(html\{scroll-behavior:smooth\})", lambda m: m.group(1) + SWITCH_CSS + (RTL_CSS if cur[5] else ""), page, count=1)
    if (n0, n1, n2, n3) != (1, 1, 1, 1):
        raise SystemExit("index.html: an anchor for the language switcher, footer list, hreflang or CSS was not found")
    return page


# ---------- strings ----------

def inline_units(body):
    """Elements whose content mixes text and inline tags, as (match, inner)."""
    inl = "|".join(INLINE)
    el = r"<(?:%s)\b[^>]*>[^<]*</(?:%s)>" % (inl, inl)
    return re.compile(r"<(p|span|li|h[1-6]|td|th|figcaption|label|button)\b([^>]*)>((?:[^<]|%s)*?%s(?:[^<]|%s)*?)</\1>" % (el, el, el))


def to_placeholders(inner):
    """'Run <a href="x">this</a> now' -> ('Run <a1>this</a1> now', {'a1': '<a href="x">'})."""
    counts, tags = {}, {}

    def rep(m):
        name = m.group(1)
        counts[name] = counts.get(name, 0) + 1
        ph = f"{name}{counts[name]}"
        tags[ph] = m.group(0)[: m.group(0).index(">") + 1]
        return f"<{ph}>{m.group(2)}</{ph}>"

    text = re.sub(r"<(%s)\b[^>]*>([^<]*)</\1>" % "|".join(INLINE), rep, inner)
    return html.unescape(text), tags


def from_placeholders(text, tags, where):
    out, pos = [], 0
    for m in re.finditer(r"<(([a-z]+)\d+)>(.*?)</\1>", text, flags=re.S):
        ph, name, content = m.group(1), m.group(2), m.group(3)
        if ph not in tags:
            raise Missing(f"{where}: unknown placeholder <{ph}>")
        out.append(esc(text[pos:m.start()]))
        out.append(tags[ph] + esc(content) + f"</{name}>")
        pos = m.end()
    out.append(esc(text[pos:]))
    used = set(re.findall(r"<([a-z]+\d+)>", text))
    if used != set(tags):
        raise Missing(f"{where}: placeholders {sorted(set(tags) - used)} missing in translation")
    return "".join(out)


class Translator:
    def __init__(self, table):
        self.table, self.missing, self.used = table, set(), set()

    def __call__(self, s):
        key = html.unescape(s).strip()
        if not key or key in KEEP or not re.search(r"[^\W\d_]", key):
            return s
        if key not in self.table:
            self.missing.add(key)
            return s
        self.used.add(key)
        lead, trail = re.match(r"^\s*", s).group(0), re.search(r"\s*$", s).group(0)
        return lead + esc(self.table[key]) + trail

    def unit(self, inner):
        key, tags = to_placeholders(inner)
        key = key.strip()
        if key not in self.table:
            self.missing.add(key)
            return inner
        self.used.add(key)
        lead, trail = re.match(r"^\s*", inner).group(0), re.search(r"\s*$", inner).group(0)
        return lead + from_placeholders(self.table[key], tags, key[:40]) + trail


class Recorder(Translator):
    """Collects the strings instead of translating them (for `extract`)."""
    def __init__(self):
        super().__init__({})
        self.order = []

    def __call__(self, s):
        key = html.unescape(s).strip()
        if key and key not in KEEP and re.search(r"[^\W\d_]", key) and key not in self.order:
            self.order.append(key)
        return s

    def unit(self, inner):
        key = to_placeholders(inner)[0].strip()
        if key not in self.order:
            self.order.append(key)
        return inner


def translate_body(body, t):
    # 1. whole sentences with inline markup
    # (kept aside as \x00n\x00 so the text-node pass below doesn't see their fragments)
    held = []

    def hold(m):
        held.append(t.unit(m.group(3)))
        return f"<{m.group(1)}{m.group(2)}>\x00{len(held) - 1}\x00</{m.group(1)}>"

    body = inline_units(body).sub(hold, body)
    # 2. remaining plain text nodes (skip script/style content)
    parts = re.split(r"(<(?:script|style)\b.*?</(?:script|style)>)", body, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r">([^<]+)<", lambda m: ">" + (t(m.group(1)) if m.group(1).strip() else m.group(1)) + "<", parts[i])
    body = "".join(parts)
    # 3. attributes
    body = re.sub(r'\b(%s)="([^"]+)"' % "|".join(TRANSLATED_ATTRS), lambda m: f'{m.group(1)}="{t(m.group(2))}"', body)
    # 4. mailto subjects
    def subj(m):
        val = urllib.parse.unquote(m.group(2))
        new = html.unescape(t(val))
        return m.group(1) + urllib.parse.quote(new, safe="")
    body = re.sub(r'(href="mailto:[^"?]*\?(?:[^"]*&)?subject=)([^"&]+)', subj, body)
    body = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], body)
    return body


def translate_head(head, t):
    head = re.sub(r"<title>(.*?)</title>", lambda m: f"<title>{t(m.group(1))}</title>", head)
    head = re.sub(r'(<meta (?:name|property)="([^"]+)" content=")([^"]*)(">)',
                  lambda m: m.group(1) + (t(m.group(3)) if m.group(2) in TRANSLATED_META else m.group(3)) + m.group(4),
                  head)
    return head


def strings(src):
    r = Recorder()
    head, body = src.split("<body>", 1)
    translate_head(head, r)
    translate_body(strip_generated(body), r)
    return r.order


# ---------- paths and structured data ----------

def is_relative(u):
    return not re.match(r"^(#|/|[a-zA-Z][a-zA-Z0-9+.-]*:)", u) and u != ""


def rebase(page):
    """Every relative URL gets ../ because translated pages sit one folder down."""
    def one(u):
        return "../" + u if is_relative(u) else u

    def attr(m):
        name, val = m.group(1), m.group(2)
        if name == "srcset":
            val = ", ".join(one(p.strip().split(" ", 1)[0]) + ("" if " " not in p.strip() else " " + p.strip().split(" ", 1)[1])
                            for p in val.split(","))
        else:
            val = one(val)
        return f'{name}="{val}"'

    page = re.sub(r'\b(%s)="([^"]*)"' % "|".join(URL_ATTRS), attr, page)
    page = re.sub(r"url\((['\"]?)([^)'\"]+)\1\)", lambda m: f"url({m.group(1)}{one(m.group(2))}{m.group(1)})", page)
    return page


def ld_json(head, cur, title, desc):
    m = re.search(r'(<script type="application/ld\+json">\n)(.*?)(\n</script>)', head, flags=re.S)
    if not m:
        return head
    data = json.loads(m.group(2))
    graph = [n for n in data["@graph"] if n.get("@type") != "WebPage"]
    graph.append({
        "@type": "WebPage",
        "@id": url(cur[0]) + "#webpage",
        "url": url(cur[0]),
        "name": html.unescape(title),
        "description": html.unescape(desc),
        "inLanguage": cur[1],
        "isPartOf": {"@id": f"{SITE}/#website"},
        "about": {"@id": f"{SITE}/#organization"},
        "primaryImageOfPage": f"{SITE}/assets/brand/torcidata-og-image.png",
    })
    data["@graph"] = graph
    text = json.dumps(data, ensure_ascii=False, indent=2)
    return head[: m.start()] + m.group(1) + text + m.group(3) + head[m.end():]


# ---------- pages ----------

def make_page(src, cur, t):
    d, hl, locale, label, code, rtl = cur
    base = strip_generated(src)
    head, body = base.split("<body>", 1)
    if t is not None:
        head = translate_head(head, t)
        body = translate_body(body, t)
    if d:
        head, body = rebase(head), rebase(body)
        # The studio, the demo data and the guides are English only.
        body = re.sub(r'(<a href="\.\./(?:studio|data|guides)/[^"]*")(?![^>]*hreflang)', r'\1 hreflang="en"', body)
    head = re.sub(r'<html lang="[^"]*"[^>]*>', f'<html lang="{"en-GB" if not d else hl}"' + (' dir="rtl"' if rtl else "") + ">", head, count=1)
    head = head.replace('<meta property="og:locale" content="en_GB">', f'<meta property="og:locale" content="{locale}">')
    head = head.replace(f'<link rel="canonical" href="{SITE}/">', f'<link rel="canonical" href="{url(d)}">')
    head = head.replace(f'<meta property="og:url" content="{SITE}/">', f'<meta property="og:url" content="{url(d)}">')
    title = re.search(r"<title>(.*?)</title>", head).group(1)
    desc = re.search(r'<meta name="description" content="([^"]*)">', head).group(1)
    head = ld_json(head, cur, title, desc)
    if rtl:
        body = body.replace("→", "←")
    return add_shared(head + "<body>" + body, cur)


def sitemap(pages_changed):
    path = os.path.join(ROOT, "sitemap.xml")
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    lastmod = dict(re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", old))
    today = datetime.date.today().isoformat()
    alts = "\n".join(f'    <xhtml:link rel="alternate" hreflang="{hl}" href="{url(d)}"/>' for d, hl, *_ in LANGS)
    alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{url("")}"/>'
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for d, *_ in LANGS:
        loc = url(d)
        mod = today if pages_changed.get(d) or loc not in lastmod else lastmod[loc]
        out += ["  <url>", f"    <loc>{loc}</loc>", f"    <lastmod>{mod}</lastmod>", alts, "  </url>"]
    for extra in EXTRA_SITEMAP:
        loc = f"{SITE}/{extra}"
        out += ["  <url>", f"    <loc>{loc}</loc>", f"    <lastmod>{lastmod.get(loc, today)}</lastmod>", "  </url>"]
    out += ["</urlset>", ""]
    return "\n".join(out)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    src_path = os.path.join(ROOT, "index.html")
    src = open(src_path, encoding="utf-8").read()
    if mode == "extract":
        print(json.dumps(strings(src), ensure_ascii=False, indent=1))
        return

    keys = set(strings(src))
    outputs, problems = {}, []
    outputs[""] = make_page(src, LANGS[0], None)
    for cur in LANGS[1:]:
        table = json.load(open(os.path.join(ROOT, "i18n", cur[0] + ".json"), encoding="utf-8"))
        t = Translator(table)
        try:
            outputs[cur[0]] = make_page(src, cur, t)
        except Missing as e:
            problems.append(f"{cur[0]}: {e}")
        for m in sorted(t.missing):
            problems.append(f"{cur[0]}: missing translation: {m}")
        unused = sorted(set(table) - keys)
        if unused and mode == "check":
            for u in unused:
                print(f"{cur[0]}: unused key (safe to delete): {u}")

    if problems:
        print("\n".join(problems), file=sys.stderr)
        print("Nothing was written.", file=sys.stderr)
        sys.exit(1)
    if mode == "check":
        print("All translations complete.")
        return

    changed = {}
    for d, page in outputs.items():
        path = os.path.join(ROOT, d, "index.html") if d else src_path
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        changed[d] = old != page
    files = {os.path.join(ROOT, d, "index.html") if d else src_path: page for d, page in outputs.items()}
    files[os.path.join(ROOT, "sitemap.xml")] = sitemap(changed)
    for path, content in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path) or open(path, encoding="utf-8").read() != content:
            open(path, "w", encoding="utf-8").write(content)
            print("wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
