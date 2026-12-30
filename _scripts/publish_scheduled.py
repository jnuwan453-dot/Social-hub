#!/usr/bin/env python3
"""Publish scheduled articles for theglobalsocialhub.com.

Reads _queue/queue.json.

APPROVAL GATE (added 2026-12-04, permanent fix): an entry publishes
only when its "approved" field is exactly true, set only after Nuwan
has seen that article and OK'd it for scheduling. A missing, false or
any other value means NOT approved (fail-closed): the entry is logged
as "SKIPPED (not approved)" and left untouched. An article Nuwan has
OK'd and told Muse to schedule publishes automatically on its date
with no further asking. KILL SWITCH: if a file named HOLD exists in
_queue/, nothing publishes at all and the run exits 0.

Each approved entry whose "date" is today or earlier
(Asia/Colombo) and whose "status" is "queued" gets published:
  1. _queue/<file> is copied to articles/<file>
  2. A card for it is inserted at the top of the Latest Articles
     grid in index.html (anchored on the id="latest" section, an
     earlier version used the first feature-grid on the page, which
     became the Start Here grid on 2026-12-15 and silently froze
     Latest; fixed 2026-12-17)
  3. Its URL is appended to sitemap.xml
  4. A card for it is inserted at the top of the "All stories" grid
     on its category page and that page's "N original explainers"
     count is incremented (added 2026-12-05, permanent fix, the
     publish flow previously never updated category pages, so the
     Dec 2-4 articles never appeared on theirs)
  5. The entry is marked "published" in _queue/queue.json
  6. search-index.json gains the article (description + H2 headings read
     from the published article file; any older empty entry is backfilled
     the same way, 2026-12-21 Batch B fix: new entries used to be written
     with an empty description and no headings)
  7. feed.xml is rebuilt from the local sitemap + articles
     (_scripts/build_feed.py --local) so the new article is in the feed
     from the same commit; a failed rebuild aborts the run before the
     queue is saved, so the next run retries instead of shipping a
     stale feed (2026-12-21 Batch B fix: feed had stuck at 56/58)

The script is idempotent: already-published entries, existing article
files, existing homepage cards, existing category cards and existing
sitemap URLs are all skipped safely.

Homepage layout (Variant A2, approved 2026-12-19): after publishing,
the homepage is de-duplicated, Latest Articles is capped at 12 and
never repeats the hero/Start Here cards, and each homepage category
row shows 3 same-category articles that appear nowhere else on the
homepage (newest first, backfilled from the category pages). Without
this, Latest grew by 2 cards a day forever (35 cards by 2026-12-19).

Per-article isolation (2026-12-25): one due article failing the
pre-publish guard (or any per-entry error) is HELD, left queued,
rolled back, reported, and the day's other article still publishes.
Exit 2 means "state saved, but article(s) held" (workflow commits the
good publish, then fails the run so 04:35 verification sees it);
exit 1 remains catastrophic (nothing committed, next run retries).

For testing, set PUBLISH_DATE=YYYY-MM-DD to override "today".
"""

import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    def today_local() -> date:
        return datetime.now(ZoneInfo("Asia/Colombo")).date()

except Exception:  # pragma: no cover - zoneinfo is stdlib on 3.9+
    from datetime import timedelta, timezone

    def today_local() -> date:
        return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


ROOT = Path(__file__).resolve().parent.parent
QUEUE_DIR = ROOT / "_queue"
QUEUE_JSON = QUEUE_DIR / "queue.json"
HOLD_FILE = QUEUE_DIR / "HOLD"
ARTICLES_DIR = ROOT / "articles"
INDEX_HTML = ROOT / "index.html"
SITEMAP_XML = ROOT / "sitemap.xml"
SITE = "https://theglobalsocialhub.com"

# Category name (queue "card_category") -> category page file at repo root.
CATEGORY_PAGES = {
    "Space": "space.html",
    "Science": "science.html",
    "Discoveries": "discoveries.html",
    "AI & Technology": "ai-technology.html",
    "World News": "world-news.html",
}

CARD_TEMPLATE = """      <article class="feature-card" data-category="{card_category}">
        <div class="story-image">
          <img src="{image}" width="1600" height="900"{srcset_attrs} alt="{image_alt}" loading="lazy">
        </div>
        <div class="story-content">
          <span class="category">{card_category}</span>
          <h3>{title}</h3>
          <p>{card_text}</p>
          <div class="story-meta">By <a href="author.html">Nuwan Janaka</a> &middot; {display_date} &middot; {read_time} min read</div>
          <a class="read-link" href="articles/{file}">Read Article &rarr;</a>
        </div>
      </article>

"""

SITEMAP_TEMPLATE = """  <url>
    <loc>{site}/articles/{file}</loc>
    <lastmod>{date}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
{image_block}  </url>
"""
IMAGE_NS = 'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"'


def sitemap_image_block(entry: dict) -> str:
    """Image-sitemap entry from the queued article's og:image
    (2026-12-19), falling back to the queue entry's card image.
    Empty when neither exists, never invent an image URL."""
    from xml.sax.saxutils import escape as xml_escape

    image = ""
    src = QUEUE_DIR / entry["file"]
    if src.exists():
        match = re.search(r'property="og:image" content="([^"]+)"',
                          src.read_text(encoding="utf-8", errors="ignore"))
        if match:
            image = match.group(1).replace("&amp;", "&")
    if not image:
        image = entry.get("image", "")
    if not image:
        return ""
    return (f"    <image:image><image:loc>{xml_escape(image)}"
            f"</image:loc></image:image>\n")


def card_srcset_attrs(entry: dict) -> str:
    """Responsive-image attributes for a card (srcset rollout 2026-12-19).

    Own-domain heroes carry -480w/-800w WebP variants next to the
    1600w original (made by _scripts/make_srcset_variants.py when the
    hero is built and committed with the queue). The srcset is only
    emitted when both variant files are actually in the repo, so a
    card can never point at a missing variant; a hero queued without
    variants simply publishes as before and gets swept later.
    Remote images (Unsplash/Wikimedia) are left untouched.
    """
    image = entry.get("image", "")
    if not image.startswith(SITE + "/") or not image.endswith(".webp"):
        return ""
    rel = image[len(SITE) + 1:]
    base = rel[:-len(".webp")]
    if not all((ROOT / f"{base}-{w}w.webp").exists() for w in (480, 800)):
        print(f"NOTE: no srcset variants in repo for {rel}; card published without srcset")
        return ""
    url_base = image[:-len(".webp")]
    return (f' srcset="{url_base}-480w.webp 480w, {url_base}-800w.webp 800w, '
            f'{image} 1600w" sizes="(max-width: 900px) 92vw, 381px"')


def with_srcset(entry: dict) -> dict:
    entry = dict(entry)
    entry["srcset_attrs"] = card_srcset_attrs(entry)
    return entry


def refresh_category_itemlist(entry: dict, page_text: str) -> str:
    """Rebuild the category page's ItemList JSON-LD from its article cards
    (2026-12-21, SEO Batch 1) so the schema never goes stale on publish.
    Article order = order of first appearance on the page (newest first).
    No-op when the page has no ItemList block."""
    block = re.search(
        r'<script type="application/ld\+json">\s*(\{.*?"@type":\s*"ItemList".*?\})\s*</script>',
        page_text, re.S)
    if not block:
        return page_text
    try:
        current = json.loads(block.group(1))
    except Exception:
        return page_text
    seen, items = [], []
    for m in re.finditer(r'href="articles/([a-z0-9-]+)\.html"', page_text):
        slug = m.group(1)
        if slug in seen:
            continue
        seen.append(slug)
        title = slug.replace("-", " ").title()
        if slug + ".html" == entry.get("file"):
            title = entry.get("title", title)
        else:
            apath = ARTICLES_DIR / (slug + ".html")
            if apath.exists():
                tm = re.search(r"<title>(.*?)</title>", apath.read_text(encoding="utf-8"), re.S)
                if tm:
                    title = re.split(r"\s*[-|]\s*", tm.group(1))[0].strip()
        items.append({"@type": "ListItem", "position": len(items) + 1,
                      "name": title, "url": f"{SITE}/articles/{slug}.html"})
    current["itemListElement"] = items
    new_block = ('<script type="application/ld+json">\n'
                 + json.dumps(current, indent=2, ensure_ascii=False)
                 + "\n</script>")
    return page_text[:block.start()] + new_block + page_text[block.end():]


def insert_category_card(entry: dict, page_text: str):
    """Insert the article's card into its category page's "All stories"
    grid (newest first) and increment the "N original explainers" count.
    Returns (page_text, changed). Idempotent: an existing card is skipped.
    """
    fname = entry["file"]
    href = f"articles/{fname}"
    if href in page_text:
        return page_text, False

    match = re.search(r"(\d+) original explainers, newest first\.", page_text)
    if not match:
        raise RuntimeError(
            f"explainers count line not found in category page for {fname}")
    anchor = '<div class="feature-grid">'
    pos = page_text.find(anchor, match.end())
    if pos == -1:
        raise RuntimeError(
            f"All-stories feature-grid not found in category page for {fname}")
    insert_at = pos + len(anchor) + 1  # just after the newline

    # Category pages escape the ampersand in "AI & Technology" as &amp;
    card_entry = with_srcset(entry)
    card_entry["card_category"] = entry["card_category"].replace("&", "&amp;")
    card = CARD_TEMPLATE.format(**card_entry)
    page_text = page_text[:insert_at] + "\n" + card + page_text[insert_at:]

    # The count digits sit before the insertion point, so their offsets
    # are still valid in the updated text.
    new_count = int(match.group(1)) + 1
    page_text = page_text[: match.start(1)] + str(new_count) + page_text[match.end(1) :]
    page_text = refresh_category_itemlist(entry, page_text)
    print(f"Added category card for {fname} (explainers count -> {new_count})")
    return page_text, True


def ensure_photo_first(text: str) -> str:
    """Rule 93 (2026-12-19): hero hook photo above category label + H1.
    Mechanical reorder only; no-op when already photo-first."""
    fig = re.search(r' *<figure class="hero-figure".*?</figure>\n', text, re.S)
    cat = re.search(r' *<span class="category[^>]*>.*?</span>\n', text)
    if not fig or not cat or fig.start() < cat.start():
        return text
    f = fig.group(0).replace('style="margin:0"', 'style="margin:0 0 6px"')
    text = text.replace(fig.group(0), '', 1)
    cat = re.search(r' *<span class="category[^>]*>.*?</span>\n', text)
    return text[:cat.start()] + f + text[cat.start():]


CARD_RE = re.compile(r'<article class="feature-card".*?</article>', re.S)


def _parse_cards(text: str, base: int = 0):
    """Feature cards in text: href, category, date, block, span."""
    cards = []
    for match in CARD_RE.finditer(text):
        block = match.group(0)
        href_match = re.search(r'href="(articles/[^"]+)"', block)
        if not href_match:
            continue
        cat_match = re.search(r'data-category="([^"]+)"', block)
        date_match = re.search(r'&middot;\s*([A-Z][a-z]+ \d{1,2}, \d{4})', block)
        try:
            when = (datetime.strptime(date_match.group(1), "%B %d, %Y").date()
                    if date_match else date(2020, 1, 1))
        except ValueError:
            when = date(2020, 1, 1)
        cards.append({
            "href": href_match.group(1),
            "cat": (cat_match.group(1).replace("&amp;", "&")
                    if cat_match else ""),
            "date": when,
            "block": block,
            "start": base + match.start(),
            "end": base + match.end(),
        })
    return cards


def dedupe_homepage(index_text: str, category_texts: dict) -> str:
    """Variant A2 homepage layout: Latest capped at 12 with no
    hero/Start Here repeats; each category row 3 same-category cards
    found nowhere else on the homepage. Idempotent."""
    # Card pool: homepage cards first, then every category page's
    # cards (the complete same-category archive). Longest block wins
    # so the richest card (date/read-time meta) is the one reused.
    pool = {}
    sources = [index_text]
    for page_name in CATEGORY_PAGES.values():
        if page_name in category_texts:
            sources.append(category_texts[page_name])
        elif (ROOT / page_name).exists():
            sources.append((ROOT / page_name).read_text(encoding="utf-8"))
    for source in sources:
        for card in _parse_cards(source):
            current = pool.get(card["href"])
            if current is None or len(card["block"]) > len(current["block"]):
                pool[card["href"]] = card
    # Newest first; href as a stable tiebreak so runs are idempotent.
    newest = sorted(pool.values(),
                    key=lambda c: (c["date"], c["href"]), reverse=True)

    def section_span(marker, next_marker):
        start = index_text.find(marker)
        if start == -1:
            return None
        end = index_text.find(next_marker, start) if next_marker else len(index_text)
        return start, (end if end != -1 else len(index_text))

    hero = section_span('<section class="hero">', '<section id="start-here">')
    start_here = section_span('<section id="start-here">', '<section id="latest">')
    latest = section_span('<section id="latest">', '<section id="tools">')
    if not hero or not start_here or not latest:
        print("ERROR: homepage sections not found for de-duplication")
        sys.exit(1)

    used = set(re.findall(r'href="(articles/[^"]+)"',
                          index_text[hero[0]:start_here[0]]))
    used |= {c["href"] for c in
             _parse_cards(index_text[start_here[0]:start_here[1]])}

    edits = []  # (start, end, replacement) on original offsets

    # Latest: keep its own order (newest first), drop hero/Start Here
    # repeats and anything past 12; backfill from the pool if the
    # removals left fewer than 12.
    latest_cards = _parse_cards(index_text[latest[0]:latest[1]], latest[0])
    keep = []
    for card in latest_cards:
        if card["href"] in used or card["href"] in keep:
            continue
        keep.append(card["href"])
        if len(keep) == 12:
            break
    for card in newest:
        if len(keep) >= 12:
            break
        if card["href"] not in used and card["href"] not in keep:
            keep.append(card["href"])
    kept_blocks = {c["href"]: c["block"] for c in latest_cards}
    if latest_cards:
        blocks = [kept_blocks.get(href, pool[href]["block"]) for href in keep]
        edits.append((latest_cards[0]["start"], latest_cards[-1]["end"],
                      "\n      ".join(blocks)))
    used |= set(keep)

    # Category rows: 3 same-category cards not used anywhere above.
    for row in re.finditer(r'<section class="cat-row">', index_text):
        row_end = index_text.find("<section", row.end())
        if row_end == -1:
            row_end = len(index_text)
        row_cards = _parse_cards(index_text[row.start():row_end], row.start())
        if not row_cards:
            continue
        category = row_cards[0]["cat"]
        picks = [c for c in newest
                 if c["cat"] == category and c["href"] not in used][:3]
        used |= {c["href"] for c in picks}
        edits.append((row_cards[0]["start"], row_cards[-1]["end"],
                      "\n      ".join(c["block"] for c in picks)))

    for start, end, replacement in sorted(edits, reverse=True):
        index_text = index_text[:start] + replacement + index_text[end:]
    print(f"Homepage de-duplicated: Latest {len(keep)}, "
          f"{len(used)} unique article cards, repeats 0")
    return index_text


def publish_entry(entry: dict, index_text: str, sitemap_text: str, category_text):
    """Publish one queue entry.
    Returns (index_text, sitemap_text, category_text, changed).
    category_text is the current text of the entry's category page,
    or None when the entry has no known category page.
    """
    changed = False
    fname = entry["file"]

    # 1. Copy the article file into articles/
    src = QUEUE_DIR / fname
    dst = ARTICLES_DIR / fname
    if not dst.exists():
        if not src.exists():
            raise RuntimeError(f"queued file missing: {src}")
        text = ensure_photo_first(src.read_text(encoding="utf-8"))
        if "outbound-tracking.js" not in text and "</body>" in text:
            text = text.replace(
                "</body>",
                '<script src="../assets/outbound-tracking.js" defer></script>\n</body>', 1)
        dst.write_text(text, encoding="utf-8")
        changed = True
        print(f"Copied {fname} -> articles/")

    # PRE-PUBLISH GUARD (2026-12-24 audit permanent fix): fail closed
    # before homepage/sitemap changes if the article head or references
    # carry any audited defect class (duplicate attrs/meta, missing
    # canonical/og/twitter, broken refs, og:image not real 1200x630,
    # schema headline != H1, UK spelling).
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import prepublish_guard
    guard_problems = prepublish_guard.validate_html(
        dst.read_text(encoding="utf-8"), f"articles/{fname}", SITE, ROOT)
    if guard_problems:
        raise RuntimeError(
            f"pre-publish guard failed for articles/{fname}: "
            + "; ".join(guard_problems))

    # 2. Insert the homepage card at the top of the Latest Articles grid.
    # The grid is found inside the id="latest" section specifically:
    # the first feature-grid on the page is Start Here, not Latest.
    href = f"articles/{fname}"
    latest_at = index_text.find('<section id="latest">')
    anchor = '<div class="feature-grid">'
    pos = index_text.find(anchor, latest_at) if latest_at != -1 else -1
    if pos == -1:
        raise RuntimeError("Latest Articles grid not found in index.html")
    grid_end = index_text.find("<section", pos)
    if href not in index_text[pos:grid_end]:
        insert_at = pos + len(anchor) + 1  # just after the newline
        card = CARD_TEMPLATE.format(**with_srcset(entry))
        index_text = index_text[:insert_at] + "\n" + card + index_text[insert_at:]
        changed = True
        print(f"Added homepage card for {fname}")

    # 3. Append the URL to sitemap.xml (template carries lastmod =
    # entry date). Homepage + category page lastmod moves to the same
    # date because this publish changes those pages.
    loc = f"{SITE}/articles/{fname}"
    if IMAGE_NS not in sitemap_text:
        sitemap_text = sitemap_text.replace(
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            + IMAGE_NS + '>', 1)
        changed = True
    if loc not in sitemap_text:
        block = SITEMAP_TEMPLATE.format(
            site=SITE, file=fname, date=entry["date"],
            image_block=sitemap_image_block(entry))
        sitemap_text = sitemap_text.replace("</urlset>", block + "</urlset>")
        changed = True
        print(f"Added {fname} to sitemap.xml")
    def bump_lastmod(sm_text, page_loc):
        # Handles both the old one-line <url><loc>..</loc><lastmod>..
        # form and the multiline image-sitemap form.
        pat = re.compile(
            r'(<loc>' + re.escape(page_loc) + r'</loc>\s*)'
            r'(<lastmod>\d{4}-\d{2}-\d{2}</lastmod>)?')
        if pat.search(sm_text):
            return pat.sub(
                lambda m: m.group(1) + f'<lastmod>{entry["date"]}</lastmod>',
                sm_text, count=1)
        return sm_text
    sitemap_text = bump_lastmod(sitemap_text, SITE + "/")
    cat_page = CATEGORY_PAGES.get(entry.get("card_category"))
    if cat_page:
        sitemap_text = bump_lastmod(sitemap_text, f"{SITE}/{cat_page}")

    # 4. Insert the card into the category page's "All stories" grid
    if category_text is not None:
        category_text, cat_changed = insert_category_card(entry, category_text)
        changed = changed or cat_changed

    return index_text, sitemap_text, category_text, changed


def _clean_text(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def article_search_fields(article_path: Path):
    """(description, headings) for search-index.json, read from the
    published article file itself: meta description (og:description
    fallback) and every H2 heading (2026-12-21 Batch B fix)."""
    if not article_path.exists():
        return "", []
    text = article_path.read_text(encoding="utf-8", errors="ignore")
    description = ""
    for pattern in (
        r'<meta[^>]+name="description"[^>]+content="([^"]*)"',
        r'<meta[^>]+content="([^"]*)"[^>]+name="description"',
        r'<meta[^>]+property="og:description"[^>]+content="([^"]*)"',
        r'<meta[^>]+content="([^"]*)"[^>]+property="og:description"',
    ):
        match = re.search(pattern, text)
        if match and match.group(1).strip():
            description = _clean_text(match.group(1))
            break
    headings = [_clean_text(h) for h in
                re.findall(r"<h2[^>]*>(.*?)</h2>", text, re.S | re.I)]
    return description, [h for h in headings if h]


def update_search_index(queue: list) -> None:
    """Add newly published articles to search-index.json and backfill
    any entry with an empty description/headings from its article file,
    so no entry is ever empty (2026-12-19 search fix; fields fixed
    2026-12-21 Batch B, the old code read queue fields that do not
    exist and hardcoded headings=[])."""
    search_path = ROOT / "search-index.json"
    try:
        with open(search_path, encoding="utf-8") as fh:
            search_index = json.load(fh)
    except Exception:
        search_index = []
    have = {e.get("url") for e in search_index}
    for entry in queue:
        url = f"articles/{entry['file']}"
        if entry.get("status") == "published" and url not in have:
            description, headings = article_search_fields(ARTICLES_DIR / entry["file"])
            if not description:
                description = (entry.get("description") or entry.get("excerpt")
                               or entry.get("card_text") or "")
            if not headings and entry.get("title"):
                headings = [entry["title"]]
            search_index.insert(0, {
                "title": entry.get("title", ""),
                "url": url,
                "category": entry.get("card_category", "Science"),
                "description": description,
                "image": entry.get("image", entry.get("hero", "")),
                "keywords": sorted(set(re.findall(r"[a-z]{4,}", entry.get("title", "").lower()))),
                "headings": headings,
            })
            have.add(url)
    backfilled = 0
    for item in search_index:
        if (item.get("description") or "").strip() and item.get("headings"):
            continue
        description, headings = article_search_fields(ROOT / item.get("url", ""))
        if description and not (item.get("description") or "").strip():
            item["description"] = description
        if headings and not item.get("headings"):
            item["headings"] = headings
        if description or headings:
            backfilled += 1
    if backfilled:
        print(f"Backfilled description/headings for {backfilled} search-index entr"
              f"{'y' if backfilled == 1 else 'ies'}")
    with open(search_path, "w", encoding="utf-8") as fh:
        json.dump(search_index, fh, indent=2, ensure_ascii=False)


def rebuild_feed() -> None:
    """Rebuild feed.xml from the local sitemap + articles beside the
    search-index update (2026-12-21 Batch B). Runs build_feed.py as a
    subprocess (no __pycache__ for the publish workflow's git add -A to
    sweep up). A failed rebuild aborts before queue.json is saved, so
    the next scheduled run retries the whole publish instead of
    committing a stale feed."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "_scripts" / "build_feed.py"),
         "--local", "--root", str(ROOT), "--out", str(ROOT / "feed.xml")],
        capture_output=True, text=True)
    for line in (result.stdout + result.stderr).splitlines():
        print(f"feed: {line}")
    if result.returncode != 0:
        print("ERROR: feed rebuild failed; aborting before queue save "
              "so the next run retries")
        sys.exit(1)


def main() -> int:
    override = os.environ.get("PUBLISH_DATE")
    today = date.fromisoformat(override) if override else today_local()
    print(f"Publish run for {today.isoformat()} (Asia/Colombo)")

    if HOLD_FILE.exists():
        print("PUBLISHING ON HOLD, _queue/HOLD file present. Nothing published.")
        return 0

    with open(QUEUE_JSON, encoding="utf-8") as fh:
        queue = json.load(fh)

    with open(INDEX_HTML, encoding="utf-8") as fh:
        index_text = fh.read()
    with open(SITEMAP_XML, encoding="utf-8") as fh:
        sitemap_text = fh.read()

    category_texts = {}  # category page filename -> current text
    category_dirty = set()

    published_any = False
    published_urls = []
    held = []  # (file, error) per-article isolation 2026-12-25
    for entry in queue:
        if entry.get("status") != "queued":
            continue
        if date.fromisoformat(entry["date"]) > today:
            continue
        if entry.get("approved") is not True:
            print(f"SKIPPED (not approved): {entry['file']} (due {entry['date']})")
            continue

        page_name = CATEGORY_PAGES.get(entry.get("card_category"))
        category_text = None
        if page_name is not None:
            if page_name not in category_texts:
                with open(ROOT / page_name, encoding="utf-8") as fh:
                    category_texts[page_name] = fh.read()
            category_text = category_texts[page_name]

        dst_existed = (ARTICLES_DIR / entry["file"]).exists()
        try:
            index_text, sitemap_text, category_text, _ = publish_entry(
                entry, index_text, sitemap_text, category_text
            )
        except Exception as exc:
            # Per-article isolation: a defective article is HELD (left
            # queued, reported, exit 2) and must not block the day's
            # other article. Roll back the copied article file; the
            # in-memory homepage/sitemap/category texts were not yet
            # reassigned, so they are already unchanged.
            dst = ARTICLES_DIR / entry["file"]
            if not dst_existed and dst.exists():
                dst.unlink()
            held.append((entry["file"], str(exc)))
            print(f"HELD (not published): {entry['file']} - {exc}")
            continue
        if page_name is not None:
            if category_text != category_texts[page_name]:
                category_dirty.add(page_name)
            category_texts[page_name] = category_text

        entry["status"] = "published"
        entry["published_on"] = today.isoformat()
        published_any = True
        published_urls.append(f"https://theglobalsocialhub.com/articles/{entry['file']}")
        print(f"PUBLISHED: {entry['date']} - {entry['title']}")

    if not published_any:
        if held:
            print(f"HELD {len(held)} article(s), none published: "
                  + ", ".join(f for f, _ in held))
            return 2
        print("No article due today.")
        return 0

    # Variant A2 layout: cap/de-duplicate the homepage so repeats
    # never return with a publish (approved 2026-12-19).
    index_text = dedupe_homepage(index_text, category_texts)

    with open(INDEX_HTML, "w", encoding="utf-8") as fh:
        fh.write(index_text)
    with open(SITEMAP_XML, "w", encoding="utf-8") as fh:
        fh.write(sitemap_text)
    for page_name in sorted(category_dirty):
        with open(ROOT / page_name, "w", encoding="utf-8") as fh:
            fh.write(category_texts[page_name])
    # 6. search-index.json: add new articles with description/headings
    # from the article file + backfill any empty entry (2026-12-21).
    update_search_index(queue)
    # 7. feed.xml: rebuild from local sitemap + articles so the new
    # article ships in the feed in the same commit (2026-12-21).
    rebuild_feed()
    with open(QUEUE_JSON, "w", encoding="utf-8") as fh:
        json.dump(queue, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    saved = ["index.html", "sitemap.xml", "search-index.json", "feed.xml", "_queue/queue.json"] + sorted(category_dirty)
    print("Saved " + ", ".join(saved))
    # IndexNow ping (2026-12-19): tell Bing/Yandex about new URLs.
    # Failure must never break publishing. INDEXNOW_DISABLE=1 skips the
    # ping (publish simulations must never ping).
    if os.environ.get("INDEXNOW_DISABLE") == "1":
        print("IndexNow ping skipped (INDEXNOW_DISABLE=1)")
        return 2 if held else 0
    try:
        import urllib.request
        payload = json.dumps({"host": "theglobalsocialhub.com", "key": "448293e748fb8f1d555f2dea8271c6cb",
            "keyLocation": "https://theglobalsocialhub.com/448293e748fb8f1d555f2dea8271c6cb.txt",
            "urlList": published_urls}).encode()
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"IndexNow ping: HTTP {resp.status} for {len(published_urls)} URL(s)")
    except Exception as exc:
        print(f"IndexNow ping failed (publishing unaffected): {exc}")
    if held:
        print(f"HELD {len(held)} article(s) this run: "
              + ", ".join(f for f, _ in held))
        return 2
    return 0



if __name__ == "__main__":
    sys.exit(main())
