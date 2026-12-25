#!/usr/bin/env python3
"""Schedule-time queue guard (2026-12-25, Nuwan's order).

A defective article must NOT be possible to schedule. Every approved,
still-queued article is validated NOW, at queueing time - not first
discovered at 04:30 publish time. Checks: full prepublish_guard set
(title via page-guard rule 15-65, meta description + og:* + twitter:*
exactly once, canonical == og:url == article URL, og:image a real
1200x630 file with truthful declared dims, no duplicate attributes,
no broken local refs, schema headline == H1, US spelling) plus
>=3 distinct internal page links and complete queue payload
(card/anchor/image on ToolStack, card fields on GSH).

References to the article itself, to other approved queued articles
(due on/before it, so live by the time it publishes), and to hero
images still inside the queue payload are allowed - they exist at
publish time. Anything else broken is a defect.

Run by .github/workflows/queue-guard.yml on any queue change, and by
schedule_article.py before an article may enter the queue.
Exit 1 naming every defective article and defect. Never warn-and-pass.
"""
import json, re, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepublish_guard as pg

ROOT = Path(__file__).resolve().parent.parent
GSH = (ROOT / "_queue" / "queue.json").exists()
BASE = "https://theglobalsocialhub.com" if GSH else "https://thetoolstackreviews.com"
QUEUE_JSON = ROOT / ("_queue/queue.json" if GSH else "queue/queue.json")
CATEGORIES = {"Space", "Science", "Discoveries", "AI & Technology", "World News"}


def load_queue():
    return json.loads(QUEUE_JSON.read_text(encoding="utf-8"))


def dest_of(e):
    return f"articles/{e['file']}" if GSH else e["article"]


def payload():
    """(zip names set, extracted temp dir or None) for ToolStack."""
    if GSH:
        return set(), None
    zpath = ROOT / "queue" / "toolstack-queue.zip"
    tmp = Path(tempfile.mkdtemp(prefix="queue-guard-"))
    with zipfile.ZipFile(zpath) as z:
        names = set(z.namelist())
        z.extractall(tmp)
    return names, tmp


def validate_candidate(text, dest, allowed_missing, og_file=None):
    """Full schedule-time validation of one article. allowed_missing:
    site-relative paths that will exist by publish time (self, other
    queued articles, payload images). og_file: local path of the
    og:image when it is not yet in the repo (payload), for size check."""
    problems = []
    for p in pg.validate_html(text, dest, BASE, ROOT):
        m = re.search(r"-> (\S+)$", p)
        if p.startswith("broken local reference") and m and m.group(1) in allowed_missing:
            continue
        if p.startswith("og:image file missing:") and og_file is not None:
            continue
        problems.append(p)
    if og_file is not None:
        size = pg.image_size(og_file)
        if size != (1200, 630):
            problems.append(f"og:image payload file is {size}, must be (1200, 630)")
    m = re.search(r"<title>([^<]*)</title>", text, re.I)
    title = m.group(1).strip() if m else ""
    if not (15 <= len(title) <= 65):
        problems.append(f"title is {len(title)} chars, must be 15-65: {title!r}")
    links = set()
    for href in re.findall(r'href="([^"]+)"', text):
        r = pg._local_rel(href, dest, BASE)
        if r and r.endswith(".html") and r != dest:
            links.add(r)
    if len(links) < 3:
        problems.append(f"only {len(links)} internal page links, must be >=3")
    return problems


def check_entry(e, queue, zip_names, payload_dir):
    dest = dest_of(e)
    problems = []
    # refs allowed to not exist yet: self + queued due on/before this
    allowed = {dest}
    for other in queue:
        if other.get("approved") is True and other.get("status") == "queued" \
                and other.get("date", "") <= e.get("date", ""):
            allowed.add(dest_of(other))
    og_file = None
    if GSH:
        src = ROOT / "_queue" / e["file"]
        if not src.exists():
            return [f"queued file missing: _queue/{e['file']}"]
        text = src.read_text(encoding="utf-8", errors="ignore")
        for field in ("title", "card_text", "image", "image_alt",
                      "display_date", "read_time"):
            if not e.get(field):
                problems.append(f"queue entry missing {field}")
        if e.get("card_category") not in CATEGORIES:
            problems.append(f"unknown card_category {e.get('card_category')!r}")
    else:
        folder = e["folder"]
        for name in (e["article_file"], "card.html", "anchor.txt"):
            if f"{folder}/{name}" not in zip_names:
                problems.append(f"payload missing {folder}/{name}")
        if problems:
            return problems
        text = (payload_dir / folder / e["article_file"]).read_text(
            encoding="utf-8", errors="ignore")
        for name in zip_names:
            if name.startswith("images/"):
                allowed.add(name)
        img = e.get("image", "")
        if not (payload_dir / "images" / img).exists() \
                and not (ROOT / "images" / img).exists():
            problems.append(f"hero image missing from payload and repo: {img}")
        m = re.search(r'property="og:image" content="([^"]+)"', text)
        if m:
            rel = pg._local_rel(m.group(1), dest, BASE)
            if rel and not (ROOT / rel).exists() and (payload_dir / rel).exists():
                og_file = payload_dir / rel
    return problems + validate_candidate(text, dest, allowed, og_file)


def main():
    queue = load_queue()
    zip_names, payload_dir = payload()
    due = [e for e in queue if e.get("approved") is True
           and e.get("status") == "queued"]
    bad = 0
    for e in sorted(due, key=lambda x: x.get("date", "")):
        problems = check_entry(e, queue, zip_names, payload_dir)
        if problems:
            bad += 1
            print(f"QUEUE GUARD FAILED {e.get('date')} {dest_of(e)}:")
            for p in problems:
                print(f"  - {p}")
        else:
            print(f"Queue guard passed: {e.get('date')} {dest_of(e)}")
    if bad:
        print(f"QUEUE GUARD: {bad} defective scheduled article(s) - "
              "fix before they can stay scheduled.")
        return 1
    print(f"Queue guard passed: {len(due)} scheduled article(s), 0 defects.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
