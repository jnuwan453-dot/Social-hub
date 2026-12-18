#!/usr/bin/env python3
"""RSS -> OneSignal auto-push for Global Social Hub.

Polls https://theglobalsocialhub.com/feed.xml, compares items against
_scripts/push_state.json (list of already-pushed item ids), and sends a
OneSignal web push for each NEW item. State is only advanced for items
whose push succeeded, so a failed run retries next time.

Safety rules:
- If the state file is missing, it is seeded with the current feed
  (nothing is sent) -- the first run can never blast old articles.
- At most MAX_PER_RUN pushes per run.
- Exit code 1 if any OneSignal call fails, so the Actions run goes red
  and GitHub emails the repo owner.
"""
import json
import os
import sys
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

FEED_URL = "https://theglobalsocialhub.com/feed.xml"
STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "push_state.json")
API_URL = "https://api.onesignal.com/notifications"
MAX_PER_RUN = 3
MAX_DESC = 180


def fetch_feed():
    req = urllib.request.Request(FEED_URL, headers={"User-Agent": "gsh-rss-push/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def parse_items(xml_bytes):
    root = ET.fromstring(xml_bytes)
    items = []
    for it in root.findall("./channel/item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        desc = (it.findtext("description") or "").strip()
        guid = (it.findtext("guid") or "").strip()
        if not link or not title:
            continue
        items.append({"id": guid or link, "title": title, "link": link, "desc": desc})
    return items


def load_state():
    if not os.path.exists(STATE_PATH):
        return None
    with open(STATE_PATH) as f:
        return set(json.load(f).get("seen", []))


def save_state(seen_ids):
    with open(STATE_PATH, "w") as f:
        json.dump({"seen": sorted(seen_ids)}, f, indent=1)


def auth_header(api_key):
    # OneSignal has two REST key formats with different auth headers:
    # new keys (os_v2_app_...) use "Key <key>", legacy keys use
    # "Basic <key>". Detect from the key itself so a key of either
    # format works without code changes. Strip whitespace so a
    # paste artefact can never break authentication.
    key = api_key.strip()
    return "Key " + key if key.startswith("os_v2_") else "Basic " + key


def validate_key(app_id, api_key):
    # Read-only check that the key authenticates for this app, so an
    # invalid key fails loudly at the start of every run instead of
    # being discovered only when a real article is waiting to be
    # pushed. Only an auth rejection (401/403) fails the run;
    # transient API/network errors warn and let the run continue.
    req = urllib.request.Request(
        "https://api.onesignal.com/apps/" + app_id,
        headers={"Authorization": auth_header(api_key)},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False
        print(f"key validation warning: HTTP {e.code} (continuing)")
        return True
    except Exception as e:
        print(f"key validation warning: {e} (continuing)")
        return True


def send_push(app_id, api_key, item):
    desc = item["desc"]
    if len(desc) > MAX_DESC:
        desc = desc[: MAX_DESC - 1].rstrip() + "…"
    payload = {
        "app_id": app_id,
        "included_segments": ["All"],
        "headings": {"en": item["title"]},
        "contents": {"en": desc or item["title"]},
        "url": item["link"],
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": auth_header(api_key),
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8", "replace")
        return r.status, body


def main():
    app_id = os.environ.get("ONESIGNAL_APP_ID", "")
    api_key = os.environ.get("ONESIGNAL_REST_API_KEY", "")
    if not app_id or not api_key:
        print("ERROR: ONESIGNAL_APP_ID / ONESIGNAL_REST_API_KEY not set", file=sys.stderr)
        return 1

    _k = api_key.strip()
    _scheme = "Key" if _k.startswith("os_v2_") else "Basic"
    print(f"api key fingerprint: {len(_k)} chars, prefix {_k[:4]}, auth scheme: {_scheme}")

    if not validate_key(app_id, api_key):
        print("FATAL: OneSignal API key is INVALID - fix the ONESIGNAL_REST_API_KEY secret", file=sys.stderr)
        return 1
    print("key validation: OK")

    items = parse_items(fetch_feed())
    print(f"feed items: {len(items)}")

    seen = load_state()
    if seen is None:
        save_state({i['id'] for i in items})
        print("state file missing -> seeded with current feed, nothing sent")
        return 0

    new_items = [i for i in items if i["id"] not in seen]
    print(f"new items: {len(new_items)}")
    if not new_items:
        return 0

    failures = 0
    sent = 0
    for item in new_items:
        if sent >= MAX_PER_RUN:
            print(f"cap reached ({MAX_PER_RUN}); remaining new items wait for next run")
            break
        try:
            status, body = send_push(app_id, api_key, item)
            print(f"push OK [{status}] {item['title'][:60]} -> {body[:120]}")
            seen.add(item["id"])
            sent += 1
        except urllib.error.HTTPError as e:
            print(f"push FAILED HTTP {e.code} for {item['link']}: {e.read().decode('utf-8','replace')[:200]}", file=sys.stderr)
            failures += 1
        except Exception as e:  # network etc.
            print(f"push FAILED for {item['link']}: {e}", file=sys.stderr)
            failures += 1

    save_state(seen)
    if failures:
        print(f"{failures} push(es) failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
