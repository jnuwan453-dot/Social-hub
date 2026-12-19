#!/usr/bin/env python3
"""Inject the OneSignal web-push SDK snippet into every HTML page (idempotent)
and write OneSignalSDKWorker.js at the site root. Usage:
  python3 onesignal_install.py <site_root> <app_id>"""
import os, sys

root, app_id = sys.argv[1], sys.argv[2]
SNIPPET = (
    '<script src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js" defer></script>\n'
    '<script>\n'
    '  window.OneSignalDeferred = window.OneSignalDeferred || [];\n'
    '  OneSignalDeferred.push(async function(OneSignal) {\n'
    '    await OneSignal.init({\n'
    f'      appId: "{app_id}",\n'
    '      promptOptions: { slidedown: { prompts: [{ type: "push", autoPrompt: true, delay: { pageViews: 1, timeDelay: 15 } }] } },\n'
    '    });\n'
    '  });\n'
    '</script>\n'
)
WORKER = 'importScripts("https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.sw.js");\n'

changed = skipped = 0
for dirpath, _dirs, files in os.walk(root):
    if ".git" in dirpath:
        continue
    for fn in files:
        if not fn.endswith(".html"):
            continue
        path = os.path.join(dirpath, fn)
        with open(path, encoding="utf-8", errors="ignore") as f:
            html = f.read()
        if "OneSignalSDK.page.js" in html:
            skipped += 1
            continue
        if "</head>" not in html:
            skipped += 1
            continue
        html = html.replace("</head>", SNIPPET + "</head>", 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        changed += 1

with open(os.path.join(root, "OneSignalSDKWorker.js"), "w", encoding="utf-8") as f:
    f.write(WORKER)
print(f"injected: {changed}, skipped: {skipped}, worker file written")
