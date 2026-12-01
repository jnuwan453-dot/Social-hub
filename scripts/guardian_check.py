#!/usr/bin/env python3
"""Guardian check: reads the live sitemap.xml, verifies every URL
returns HTTP 200 and each page's og:image / first images load.
Prints a Markdown report of failures; exits 1 when problems found.
Set SITE to the site origin."""
import os, re, sys, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
SITE = os.environ.get("SITE", "").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 (GuardianCheck)"}
def fetch(url, method="GET", limit=None):
    req = urllib.request.Request(url, headers=UA, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read(limit) if limit else r.read()
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:
        return f"ERROR: {e}", b""
def check_page(url):
    problems = []
    status, body = fetch(url, limit=400000)
    if status != 200:
        problems.append(f"page returns {status}")
        return problems
    html = body.decode("utf-8", "ignore")
    imgs = set()
    m = re.search(r'og:image"\s+content="([^"]+)"', html)
    if m:
        imgs.add(m.group(1))
    for src in re.findall(r'<img[^>]+src="([^"]+)"', html)[:3]:
        if src.startswith("http"):
            imgs.add(src)
        elif src.startswith("/"):
            imgs.add(SITE + src)
    for img in imgs:
        s, _ = fetch(img, method="HEAD")
        if s != 200:
            s2, _ = fetch(img, method="GET", limit=1000)
            if s2 != 200:
                problems.append(f"image {img} returns {s2}")
    return problems
def main():
    if not SITE:
        print("SITE env var not set")
        return 2
    status, body = fetch(f"{SITE}/sitemap.xml")
    if status != 200:
        print(f"## Guardian check FAILED for {SITE}\n\n- sitemap.xml returns {status}")
        return 1
    urls = re.findall(r"<loc>([^<]+)</loc>", body.decode("utf-8", "ignore"))
    print(f"Checking {len(urls)} sitemap URLs on {SITE} ...")
    failures = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for url, problems in zip(urls, ex.map(check_page, urls)):
            if problems:
                failures[url] = problems
    s, _ = fetch(SITE + "/")
    if s != 200:
        failures[SITE + "/"] = [f"homepage returns {s}"]
    if failures:
        print(f"\n## Guardian check FAILED for {SITE}\n")
        for url, problems in failures.items():
            for p in problems:
                print(f"- {url} — {p}")
        return 1
    print(f"All {len(urls)} pages and their images are healthy.")
    return 0
if __name__ == "__main__":
    sys.exit(main())
