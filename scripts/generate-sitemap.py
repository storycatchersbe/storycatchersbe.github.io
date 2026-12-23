#!/usr/bin/env python3
"""Generate sitemap.xml for storycatchers.be from static HTML files.

<lastmod> is the day the page's own content last changed. The script keeps a
fingerprint of each page's title, text, links and media in
scripts/page-dates.json. When the fingerprint differs from the stored one, the
page gets today's date. Changes to the menu, footer, cookie banner or meta tags
do not count. Commit page-dates.json together with the pages you edit.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import datetime
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://storycatchers.be"
SITEMAP_PATH = ROOT / "sitemap.xml"
PAGE_DATES_PATH = ROOT / "scripts" / "page-dates.json"

NOINDEX_PATTERN = re.compile(
    r'<meta\s+name=[\'"]robots[\'"]\s+content=[\'"][^"\']*noindex',
    re.IGNORECASE,
)
HREFLANG_PATTERN = re.compile(
    r'<link\s+rel="alternate"\s+hreflang="([^"]+)"\s+href="([^"]+)"\s*/?>',
    re.IGNORECASE,
)
REDIRECT_PATTERN = re.compile(
    r'<meta\s+http-equiv=["\']refresh["\']',
    re.IGNORECASE,
)
CANONICAL_PATTERN = re.compile(
    r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']',
    re.IGNORECASE,
)


def page_url(html_path: Path) -> str | None:
    rel = html_path.relative_to(ROOT)
    parts = rel.parts

    if parts == ("index.html",):
        return f"{SITE}/nl/"

    if parts[0] in {"assets", "scripts", ".github", ".cursor"}:
        return None

    if parts[-1] != "index.html":
        return None

    if parts[0] == "404.html" or "404.html" in parts:
        return None

    url_path = "/" + "/".join(parts[:-1])
    if not url_path.endswith("/"):
        url_path += "/"
    return f"{SITE}{url_path}"


def content_fingerprint(content: str) -> str:
    """Hash of what a visitor sees on this page, without the shared chrome."""
    title = re.search(r"<title>(.*?)</title>", content, re.DOTALL)
    start = content.find("<main")
    end = content.rfind("</main>")
    body = content[start:end] if start != -1 and end > start else content
    body = re.sub(r"<nav\b.*?</nav>|<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->", " ", body, flags=re.DOTALL)
    # Links and media count too; "../" depth and cache-busting queries do not.
    refs = [
        re.sub(r"^(?:\.\./)+|\?v=\d+$", "", ref)
        for ref in re.findall(r'\b(?:href|src|data-pd-webforms)="([^"]*)"', body)
    ]
    text = html.unescape(re.sub(r"<[^>]+>", " ", body))
    parts = [html.unescape(title.group(1)) if title else "", text, " ".join(refs)]
    normalized = " ".join(" ".join(parts).split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def load_page_dates() -> dict[str, dict[str, str]]:
    if not PAGE_DATES_PATH.exists():
        return {}
    return json.loads(PAGE_DATES_PATH.read_text(encoding="utf-8"))


def normalize_loc(url: str) -> str:
    return url if url.endswith("/") else f"{url}/"


def is_redirect_stub(content: str, loc: str) -> bool:
    if REDIRECT_PATTERN.search(content):
        return True
    canonical_match = CANONICAL_PATTERN.search(content)
    if not canonical_match:
        return False
    return normalize_loc(canonical_match.group(1)) != normalize_loc(loc)


def extract_hreflang(content: str, page_url_value: str) -> list[tuple[str, str]]:
    alternates: list[tuple[str, str]] = []
    for hreflang, href in HREFLANG_PATTERN.findall(content):
        if href.startswith("http"):
            alternates.append((hreflang, href))
            continue
        # Skip unresolved relative hrefs — should be absolute after optimize script
        if href.startswith("../") or href.startswith("./"):
            continue
        alternates.append((hreflang, href if href.startswith("http") else f"{SITE}{href}"))
    return alternates


def build_sitemap(entries: list[dict]) -> str:
    urlset = Element(
        "urlset",
        xmlns="http://www.sitemaps.org/schemas/sitemap/0.9",
    )
    urlset.set("xmlns:xhtml", "http://www.w3.org/1999/xhtml")

    for entry in sorted(entries, key=lambda item: item["loc"]):
        url_el = SubElement(urlset, "url")
        SubElement(url_el, "loc").text = entry["loc"]
        if entry.get("lastmod"):
            SubElement(url_el, "lastmod").text = entry["lastmod"]
        for hreflang, href in entry.get("alternates", []):
            link_el = SubElement(
                url_el,
                "{http://www.w3.org/1999/xhtml}link",
            )
            link_el.set("rel", "alternate")
            link_el.set("hreflang", hreflang)
            link_el.set("href", href)

    xml_bytes = tostring(urlset, encoding="utf-8", xml_declaration=True)
    return xml_bytes.decode("utf-8")


def main() -> None:
    entries: list[dict] = []
    seen: set[str] = set()
    known = load_page_dates()
    page_dates: dict[str, dict[str, str]] = {}
    today = datetime.now(ZoneInfo("Europe/Brussels")).strftime("%Y-%m-%d")
    updated = 0

    for html_path in sorted(ROOT.rglob("index.html")):
        rel = html_path.relative_to(ROOT).as_posix()
        if rel == "index.html":
            continue

        content = html_path.read_text(encoding="utf-8")
        if NOINDEX_PATTERN.search(content):
            continue

        loc = page_url(html_path)
        if not loc or loc in seen:
            continue
        if is_redirect_stub(content, loc):
            continue
        seen.add(loc)

        fingerprint = content_fingerprint(content)
        page_dates[rel] = known.get(rel, {})
        if page_dates[rel].get("hash") != fingerprint:
            page_dates[rel] = {"date": today, "hash": fingerprint}
            updated += 1

        entries.append(
            {
                "loc": loc,
                "lastmod": page_dates[rel]["date"],
                "alternates": extract_hreflang(content, loc),
            }
        )

    sitemap_xml = build_sitemap(entries)
    SITEMAP_PATH.write_text(sitemap_xml, encoding="utf-8")
    PAGE_DATES_PATH.write_text(
        json.dumps(page_dates, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"{updated} page(s) with changed content dated {today}.")
    print(f"Generated {SITEMAP_PATH.relative_to(ROOT)} with {len(entries)} URL(s).")


if __name__ == "__main__":
    main()
