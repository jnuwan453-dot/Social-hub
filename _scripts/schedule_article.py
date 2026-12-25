#!/usr/bin/env python3
"""Schedule an article - the ONLY supported way into the queue
(2026-12-25, Nuwan's order: a defective article must not be possible
to schedule).

Runs the full schedule-time guard FIRST. Any defect: refuses, prints
every defect, touches nothing (no queue entry, no payload copy).
Clean: copies payload + appends the queue entry. --approved may be
passed ONLY after Nuwan has seen the article and said OK; without it
the entry is queued unapproved and cannot publish.
"""
import argparse, json, re, shutil, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import queue_guard as qg

ROOT = qg.ROOT


def refuse(problems):
    print("SCHEDULING REFUSED - article has defects, nothing was queued:")
    for p in problems:
        print(f"  - {p}")
    return 1


def allowed_for(queue, date, extra):
    allowed = set(extra)
    for e in queue:
        if e.get("approved") is True and e.get("status") == "queued" \
                and e.get("date", "") <= date:
            allowed.add(qg.dest_of(e))
    return allowed


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--article", required=True, help="article HTML file")
    ap.add_argument("--date", required=True, help="publish date YYYY-MM-DD")
    ap.add_argument("--approved", action="store_true",
                    help="ONLY after Nuwan saw it and said OK")
    if qg.GSH:
        ap.add_argument("--title", required=True)
        ap.add_argument("--category", required=True)
        ap.add_argument("--card-text", required=True)
        ap.add_argument("--image", required=True)
        ap.add_argument("--image-alt", required=True)
        ap.add_argument("--read-time", type=int, default=5)
        ap.add_argument("--display-date", default="")
    else:
        ap.add_argument("--dest", required=True, help="guides/x.html")
        ap.add_argument("--folder", required=True, help="payload folder dayXX")
        ap.add_argument("--hub", default="best-tools.html")
        ap.add_argument("--category-hub", default="")
        ap.add_argument("--card", required=True)
        ap.add_argument("--card2", default="")
        ap.add_argument("--anchor", required=True)
        ap.add_argument("--image", required=True, help="hero image file")
    a = ap.parse_args()
    queue = qg.load_queue()
    text = Path(a.article).read_text(encoding="utf-8", errors="ignore")

    if qg.GSH:
        fname = Path(a.article).name
        dest = f"articles/{fname}"
        if any(e.get("file") == fname and e.get("status") == "queued"
               for e in queue):
            return refuse([f"{fname} is already queued"])
        problems = qg.validate_candidate(
            text, dest, allowed_for(queue, a.date, {dest}))
        if a.category not in qg.CATEGORIES:
            problems.append(f"unknown category {a.category!r}")
        if problems:
            return refuse(problems)
        shutil.copy(a.article, ROOT / "_queue" / fname)
        from datetime import date as _d
        disp = a.display_date or _d.fromisoformat(a.date).strftime("%B %-d, %Y")
        queue.append({
            "date": a.date, "display_date": disp, "file": fname,
            "title": a.title, "card_category": a.category,
            "card_text": a.card_text, "image": a.image,
            "image_alt": a.image_alt, "read_time": a.read_time,
            "status": "queued", "approved": bool(a.approved)})
    else:
        dest = a.dest
        if any(e.get("article") == dest and e.get("status") == "queued"
               for e in queue):
            return refuse([f"{dest} is already queued"])
        img = Path(a.image)
        stem = img.name.rsplit(".", 1)[0]
        siblings = [img] + [img.parent / f"{stem}-{s}.webp"
                            for s in ("480w", "800w", "og-1200x630")]
        present = [p for p in siblings if p.exists()]
        extra = {dest} | {f"images/{p.name}" for p in present}
        og_file = None
        m = re.search(r'property="og:image" content="([^"]+)"', text)
        if m:
            rel = qg.pg._local_rel(m.group(1), dest, qg.BASE)
            cand = img.parent / Path(rel).name if rel else None
            if rel and not (ROOT / rel).exists() and cand and cand.exists():
                og_file = cand
        problems = qg.validate_candidate(
            text, dest, allowed_for(queue, a.date, extra), og_file)
        for label, path in (("card", a.card), ("image", a.image)):
            if not Path(path).exists():
                problems.append(f"{label} file missing: {path}")
        if a.card2 and not Path(a.card2).exists():
            problems.append(f"card2 file missing: {a.card2}")
        if problems:
            return refuse(problems)
        zpath = ROOT / "queue" / "toolstack-queue.zip"
        with zipfile.ZipFile(zpath, "a", zipfile.ZIP_DEFLATED) as z:
            z.write(a.article, f"{a.folder}/{Path(dest).name}")
            z.write(a.card, f"{a.folder}/card.html")
            if a.card2:
                z.write(a.card2, f"{a.folder}/card2.html")
            z.writestr(f"{a.folder}/anchor.txt", a.anchor)
            for p in present:
                z.write(p, f"images/{p.name}")
        entry = {"date": a.date, "folder": a.folder, "article": dest,
                 "article_file": Path(dest).name, "hub": a.hub,
                 "image": img.name, "status": "queued",
                 "approved": bool(a.approved)}
        if a.category_hub:
            entry["category_hub"] = a.category_hub
        queue.append(entry)

    qg.QUEUE_JSON.write_text(
        json.dumps(queue, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    print(f"Scheduled {dest} for {a.date} "
          f"(approved={bool(a.approved)}). Queue guard passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
