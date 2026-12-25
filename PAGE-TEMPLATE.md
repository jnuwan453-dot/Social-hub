# New page checklist (2026-12-25, rules 91/95/96/99/102)
Every new tool/path/quiz/calculator/guide/article page, before pushing:
1. Title 15-65 chars, search words first. Meta description present.
2. Full social meta: og:type/title/description/url/image + og:image:width 1200
   + og:image:height 630 (real 1200x630 file, padded never word-cropped),
   twitter:card/title/description/image (= og:image). Canonical = og:url = page URL.
3. Premium hero image + look (rule 102), no cropped words in any crop (rule 99).
4. At least 3 internal page links, all relative paths correct for the folder
   (tools/ pages link ../learn.html, never learn.html). Link the new page
   from its hub/category page so it is not an orphan.
5. Add the page to sitemap.xml (never drop existing URLs) and its hub card.
6. ToolStack only: after adding a tool, add its Free Plan Finder row +
   Compare entry, then run: python3 scripts/sync_site_counts.py
7. Run the guard and fix every failure before pushing:
   ToolStack: python3 scripts/page_guard.py --root . --base https://thetoolstackreviews.com <page>
   GSH:       python3 _scripts/page_guard.py --root . --base https://theglobalsocialhub.com <page>
   CI (Page Guard workflow) re-checks changed pages on every push and fails red.
