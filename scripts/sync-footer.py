#!/usr/bin/env python3
"""Keep the site footer identical on every page.

The footer lives in one place per language:
  scripts/partials/footer-nl.html
  scripts/partials/footer-en.html
  scripts/partials/footer-fr.html

`{{ROOT}}` in a partial stands for the relative path from the page to the site
root (e.g. "../../" for nl/aanbod/index.html), so links keep working on every
page and in local preview.

Usage:
  python3 scripts/sync-footer.py           # write the footer into every page
  python3 scripts/sync-footer.py --check   # only report pages that differ (exit 1)

Edit the partial, never the footer inside a page: the next run overwrites it.
The deploy workflow runs this script too, so the published site always matches
the partials. It is idempotent.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTIALS = ROOT / "scripts" / "partials"
FOOTER_RE = re.compile(r'<footer class="footer">.*?</footer>', re.DOTALL)
LANGUAGES = ("nl", "en", "fr")
SKIP_DIRS = {"assets", "scripts", ".github", ".cursor", ".git"}


def load_partials() -> dict[str, str]:
    out = {}
    for lang in LANGUAGES:
        text = (PARTIALS / f"footer-{lang}.html").read_text(encoding="utf-8").strip()
        if not FOOTER_RE.fullmatch(text):
            sys.exit(f"{PARTIALS / f'footer-{lang}.html'} must be one <footer class=\"footer\">…</footer> block")
        out[lang] = text
    return out


def page_language(rel: Path) -> str | None:
    return rel.parts[0] if rel.parts and rel.parts[0] in LANGUAGES else None


def main() -> int:
    check = "--check" in sys.argv[1:]
    partials = load_partials()
    changed = []
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in SKIP_DIRS:
            continue
        lang = page_language(rel)
        if lang is None:
            continue
        content = path.read_text(encoding="utf-8")
        if not FOOTER_RE.search(content):
            continue  # redirect pages and the like have no footer
        prefix = "../" * (len(rel.parts) - 1)
        footer = partials[lang].replace("{{ROOT}}", prefix)
        new = FOOTER_RE.sub(lambda _m: footer, content, count=1)
        if new != content:
            changed.append(str(rel))
            if not check:
                path.write_text(new, encoding="utf-8")
    verb = "differ from" if check else "updated to"
    print(f"{len(changed)} page(s) {verb} the footer partials")
    for rel in changed:
        print(f"  {rel}")
    return 1 if check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
