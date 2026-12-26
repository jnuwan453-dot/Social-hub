#!/usr/bin/env python3
"""Pre-publish guard (2026-12-24 audit permanent fix).

Fail-closed validation for an article about to publish, so the defect
classes found in the 2026-12-24 full check can never ship again:
duplicate attributes (voicebox duplicate srcset -> 404), duplicate or
missing canonical / og:url / og:* / twitter:* tags, canonical != og:url
!= the article URL, broken local references (src/href/srcset/og:image),
og:image not a real 1200x630 file with truthful og:image:width/height,
schema headline != H1, and UK spellings (US-English rule).

Stdlib only. Used by publish_scheduled.py; also runnable standalone:
  python3 prepublish_guard.py --root . --base https://example.com \
      --rel articles/x.html [--file path/to/x.html]
Exit 1 and print every problem when the article must not publish.
"""
import argparse
import re
import struct
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

REQUIRED_META = ("description", "og:type", "og:title", "og:description",
                 "og:url", "og:image", "og:image:width", "og:image:height",
                 "twitter:card", "twitter:title", "twitter:description",
                 "twitter:image")
UK_SPELLINGS = ("behaviour", "licence", "labelled", "mislabelled",
                "modelled", "organised", "favourite", "utilise",
                "customise", "personalise", "optimise", "recognise")


def image_size(path):
    """(width, height) from PNG/JPEG/GIF/WebP headers, else None."""
    try:
        data = Path(path).read_bytes()[:65536]
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return struct.unpack("<HH", data[6:10])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8X":
            return (int.from_bytes(data[24:27], "little") + 1,
                    int.from_bytes(data[27:30], "little") + 1)
        if chunk == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if chunk == b"VP8 ":
            return (int.from_bytes(data[26:28], "little") & 0x3FFF,
                    int.from_bytes(data[28:30], "little") & 0x3FFF)
        return None
    if data[:2] == b"\xff\xd8":  # JPEG: scan for SOF0/SOF2
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return (w, h)
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            length = struct.unpack(">H", data[i + 2:i + 4])[0]
            i += 2 + length
    return None


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.duplicate_attrs = []
        self.meta = {}          # key -> [contents]
        self.canonicals = []
        self.refs = []          # src/href/srcset candidates
        self.h1 = []
        self._in_h1 = False
        self.ldjson = []
        self._in_ld = False
        self._ld = []
        self.text = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        names = [a.lower() for a, _ in attrs]
        for name, count in Counter(names).items():
            if count > 1:
                self.duplicate_attrs.append(f"<{tag} {name} x{count}>")
        a = dict(attrs)
        if tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key:
                self.meta.setdefault(key, []).append(a.get("content", ""))
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonicals.append(a.get("href", ""))
        if tag == "h1":
            self._in_h1 = True
        if tag in ("script", "style"):
            self._skip += 1
            if tag == "script" and a.get("type", "").strip() == "application/ld+json":
                self._in_ld = True
                self._ld = []
        for attr in ("src", "href"):
            if a.get(attr):
                self.refs.append(a[attr])
        if a.get("srcset"):
            for part in a["srcset"].split(","):
                cand = part.strip().split()
                if cand:
                    self.refs.append(cand[0])

    def handle_endtag(self, tag):
        if tag == "h1":
            self._in_h1 = False
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
            if tag == "script" and self._in_ld:
                self.ldjson.append("".join(self._ld))
                self._in_ld = False

    def handle_data(self, data):
        if self._in_h1:
            self.h1.append(data)
        if self._in_ld:
            self._ld.append(data)
        elif not self._skip:
            self.text.append(data)


def _local_rel(ref, page_rel, base):
    """Site-relative path for a local ref, or None if external/skip."""
    ref = ref.strip()
    if not ref or ref.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return None
    if ref.startswith(base.rstrip("/") + "/"):
        path = ref[len(base.rstrip("/")) + 1:]
    elif ref.startswith(("http://", "https://", "//")):
        return None
    elif ref.startswith("/"):
        path = ref.lstrip("/")
    else:
        parent = str(Path(page_rel).parent)
        path = ref if parent == "." else f"{parent}/{ref}"
    path = unquote(urlparse(path).path)
    parts = []
    for seg in Path(path).parts:
        if seg == "..":
            if parts:
                parts.pop()
            else:
                return "__escapes_site__/" + path  # ../../ past root: broken
        elif seg != ".":
            parts.append(seg)
    rel = "/".join(parts)
    if rel == "" or rel.endswith("/"):
        rel += "index.html"
    return rel


def validate_html(text, page_rel, base, root):
    """Return a list of problems (empty = safe to publish)."""
    root = Path(root)
    base = base.rstrip("/")
    problems = []
    p = _Parser()
    p.feed(text)
    for dup in p.duplicate_attrs:
        problems.append(f"duplicate attribute {dup}")
    expected_url = f"{base}/{page_rel}"
    if len(p.canonicals) != 1:
        problems.append(f"canonical count is {len(p.canonicals)}, must be 1")
    elif p.canonicals[0] != expected_url:
        problems.append(f"canonical {p.canonicals[0]} != article URL {expected_url}")
    for key in REQUIRED_META:
        vals = p.meta.get(key, [])
        if len(vals) != 1 or not vals[0].strip():
            problems.append(f"meta {key}: {len(vals)} present, must be exactly 1 non-empty")
    og_url = (p.meta.get("og:url") or [""])[0]
    if og_url and og_url != expected_url:
        problems.append(f"og:url {og_url} != article URL {expected_url}")
    # og:image must be a local, real 1200x630 file, dims declared truthfully
    og_image = (p.meta.get("og:image") or [""])[0]
    if og_image:
        rel = _local_rel(og_image, page_rel, base)
        if rel is None:
            problems.append(f"og:image is not a local file: {og_image}")
        elif not (root / rel).is_file():
            problems.append(f"og:image file missing: {rel}")
        else:
            size = image_size(root / rel)
            if size != (1200, 630):
                problems.append(f"og:image {rel} is {size}, must be (1200, 630) "
                                "(padded variant, never a word-cropping crop)")
    for key, want in (("og:image:width", "1200"), ("og:image:height", "630")):
        vals = p.meta.get(key, [])
        if vals and vals[0].strip() != want:
            problems.append(f"{key} declares {vals[0]}, must be {want}")
    twitter_image = (p.meta.get("twitter:image") or [""])[0]
    if twitter_image and og_image and twitter_image != og_image:
        problems.append("twitter:image differs from og:image")
    # broken local references
    for ref in p.refs:
        rel = _local_rel(ref, page_rel, base)
        if rel is None:
            continue
        if rel.startswith("__escapes_site__/") or not (root / rel).exists():
            # extensionless page links may resolve to .html
            if "." not in Path(rel).name and (root / (rel + ".html")).exists():
                continue
            problems.append(f"broken local reference: {ref} -> {rel}")
    # schema headline must match the visible H1
    h1 = re.sub(r"\s+", " ", "".join(p.h1)).strip()
    for block in p.ldjson:
        for headline in re.findall(r'"headline"\s*:\s*"([^"]+)"', block):
            if h1 and headline.strip() != h1:
                problems.append(f"schema headline {headline!r} != H1 {h1!r}")
    # Em-dash ban (Nuwan order 2026-12-26, rule 106): no em-dash anywhere
    # on either site, visible text, meta or schema. Use a comma, colon or
    # hyphen separator instead. Checked on raw HTML so entities and
    # unicode escapes in JSON-LD are caught too.
    em = chr(8212)
    if em in text or "&mdash;" in text or "\\u2014" in text:
        problems.append("em-dash found (banned 2026-12-26): use comma/colon/hyphen")
    visible = " ".join(p.text)
    for word in UK_SPELLINGS:
        if re.search(rf"\b{word}\b", visible, re.I):
            problems.append(f"UK spelling {word!r} (US English rule)")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--rel", required=True, help="site-relative article path")
    ap.add_argument("--file", help="HTML file to check (default: root/rel)")
    args = ap.parse_args(argv)
    path = Path(args.file) if args.file else Path(args.root) / args.rel
    problems = validate_html(path.read_text(encoding="utf-8", errors="ignore"),
                             args.rel, args.base, args.root)
    if problems:
        print(f"PRE-PUBLISH GUARD FAILED for {args.rel}:")
        for prob in problems:
            print(f"  - {prob}")
        return 1
    print(f"Pre-publish guard passed: {args.rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
