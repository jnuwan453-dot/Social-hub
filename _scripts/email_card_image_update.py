#!/usr/bin/env python3
"""Add a category banner image to the GSH in-article email card.

Design rule (Nuwan, 2026-12-02): the signup box carries imagery for the
article's CATEGORY and reads as an offer from the whole site, not just
the article. Each banner uses the category page's own "Start here" hero
image (already hosted/credited on the site) plus a category chip.

- Banner images must be hosted on the site itself. Hotlinked Wikimedia
  URLs rate-limit (HTTP 429) and trip the guardian check; the Discoveries
  banner was moved on-site 2026-12-09 (images/email-banner-discoveries.webp,
  a wide crop of the category page's Göbekli Tepe hero photo).
- Targets articles/*.html that already contain the "gsh-email-card".
- Inserts the banner immediately inside the top of the card div.
- Idempotent: pages already containing "gsh-email-card-banner" are skipped.
- Category mapping verified 2026-12-02 against the live category pages
  (Homo Erectus filed under Discoveries per its publish metadata).
Prints one line per file.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTICLES_DIR = os.path.join(ROOT, "articles")
DONE_MARK = "gsh-email-card-banner"
CARD_MARK = "gsh-email-card"

CATEGORIES = {
    "SPACE": {
        "img": "https://images.unsplash.com/photo-1446776653964-20c1d3a81b06?auto=format&fit=crop&w=1200&q=85",
        "files": [
            "artemis-back-to-the-moon.html",
            "bepicolombo-mercury-orbit.html",
            "europa-clipper-jupiter-mission.html",
            "hera-dart-crater-dimorphos.html",
            "kessler-syndrome-space-junk.html",
            "nuclear-spaceship-mars-sr1-freedom.html",
            "voyager-farthest-human-object.html",
        ],
    },
    "SCIENCE": {
        "img": "https://thumb.wikimedia.org/wikipedia/commons/thumb/6/60/IBM_Q_system_%28Fraunhofer_2%29.jpg/1280px-IBM_Q_system_%28Fraunhofer_2%29.jpg",
        "files": [
            "crispr-gene-editing-explained.html",
            "deep-ocean-explained.html",
            "human-brain-86-billion-neurons.html",
            "quantum-computing-explained.html",
            "supervolcanoes-yellowstone-explained.html",
            "turning-carbon-dioxide-into-fuel-with-light.html",
        ],
    },
    "DISCOVERIES": {
        "img": "https://theglobalsocialhub.com/images/email-banner-discoveries.webp",
        "files": [
            "dinosaur-blood-heme-fossil.html",
            "gobekli-tepe-oldest-temple.html",
            "homo-erectus-teeth-china-discovery.html",
            "k2-18b-search-for-life.html",
            "new-species-discovered-2025.html",
            "sagittarius-a-black-hole.html",
        ],
    },
    "AI & TECHNOLOGY": {
        "img": "https://theglobalsocialhub.com/images/email-banner-ai-technology.webp",
        "files": [
            "how-ai-chatbots-work.html",
            "how-gps-works.html",
            "how-starlink-works.html",
            "robots-report-for-work.html",
          "ai-data-centers-in-space-starmind.html",
        ],
    },
    "WORLD NEWS": {
        "img": "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=85",
        "files": [
            "fusion-energy-record-year.html",
            "global-chip-factories-race.html",
            "moon-south-pole-space-race.html",
        ],
    },
}

FILE_TO_CAT = {}
for cat, spec in CATEGORIES.items():
    for fn in spec["files"]:
        FILE_TO_CAT[fn] = (cat, spec["img"])

BANNER = (
    '\n  <div class="gsh-email-card-banner" style="position:relative;margin-bottom:16px">'
    '<img src="{img}" alt="{cat} stories on Global Social Hub" '
    'style="width:100%;height:170px;object-fit:cover;border-radius:12px;display:block">'
    '<span style="position:absolute;left:12px;bottom:12px;background:rgba(8,12,20,.8);'
    'color:#f0b429;font-weight:800;letter-spacing:.06em;font-size:12px;'
    'padding:5px 10px;border-radius:999px">{cat}</span></div>'
)


def main():
    changed = skipped = failed = 0
    for name in sorted(os.listdir(ARTICLES_DIR)):
        if not name.endswith(".html"):
            continue
        path = os.path.join(ARTICLES_DIR, name)
        with open(path, encoding="utf-8") as f:
            html = f.read()
        if CARD_MARK not in html:
            print(f"skip (no card): {name}")
            skipped += 1
            continue
        if DONE_MARK in html:
            print(f"skip (banner already): {name}")
            skipped += 1
            continue
        if name not in FILE_TO_CAT:
            print(f"FAIL (no category mapping): {name}")
            failed += 1
            continue
        cat, img = FILE_TO_CAT[name]
        anchor = '<div class="gsh-email-card"'
        start = html.find(anchor)
        if start == -1:
            print(f"FAIL (card div missing): {name}")
            failed += 1
            continue
        open_end = html.find(">", start)
        if open_end == -1:
            print(f"FAIL (card div malformed): {name}")
            failed += 1
            continue
        banner = BANNER.format(img=img, cat=cat)
        html = html[: open_end + 1] + banner + html[open_end + 1:]
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"banner [{cat}]: {name}")
        changed += 1
    print(f"done: {changed} changed, {skipped} skipped, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
