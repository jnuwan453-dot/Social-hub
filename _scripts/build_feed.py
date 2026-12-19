#!/usr/bin/env python3
"""
build_feed.py — Generate the Global Social Hub RSS 2.0 feed (feed.xml).

Source of truth: the LIVE sitemap (https://theglobalsocialhub.com/sitemap.xml).
Every URL under /articles/ is fetched once; title, description, publish date
(JSON-LD datePublished) and hero image (og:image) are read from the page itself,
so the feed can never drift from what is actually on the site.

Output: valid RSS 2.0 with content:encoded (full article body), media:content
(hero image) and an enclosure when the image size/type can be confirmed.
Newest first, max 100 items. Stdlib only — runs anywhere, including GitHub Actions.

Usage:
    python3 build_feed.py [--out feed.xml] [--sitemap URL] [--max 100]
"""
import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, time, timezone, timedelta
from email.utils import format_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin
from xml.etree import ElementTree as ET
from xml.dom import minidom

SITE = "https://theglobalsocialhub.com"
FEED_URL = SITE + "/feed.xml"
CHANNEL_TITLE = "Global Social Hub"
CHANNEL_DESC = "Science, space and technology — explained in plain English."
COLOMBO = timezone(timedelta(hours=5, minutes=30))
# Articles publish in the ~06:30 Asia/Colombo slot; used when a page only
# carries a date (no time) in its JSON-LD.
PUBLISH_TIME = time(6, 30)

UA = {"User-Agent": "GSH-FeedBuilder/1.0 (+https://theglobalsocialhub.com/)"}


def fetch(url, binary=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "ignore")


def head_info(url):
    """Return (content_length, content_type) or (None, None)."""
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.headers.get("Content-Length"), r.headers.get_content_type()
    except Exception:
        return None, None


# ---------- page parsing ----------

class MetaParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.title_tag = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            key = a.get("property") or a.get("name")
            if key and a.get("content"):
                self.meta.setdefault(key.lower(), a["content"])
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title_tag += data


class BodyExtractor(HTMLParser):
    """Extract inner HTML of the first <div class="article-body">, nesting-aware."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.capturing = False
        self.depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if not self.capturing:
            if tag == "div" and "article-body" in dict(attrs).get("class", ""):
                self.capturing = True
                self.depth = 1
            return
        if tag == "div":
            self.depth += 1
        self.parts.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        if self.capturing:
            self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if not self.capturing:
            return
        if tag == "div":
            self.depth -= 1
            if self.depth == 0:
                self.capturing = False
                return
        self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if self.capturing:
            self.parts.append(data)

    def handle_entityref(self, name):
        if self.capturing:
            self.parts.append(f"&{name};")

    def handle_charref(self, name):
        if self.capturing:
            self.parts.append(f"&#{name};")


def absolutize(html, base):
    html = re.sub(r'(src|href)="/(?!/)', r'\1="' + SITE + "/", html)
    html = re.sub(r'(src|href)="(?!https?:|#|mailto:)([^"]+)"',
                  lambda m: f'{m.group(1)}="{urljoin(base, m.group(2))}"', html)
    return html


def parse_article(url):
    html = fetch(url)
    mp = MetaParser()
    mp.feed(html)
    title = (mp.meta.get("og:title") or mp.title_tag).strip()
    title = re.sub(r"\s*\|\s*Global Social Hub\s*$", "", title)
    desc = (mp.meta.get("description") or mp.meta.get("og:description") or "").strip()
    hero = mp.meta.get("og:image", "")

    pub = None
    for m in re.finditer(r'"datePublished"\s*:\s*"([^"]+)"', html):
        try:
            raw = m.group(1)
            if "T" in raw:
                pub = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            else:
                d = datetime.strptime(raw, "%Y-%m-%d").date()
                pub = datetime.combine(d, PUBLISH_TIME, tzinfo=COLOMBO)
            break
        except ValueError:
            continue
    if pub is None:  # last resort: visible "Month D, YYYY" byline
        m = re.search(r"(January|February|March|April|May|June|July|August|"
                      r"September|October|November|December)\s+\d{1,2},\s+20\d\d", html)
        if m:
            d = datetime.strptime(m.group(0), "%B %d, %Y").date()
            pub = datetime.combine(d, PUBLISH_TIME, tzinfo=COLOMBO)
    if pub is None:
        raise ValueError("no publish date found")

    be = BodyExtractor()
    be.feed(html)
    body = absolutize("".join(be.parts).strip(), url)
    if hero and not hero.startswith("http"):
        hero = urljoin(url, hero)
    return {"title": title, "link": url, "desc": desc, "hero": hero,
            "pub": pub, "body": body}


# ---------- feed building ----------

def build_feed(items):
    rss = ET.Element("rss", {
        "version": "2.0",
        "xmlns:content": "http://purl.org/rss/1.0/modules/content/",
        "xmlns:media": "http://search.yahoo.com/mrss/",
        "xmlns:atom": "http://www.w3.org/2005/Atom",
        "xmlns:dc": "http://purl.org/dc/elements/1.1/",
    })
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = CHANNEL_TITLE
    ET.SubElement(ch, "link").text = SITE + "/"
    ET.SubElement(ch, "description").text = CHANNEL_DESC
    ET.SubElement(ch, "language").text = "en-us"
    ET.SubElement(ch, "{http://www.w3.org/2005/Atom}link",
                  {"href": FEED_URL, "rel": "self", "type": "application/rss+xml"})
    ET.SubElement(ch, "lastBuildDate").text = format_datetime(datetime.now(timezone.utc))
    img = ET.SubElement(ch, "image")
    ET.SubElement(img, "url").text = SITE + "/home-banner.webp"
    ET.SubElement(img, "title").text = CHANNEL_TITLE
    ET.SubElement(img, "link").text = SITE + "/"

    for it in items:
        item = ET.SubElement(ch, "item")
        ET.SubElement(item, "title").text = it["title"]
        ET.SubElement(item, "link").text = it["link"]
        g = ET.SubElement(item, "guid", {"isPermaLink": "true"})
        g.text = it["link"]
        ET.SubElement(item, "pubDate").text = format_datetime(it["pub"].astimezone(timezone.utc))
        ET.SubElement(item, "description").text = it["desc"]
        content = it["body"] or f"<p>{it['desc']}</p>"
        if it["hero"] and it["hero"] not in content:
            content = f'<p><img src="{it["hero"]}" alt=""/></p>' + content
        ce = ET.SubElement(item, "{http://purl.org/rss/1.0/modules/content/}encoded")
        ce.text = content
        if it["hero"]:
            ET.SubElement(item, "{http://search.yahoo.com/mrss/}content",
                          {"url": it["hero"], "medium": "image"})
            length, ctype = head_info(it["hero"])
            if length and ctype and ctype.startswith("image/"):
                ET.SubElement(item, "enclosure",
                              {"url": it["hero"], "length": str(length), "type": ctype})
    return rss


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="feed.xml")
    ap.add_argument("--sitemap", default=SITE + "/sitemap.xml")
    ap.add_argument("--max", type=int, default=100)
    args = ap.parse_args()

    sm = fetch(args.sitemap)
    urls = [u for u in re.findall(r"<loc>(.*?)</loc>", sm) if "/articles/" in u]
    print(f"sitemap: {len(urls)} article URLs", file=sys.stderr)

    items, failed = [], []
    for u in urls:
        try:
            items.append(parse_article(u))
        except Exception as e:
            failed.append((u, str(e)))
    items.sort(key=lambda x: x["pub"], reverse=True)
    items = items[: args.max]
    print(f"parsed: {len(items)} items; failed: {len(failed)}", file=sys.stderr)
    for u, e in failed:
        print(f"  SKIP {u}: {e}", file=sys.stderr)

    xml_bytes = ET.tostring(build_feed(items), encoding="utf-8")
    pretty = minidom.parseString(xml_bytes).toprettyxml(indent="  ", encoding="UTF-8")
    with open(args.out, "wb") as f:
        f.write(pretty)
    print(f"wrote {args.out} with {len(items)} items")


if __name__ == "__main__":
    main()
