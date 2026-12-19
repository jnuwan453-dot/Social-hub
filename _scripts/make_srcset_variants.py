#!/usr/bin/env python3
"""Make responsive variants for a new hero image (srcset rollout 2026-12-19).

Run locally when a hero/hook is built, BEFORE queueing the article:

    python3 _scripts/make_srcset_variants.py <hero>.webp [more.webp ...]

For each 1600w (or >=1000w) WebP it writes <name>-480w.webp and
<name>-800w.webp next to the original (WebP quality 85, same aspect
ratio) and prints the srcset/sizes attributes to paste into the
article hero <img> and its preload <link>. Commit the variants with
the queued article so they are live before the article publishes;
publish_scheduled.py adds the card srcset automatically when the
variant files are in the repo. og:image stays the full-size original.
Requires Pillow (local tool only; the publish workflow never runs it).
"""
import os
import sys

from PIL import Image

SIZES_ARTICLE = "(max-width: 700px) 92vw, 714px"
SIZES_CARD = "(max-width: 900px) 92vw, 381px"


def main(paths):
    for path in paths:
        im = Image.open(path)
        w, h = im.size
        if w < 1000:
            print(f"skip {path}: {w}w is below the 1000w srcset threshold")
            continue
        base = path[:-len(".webp")] if path.endswith(".webp") else os.path.splitext(path)[0]
        for tw in (480, 800):
            out = f"{base}-{tw}w.webp"
            im.convert("RGB").resize((tw, round(h * tw / w)), Image.LANCZOS).save(
                out, "WEBP", quality=85, method=6)
            print(f"wrote {out} ({os.path.getsize(out) // 1024} KB)")
        name = os.path.basename(base)
        print(f'hero img:  srcset="https://theglobalsocialhub.com/{name}-480w.webp 480w, '
              f'https://theglobalsocialhub.com/{name}-800w.webp 800w, '
              f'https://theglobalsocialhub.com/{name}.webp {w}w" sizes="{SIZES_ARTICLE}"')
        print(f'card size: sizes="{SIZES_CARD}" (publish script adds card srcset itself)')
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
