#!/usr/bin/env python3
"""One-off US-spelling fix (Nuwan approved 2026-12-03):
voyager article: travelling -> traveling (expect exactly 1)
homo-erectus article: catalogued -> cataloged (expect exactly 1)
Fails loudly if the expected counts are not found."""
import re, sys, pathlib

JOBS = [
    ("articles/voyager-farthest-human-object.html", "travelling", "traveling", 1),
    ("articles/homo-erectus-teeth-china-discovery.html", "catalogued", "cataloged", 1),
]

for path, old, new, expected in JOBS:
    p = pathlib.Path(path)
    text = p.read_text(encoding="utf-8")
    hits = len(re.findall(rf"\b{old}\b", text))
    if hits != expected:
        print(f"ABORT {path}: expected {expected} x '{old}', found {hits}")
        sys.exit(1)
    text = re.sub(rf"\b{old}\b", new, text)
    p.write_text(text, encoding="utf-8")
    print(f"done {path}: {old} -> {new} ({hits})")
print("ALL OK")
