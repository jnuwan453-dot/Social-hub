#!/usr/bin/env python3
"""Swap the AI & TECHNOLOGY email-card banner image on GSH articles.

Replaces the old Unsplash banner URL with the self-hosted banner
(images/email-banner-ai-technology.webp) in every article file where
the old URL appears. The old URL is used only for this category
banner, so a plain URL replacement is exact and safe. Idempotent.
"""
import os
import sys

ARTICLES_DIR = "articles"
OLD = "https://images.unsplash.com/photo-1620712943543-bcc4688e7485?auto=format&fit=crop&w=1200&q=85"
NEW = "https://theglobalsocialhub.com/images/email-banner-ai-technology.webp"


def main():
    changed = skipped = 0
    for name in sorted(os.listdir(ARTICLES_DIR)):
        if not name.endswith(".html"):
            continue
        path = os.path.join(ARTICLES_DIR, name)
        with open(path, encoding="utf-8") as f:
            html = f.read()
        if OLD not in html:
            skipped += 1
            continue
        html = html.replace(OLD, NEW)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"swapped: {name}")
        changed += 1
    print(f"done: {changed} changed, {skipped} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
