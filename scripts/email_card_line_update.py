#!/usr/bin/env python3
"""Add the signup-scope clarification line to the GSH in-article email card.

One-off updater (2026-12-02): Nuwan's rule — the card must say plainly that
signing up is only for the story emails, not a website sign-in.

- Targets articles/*.html that already contain the "gsh-email-card".
- Inserts the clarification <p> immediately after the card's intro
  paragraph (anchor: "No spam, ever.</p>"), first occurrence only.
- Idempotent: pages already containing "only for these story emails"
  are skipped. Prints one line per file.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTICLES_DIR = os.path.join(ROOT, "articles")
ANCHOR = "No spam, ever.</p>"
LINE = ('\n  <p style="color:#8fa8c4;font-size:13px;line-height:1.5;'
        'margin:-6px 0 16px">Signing up is only for these story emails '
        '— every article on this site stays free to read, no account '
        'needed.</p>')
DONE_MARK = "only for these story emails"


def main():
    changed = skipped = failed = 0
    for name in sorted(os.listdir(ARTICLES_DIR)):
        if not name.endswith(".html"):
            continue
        path = os.path.join(ARTICLES_DIR, name)
        with open(path, encoding="utf-8") as f:
            html = f.read()
        if "gsh-email-card" not in html:
            print(f"skip (no card): {name}")
            skipped += 1
            continue
        if DONE_MARK in html:
            print(f"skip (already clarified): {name}")
            skipped += 1
            continue
        if ANCHOR not in html:
            print(f"FAIL (anchor missing): {name}")
            failed += 1
            continue
        html = html.replace(ANCHOR, ANCHOR + LINE, 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"updated: {name}")
        changed += 1
    print(f"done: {changed} changed, {skipped} skipped, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
