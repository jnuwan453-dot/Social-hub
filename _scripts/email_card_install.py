#!/usr/bin/env python3
"""Insert the GSH in-article email signup card into every article page.

- Targets articles/*.html only (homepage, category and trust pages untouched).
- Idempotent: pages already containing the "gsh-email-card" marker are skipped.
- Anchor order: (1) a heading (h2/h3) whose text mentions "Sources",
  (2) the closing </article> tag, (3) the opening <footer tag.
- Reads the card markup from _scripts/gsh_email_card.html.
Prints one line per file so the Actions log shows exactly what happened.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARD_PATH = os.path.join(ROOT, "scripts", "gsh_email_card.html")
ARTICLES_DIR = os.path.join(ROOT, "articles")
MARKER = "gsh-email-card"

HEADING_RE = re.compile(r"<h[23][^>]*>[^<]*sources", re.IGNORECASE)


def find_anchor(html):
    m = HEADING_RE.search(html)
    if m:
        return m.start(), "sources-heading"
    idx = html.lower().rfind("</article>")
    if idx != -1:
        return idx, "end-of-article"
    idx = html.lower().find("<footer")
    if idx != -1:
        return idx, "before-footer"
    return -1, "none"


def main():
    if not os.path.exists(CARD_PATH):
        print("ERROR: card file missing: " + CARD_PATH, file=sys.stderr)
        return 1
    with open(CARD_PATH, encoding="utf-8") as f:
        card = f.read().strip()

    if not os.path.isdir(ARTICLES_DIR):
        print("ERROR: articles dir missing", file=sys.stderr)
        return 1

    changed = skipped = failed = 0
    for name in sorted(os.listdir(ARTICLES_DIR)):
        if not name.endswith(".html"):
            continue
        path = os.path.join(ARTICLES_DIR, name)
        with open(path, encoding="utf-8") as f:
            html = f.read()
        if MARKER in html:
            print(f"skip (already has card): {name}")
            skipped += 1
            continue
        pos, anchor = find_anchor(html)
        if pos == -1:
            print(f"FAIL (no anchor): {name}")
            failed += 1
            continue
        html = html[:pos] + card + "\n\n" + html[pos:]
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"inserted [{anchor}]: {name}")
        changed += 1

    print(f"done: {changed} changed, {skipped} skipped, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
