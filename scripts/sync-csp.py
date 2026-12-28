#!/usr/bin/env python3
"""Put the same Content Security Policy (CSP) in every page.

GitHub Pages cannot send custom HTTP headers, so the policy is a <meta> tag in
each page, redirect stubs and 404.html included. It lists which external
services a page may load. Anything else is blocked by the browser.

Adding a service (a new tag in Google Tag Manager, a new embed, a new form)?
Add its domain to POLICY below and run this script, otherwise it will not load.

Usage:
  python3 scripts/sync-csp.py           # write the policy into every page
  python3 scripts/sync-csp.py --check   # only report pages that differ (exit 1)

The deploy workflow runs this script too. It is idempotent.

Limits: 'unsafe-inline' is needed for Google Tag Manager and the inline cookie
banner settings (a static host cannot generate nonces). frame-ancestors,
report-uri and sandbox do not work in a <meta> tag.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"assets", "scripts", ".github", ".cursor", ".git"}

# The form loader on webforms.pipedrive.com fetches the rest from pipedriveassets.com.
PIPEDRIVE = "https://*.pipedrive.com https://*.pipedriveassets.com"

# Google Ads and Analytics also call the visitor's local Google domain. CSP has
# no wildcard for the ending, so list the countries that matter here.
GOOGLE = " ".join(
    f"https://www.google.{tld}" for tld in ("com", "be", "nl", "fr", "lu", "de", "co.uk")
)
GOOGLE_ADS = (
    "https://www.googletagmanager.com https://*.google-analytics.com https://*.analytics.google.com "
    "https://www.googleadservices.com https://*.g.doubleclick.net https://ad.doubleclick.net "
    f"https://pagead2.googlesyndication.com https://google.com {GOOGLE}"
)

POLICY = {
    "default-src": "'self'",
    "script-src": (
        "'self' 'unsafe-inline' https://www.googletagmanager.com https://tagmanager.google.com "
        "https://www.googleadservices.com https://googleads.g.doubleclick.net https://www.google.com "
        f"https://connect.facebook.net https://*.lfeeder.com {PIPEDRIVE} "
        "https://www.youtube.com https://s.ytimg.com https://player.vimeo.com"
    ),
    "style-src": (
        "'self' 'unsafe-inline' https://fonts.googleapis.com https://www.googletagmanager.com "
        f"https://tagmanager.google.com {PIPEDRIVE}"
    ),
    "font-src": f"'self' data: https://fonts.gstatic.com {PIPEDRIVE}",
    "img-src": (
        f"'self' data: {GOOGLE_ADS} https://ssl.gstatic.com https://www.gstatic.com "
        f"https://www.facebook.com https://*.lfeeder.com {PIPEDRIVE} https://i.ytimg.com https://i.vimeocdn.com"
    ),
    "media-src": "'self'",
    "connect-src": (
        f"'self' {GOOGLE_ADS} https://www.facebook.com https://connect.facebook.net "
        f"https://*.lfeeder.com {PIPEDRIVE} https://vimeo.com"
    ),
    "frame-src": (
        f"'self' {PIPEDRIVE} https://player.vimeo.com https://www.youtube.com "
        "https://www.youtube-nocookie.com https://www.google.com https://www.googletagmanager.com "
        "https://td.doubleclick.net https://www.facebook.com"
    ),
    "form-action": f"'self' {PIPEDRIVE} https://www.facebook.com",
    "base-uri": "'self'",
    "object-src": "'none'",
}

META = '<meta http-equiv="Content-Security-Policy" content="{}">'.format(
    "; ".join(f"{name} {value}" for name, value in POLICY.items())
)
EXISTING_RE = re.compile(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n?', re.IGNORECASE)
# After the charset (which must stay within the first 1024 bytes), before any script.
CHARSET_RE = re.compile(r"<meta\b[^>]*charset=[^>]*>[ \t]*\n?", re.IGNORECASE)
HEAD_RE = re.compile(r"<head\b[^>]*>[ \t]*\n?", re.IGNORECASE)


def with_policy(content: str) -> str | None:
    content = EXISTING_RE.sub("", content)
    anchor = CHARSET_RE.search(content)
    if not anchor or re.search(r"<script\b", content[: anchor.start()], re.IGNORECASE):
        anchor = HEAD_RE.search(content)
    if not anchor:
        return None
    before = content[: anchor.end()]
    newline = "" if before.endswith("\n") else "\n"
    return f"{before}{newline}{META}\n{content[anchor.end():]}"


def main() -> int:
    check = "--check" in sys.argv[1:]
    changed = []
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in SKIP_DIRS:
            continue
        content = path.read_text(encoding="utf-8")
        new = with_policy(content)
        if new is None:
            sys.exit(f"{rel}: no <head> found, cannot place the policy")
        if new != content:
            changed.append(str(rel))
            if not check:
                path.write_text(new, encoding="utf-8")
    print(f"{len(changed)} page(s) {'differ from' if check else 'updated to'} the security policy")
    return 1 if check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
