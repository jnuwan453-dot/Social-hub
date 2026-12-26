#!/usr/bin/env python3
"""Page guard (2026-12-25 permanent prevention, rules 91/95/96).

Every NEW or CHANGED HTML page must pass before it ships, whatever route
created it (tool, path, quiz, calculator, guide, article). The scheduled
article publisher already runs prepublish_guard; direct pushes bypassed
it, which is how missing meta / long titles / broken relative links /
stale counts kept recurring daily. This guard closes that route.

Checks per page: title 15-65 chars, full meta set (via prepublish_guard),
canonical/og:url match, og:image real 1200x630, duplicate attributes,
broken local refs, >=3 distinct internal page links, sitemap contains
the page (unless noindex), ToolStack tool-count claims match the real
tools/ count, and (for new pages) at least one other page links to it.

Usage:
  python3 page_guard.py --root . --base https://example.com --changed
  python3 page_guard.py --root . --base https://example.com page.html [...]
Exit 1 with a clear list on any failure. Never warn-and-pass.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import prepublish_guard as pg

SKIP = ("404.html",)

def breadcrumb_problems(text, rel):
    """Google BreadcrumbList spec: every ListItem needs position, name and
    item (URL); positions must run 1..n in order. 2026-12-26 Search Console
    flagged missing "item": tool entries had been inserted into the
    BreadcrumbList (with "url", high positions) instead of the ItemList.
    This check fails that whole defect class before it ships."""
    problems = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        try:
            data = json.loads(block)
        except Exception:
            continue  # invalid JSON-LD is caught by schema checks elsewhere
        for obj in (data if isinstance(data, list) else [data]):
            if not (isinstance(obj, dict) and obj.get("@type") == "BreadcrumbList"):
                continue
            els = obj.get("itemListElement") or []
            for i, e in enumerate(els, 1):
                if not isinstance(e, dict) or not e.get("name") or not e.get("item"):
                    problems.append(
                        f"{rel}: BreadcrumbList entry {i} ({e.get('name') if isinstance(e, dict) else e!r}) "
                        f"missing \"item\" URL (tool entries belong in ItemList, not BreadcrumbList)")
                elif e.get("position") != i:
                    problems.append(
                        f"{rel}: BreadcrumbList position {e.get('position')} at slot {i}, "
                        f"positions must run 1..n in order")
    return problems

def schema_problems(text, rel):
    """Schema validity beyond breadcrumbs (2026-12-26 full audit):
    JSON-LD must parse, FAQ schema must match the visible FAQ text,
    Article schema needs headline + image, ItemList positions 1..n."""
    import html as _html
    def norm(s):
        s = re.sub(r"<script.*?</script>|<style.*?</style>", "", s or "", flags=re.S)
        s = _html.unescape(re.sub(r"<[^>]+>", " ", s))
        s = re.sub(r"\s+", " ", s).strip()
        return re.sub(r"\s+([.,!?;:])", r"\1", s)
    visible = norm(text)
    problems = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        try:
            data = json.loads(block)
        except Exception:
            problems.append(f"{rel}: invalid JSON-LD block")
            continue
        for obj in (data if isinstance(data, list) else [data]):
            if not isinstance(obj, dict):
                continue
            typ = obj.get("@type")
            if typ == "FAQPage":
                for q in obj.get("mainEntity", []):
                    ans = norm((q.get("acceptedAnswer") or {}).get("text", ""))
                    if ans and ans not in visible:
                        problems.append(f"{rel}: FAQ schema answer != visible text ({q.get('name')!r})")
            elif typ in ("Article", "NewsArticle", "BlogPosting"):
                for field in ("headline", "image"):
                    if not obj.get(field):
                        problems.append(f"{rel}: Article schema missing {field}")
            elif typ == "ItemList":
                els = obj.get("itemListElement") or []
                pos = [e.get("position") for e in els if isinstance(e, dict)]
                if pos != list(range(1, len(els) + 1)):
                    problems.append(f"{rel}: ItemList positions not sequential 1..{len(els)}: {pos}")
    return problems

def check_page(root, base, rel, new_pages):
    path = root / rel
    if not path.is_file() or rel in SKIP:
        return []
    text = path.read_text(encoding="utf-8", errors="ignore")
    if 'http-equiv="refresh"' in text:  # redirect stub
        return []
    problems = [f"{rel}: {p}" for p in pg.validate_html(text, rel, base, root)]
    problems += breadcrumb_problems(text, rel)
    problems += schema_problems(text, rel)
    if rel == "index.html":  # homepage canonical is the bare domain
        problems = [p for p in problems if "canonical" not in p and "og:url" not in p]
    m = re.search(r"<title>([^<]*)</title>", text, re.I)
    title = (m.group(1).strip() if m else "")
    if not (15 <= len(title) <= 65):
        problems.append(f"{rel}: title is {len(title)} chars, must be 15-65: {title!r}")
    # internal page links >=3 distinct
    links = set()
    for href in re.findall(r'href="([^"]+)"', text):
        r = pg._local_rel(href, rel, base)
        if r and r.endswith(".html") and r != rel:
            links.add(r)
    if len(links) < 3:
        problems.append(f"{rel}: only {len(links)} internal page links, must be >=3")
    # sitemap contains page (unless noindex)
    sm = root / "sitemap.xml"
    if sm.is_file() and "noindex" not in text and rel != "index.html":
        if f"{base}/{rel}" not in sm.read_text(errors="ignore"):
            problems.append(f"{rel}: not in sitemap.xml (add it, never drop URLs)")
    # ToolStack count claims
    tools = root / "tools"
    if tools.is_dir():
        actual = len(list(tools.glob("*.html")))
        for claim in re.findall(r"(\d+) (?:reviewed tools|tools in the directory|Tools Checked|published tool reviews)", text):
            if int(claim) != actual:
                problems.append(f"{rel}: claims {claim} tools, actual is {actual} "
                                f"(run scripts/sync_site_counts.py)")
                break
    # orphan: new page must be linked from somewhere else
    if rel in new_pages:
        linked = False
        for other in root.rglob("*.html"):
            if other == path:
                continue
            t = other.read_text(errors="ignore")
            if f'href="{rel}"' in t or f'href="../{rel}"' in t or f"{base}/{rel}" in t:
                linked = True; break
        if not linked:
            problems.append(f"{rel}: orphan - no other page links to it")
    return problems

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--base", required=True)
    ap.add_argument("--changed", action="store_true",
                    help="check HTML changed in HEAD vs HEAD~1 (CI mode)")
    ap.add_argument("pages", nargs="*")
    a = ap.parse_args()
    root = Path(a.root); base = a.base.rstrip("/")
    pages, new_pages = list(a.pages), set()
    if a.changed:
        out = subprocess.run(["git", "-C", str(root), "diff", "--name-status",
                              "HEAD~1", "HEAD", "--", "*.html"],
                             capture_output=True, text=True).stdout
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                # _queue/ holds scheduled articles whose canonical/links
                # already point at their future /articles/ URL; the
                # queue guard owns those, page guard checks live pages.
                if parts[-1].startswith("_queue/"):
                    continue
                pages.append(parts[-1])
                if parts[0].startswith("A"):
                    new_pages.add(parts[-1])
    if not pages:
        print("Page guard: no HTML pages to check."); return 0
    problems = []
    for rel in sorted(set(pages)):
        problems += check_page(root, base, rel, new_pages)
    if problems:
        print("PAGE GUARD FAILED - fix before publishing:")
        for p in problems: print("  -", p)
        return 1
    print(f"Page guard passed: {len(set(pages))} page(s).")
    return 0

if __name__ == "__main__":
    sys.exit(main())
