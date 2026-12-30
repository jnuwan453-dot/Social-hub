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

## Scheduling an article (schedule-time gate, 2026-12-25)

A defective article must NOT be possible to schedule. Schedule ONLY via:

    python3 _scripts/schedule_article.py --article <file.html> --date YYYY-MM-DD \
      --title "..." --category Space --card-text "..." --image <url> \
      --image-alt "..." [--approved]

It runs the full guard first (title 15-65, full meta, canonical/og/twitter,
og:image real 1200x630, duplicate attrs, broken refs, internal links >=3,
schema=H1, US spelling) and REFUSES with the defect list, touching nothing.
--approved only after Nuwan saw the article and said OK.
`.github/workflows/queue-guard.yml` re-checks every scheduled article on any
queue change and fails red naming defects. Publish-time guard is last line only.

## Em-dash ban (2026-12-26, Nuwan order)
No em-dash character anywhere on either site: visible text, title, meta,
alt or JSON-LD schema. Use a comma in sentences, a colon in headings, a
hyphen separator in titles. The guard rejects any page containing one.

- Author meta on every page: `<meta name="author" content="Nuwan Janaka">` (never the site name). Schema author is the Person Nuwan Janaka; publisher stays the Organization.
