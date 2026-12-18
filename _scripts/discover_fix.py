#!/usr/bin/env python3
"""Google Discover fixes for the Global Social Hub repo (meta/schema only).

1. Every .html page: robots meta gains max-image-preview:large.
2. NewsArticle JSON-LD blocks that lack dateModified gain one (= datePublished,
   which is truthful: the content has not changed since publication).
3. The three queue articles that ship with no JSON-LD gain a full NewsArticle
   block built from their own og tags (dates/sections in KNOWN below).
4. CRISPR article: in-page hero image Unsplash w=800 -> w=1200 (same image,
   matching its og:image).

No visible wording is changed. Idempotent: a second run changes nothing.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
SITE = "https://theglobalsocialhub.com"

KNOWN = {
    "homo-erectus-teeth-china-discovery.html": ("2026-12-02", "Discoveries"),
    "ai-data-centers-in-space-starmind.html": ("2026-12-03", "Space"),
    "renewable-energy-passes-coal.html": ("2026-12-04", "World News"),
}

changes = {"robots": 0, "dateModified": 0, "jsonld_added": 0, "crispr": 0}


def og(html, prop):
    m = re.search(r'property="og:%s" content="([^"]*)"' % prop, html)
    return m.group(1) if m else ""


def fix_robots(html):
    def repl(m):
        content = m.group(1)
        if "max-image-preview" in content:
            return m.group(0)
        changes["robots"] += 1
        return '<meta name="robots" content="%s, max-image-preview:large">' % content
    return re.sub(r'<meta name="robots" content="([^"]*)">', repl, html)


def fix_date_modified(html):
    def block_repl(m):
        block = m.group(0)
        if '"NewsArticle"' not in block or '"dateModified"' in block:
            return block
        dm = re.search(r'("datePublished":\s*")(\d{4}-\d{2}-\d{2})(")', block)
        if not dm:
            return block
        date = dm.group(2)
        # insert after the datePublished line, preserving comma style
        line_pat = re.compile(r'([ \t]*"datePublished":\s*"%s",?[ \t]*\n)' % date)
        lm = line_pat.search(block)
        if not lm:
            return block
        line = lm.group(1)
        indent = re.match(r'[ \t]*', line).group(0)
        if line.rstrip().endswith(","):
            new_line = '%s"dateModified": "%s",\n' % (indent, date)
            new_block = block[: lm.end()] + new_line + block[lm.end():]
        else:
            new_line = '%s"dateModified": "%s"\n' % (indent, date)
            new_block = block[: lm.end() - 1] + ",\n" + new_line + block[lm.end():]
        # validate the JSON still parses; if not, keep the original block
        inner = re.search(r'<script type="application/ld\+json">(.*?)</script>',
                          new_block, re.S)
        try:
            json.loads(inner.group(1))
        except Exception:
            return block
        changes["dateModified"] += 1
        return new_block
    return re.sub(r'<script type="application/ld\+json">.*?</script>',
                  block_repl, html, flags=re.S)


def add_jsonld(html, fname):
    if "application/ld+json" in html or fname not in KNOWN:
        return html
    date, section = KNOWN[fname]
    title = og(html, "title")
    headline = title[: -len(" | Global Social Hub")] if title.endswith(
        " | Global Social Hub") else title
    data = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": headline,
        "image": [og(html, "image")],
        "author": {"@type": "Organization", "name": "Global Social Hub",
                   "url": SITE + "/"},
        "publisher": {"@type": "Organization", "name": "Global Social Hub",
                      "url": SITE + "/",
                      "logo": {"@type": "ImageObject",
                               "url": SITE + "/favicon-192.png"}},
        "mainEntityOfPage": {"@type": "WebPage", "@id": og(html, "url")},
        "articleSection": section,
        "description": og(html, "description"),
        "datePublished": date,
        "dateModified": date,
    }
    block = ('<script type="application/ld+json">\n'
             + json.dumps(data, indent=2, ensure_ascii=False)
             + "\n</script>\n</head>")
    if "</head>" not in html:
        return html
    changes["jsonld_added"] += 1
    return html.replace("</head>", block, 1)


def fix_crispr(html, fname):
    if fname != "crispr-gene-editing-explained.html":
        return html
    def img_repl(m):
        tag = m.group(0)
        if "w=800" in tag:
            changes["crispr"] += 1
            return tag.replace("w=800", "w=1200")
        return tag
    return re.sub(r"<img[^>]*>", img_repl, html)


def main():
    files = sorted(ROOT.rglob("*.html"))
    touched = 0
    for f in files:
        if ".git" in f.parts:
            continue
        html = f.read_text(encoding="utf-8")
        out = fix_robots(html)
        out = fix_date_modified(out)
        out = add_jsonld(out, f.name)
        out = fix_crispr(out, f.name)
        if out != html:
            f.write_text(out, encoding="utf-8")
            touched += 1
            print("updated:", f.relative_to(ROOT))
    print("files touched:", touched)
    print("changes:", changes)


if __name__ == "__main__":
    main()
