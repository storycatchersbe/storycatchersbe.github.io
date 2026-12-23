#!/usr/bin/env python3
"""Optimize static HTML for search engines and AI crawlers."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://storycatchers.be"
DESCRIPTIONS_PATH = Path(__file__).with_name("seo-descriptions.json")
JOB_POSTINGS_PATH = Path(__file__).with_name("job-postings.json")
FR_URLS_PATH = Path(__file__).with_name("fr-urls.json")

LEGACY_META_BLOCK = re.compile(
    r"<!-- GENERAL META -->[\s\S]*?"
    r'<meta name="twitter:image" content="[^"]*" />\n',
)

ESSENTIAL_META = """\
<meta http-equiv="Content-Type" content="text/html; charset=UTF-8" />
<meta http-equiv="X-UA-Compatible" content="IE=edge" />
<meta name="msapplication-TileColor" content="#da532c" />
<meta name="theme-color" content="#ffffff" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
"""

SEO_META_PROPS = ("og:url", "og:image")

CONTACT_ORG_FIELDS = {
    "address": {
        "@type": "PostalAddress",
        "streetAddress": "Komiteitstraat 46-52",
        "addressLocality": "Merksem",
        "postalCode": "2170",
        "addressRegion": "Antwerpen",
        "addressCountry": "BE",
    },
    "telephone": "+3233699446",
    "email": "hallo@storycatchers.be",
}

# Per language: values for the WebSite node. NL is the master and is left as is.
WEBSITE_LOCALES = {
    "en": {
        "inLanguage": "en-US",
        "description": (
            "Digital studio productions and webinars for ambitious organizations."
        ),
    },
    "fr": {
        "inLanguage": "fr-BE",
        "description": (
            "Productions digitales en studio et webinaires pour les organisations ambitieuses."
        ),
    },
}
FR_HREFLANG = "fr-BE"
CAREERS_URL = f"{SITE}/nl/werken-bij-storycatchers/"
CAREERS_BREADCRUMB_NAME = "Werken bij Storycatchers"
JOB_LOCATION = {
    "@type": "Place",
    "address": CONTACT_ORG_FIELDS["address"],
}
ORGANIZATION_LOGO = (
    f"{SITE}/assets/images/uploads/2023/01/Storycatchers-Logo.png"
)

TITLE_SUFFIX = " | Storycatchers"

TITLE_OVERRIDES: dict[str, str] = {
    "index.html": "Digitale studioproducties voor ambitieuze organisaties",
}


def load_descriptions() -> dict[str, str]:
    if not DESCRIPTIONS_PATH.exists():
        return {}
    return json.loads(DESCRIPTIONS_PATH.read_text(encoding="utf-8"))


def load_job_postings() -> dict[str, dict[str, str]]:
    if not JOB_POSTINGS_PATH.exists():
        return {}
    return json.loads(JOB_POSTINGS_PATH.read_text(encoding="utf-8"))


def extract_meta_content(content: str, *, name: str | None = None, prop: str | None = None) -> str | None:
    if name:
        match = re.search(
            rf'<meta name="{re.escape(name)}" content="([^"]*)"',
            content,
        )
    elif prop:
        match = re.search(
            rf'<meta property="{re.escape(prop)}" content="([^"]*)"',
            content,
        )
    else:
        return None
    return html.unescape(match.group(1)).strip() if match else None


def extract_title_tag(content: str) -> str | None:
    match = re.search(r"<title>\s*(.*?)\s*</title>", content, re.DOTALL)
    if not match:
        return None
    return re.sub(r"\s+", " ", match.group(1)).strip()


def normalize_page_title(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw).strip()
    for prefix in ("Storycatchers - ", "Storycatchers – "):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :].strip()
    for suffix in (" - Storycatchers", " – Storycatchers", TITLE_SUFFIX):
        if cleaned.endswith(suffix):
            cleaned = cleaned[: -len(suffix)].strip()
    if not cleaned or cleaned == "Storycatchers":
        return ""
    return cleaned


def resolve_title(content: str, html_path: Path) -> str:
    rel = html_path.relative_to(ROOT).as_posix()
    if rel in TITLE_OVERRIDES:
        return f"{TITLE_OVERRIDES[rel]}{TITLE_SUFFIX}"

    for source in (
        extract_meta_content(content, prop="og:title"),
        extract_title_tag(content),
    ):
        if not source:
            continue
        page_title = normalize_page_title(source)
        if page_title:
            return f"{page_title}{TITLE_SUFFIX}"

    fallback = extract_title_tag(content) or "Storycatchers"
    page_title = normalize_page_title(fallback)
    return f"{page_title}{TITLE_SUFFIX}" if page_title else fallback


def set_title_tag(content: str, title: str) -> str:
    # Keep the existing indentation of the <title> line. The replacement used to
    # prepend four spaces on every run, so titles drifted further right each time.
    return re.sub(
        r"<title>\s*.*?\s*</title>",
        lambda _m: f"<title>{html.escape(title)}</title>",
        content,
        count=1,
        flags=re.DOTALL,
    )


def set_meta_content(
    content: str,
    value: str,
    *,
    name: str | None = None,
    prop: str | None = None,
) -> str:
    escaped = html.escape(value, quote=True)
    if name:
        pattern = rf'(<meta name="{re.escape(name)}" content=")[^"]*(")'
    elif prop:
        pattern = rf'(<meta property="{re.escape(prop)}" content=")[^"]*(")'
    else:
        return content

    if re.search(pattern, content):
        return re.sub(pattern, lambda m: f"{m.group(1)}{escaped}{m.group(2)}", content, count=1)

    if name == "description":
        insertion = f'\t<meta name="description" content="{escaped}" />\n'
        canonical = re.search(r"(\t<link rel=\"canonical\")", content)
        if canonical:
            return content[: canonical.start()] + insertion + content[canonical.start() :]
        robots = re.search(r"(<meta name='robots'[^>]*/>\n)", content)
        if robots:
            return content[: robots.end()] + insertion + content[robots.end() :]
    elif prop == "og:description":
        insertion = f'\t<meta property="og:description" content="{escaped}" />\n'
        og_title = re.search(r'(<meta property="og:title"[^>]*/>\n)', content)
        if og_title:
            return content[: og_title.end()] + insertion + content[og_title.end() :]
    elif name == "twitter:description":
        insertion = f'\t<meta name="twitter:description" content="{escaped}" />\n'
        twitter_title = re.search(r'(<meta name="twitter:title"[^>]*/>\n)', content)
        if twitter_title:
            return content[: twitter_title.end()] + insertion + content[twitter_title.end() :]
        twitter_card = re.search(r'(<meta name="twitter:card"[^>]*/>\n)', content)
        if twitter_card:
            return content[: twitter_card.end()] + insertion + content[twitter_card.end() :]

    return content


def sync_twitter_from_og(content: str) -> str:
    og_title = extract_meta_content(content, prop="og:title")
    og_description = extract_meta_content(content, prop="og:description")
    og_image = extract_meta_content(content, prop="og:image")

    if og_title:
        content = set_meta_content(content, og_title, name="twitter:title")
        if 'name="twitter:title"' not in content:
            content = re.sub(
                r'(<meta property="og:title" content="[^"]*" />)',
                rf'\1\n\t<meta name="twitter:title" content="{html.escape(og_title, quote=True)}" />',
                content,
                count=1,
            )

    meta_description = extract_meta_content(content, name="description")
    twitter_description = meta_description or og_description
    if twitter_description:
        content = set_meta_content(content, twitter_description, name="twitter:description")
        if 'name="twitter:description"' not in content:
            source = meta_description or og_description
            if source:
                content = re.sub(
                    r'(<meta property="og:description" content="[^"]*" />)',
                    rf'\1\n\t<meta name="twitter:description" content="{html.escape(source, quote=True)}" />',
                    content,
                    count=1,
                )

    if og_image and 'name="twitter:image"' not in content:
        content = re.sub(
            r'(<meta name="twitter:card"[^>]*/>)',
            rf'\1\n\t<meta name="twitter:image" content="{html.escape(og_image, quote=True)}" />',
            content,
            count=1,
        )

    return content


def normalize_titles(content: str, html_path: Path) -> str:
    title = resolve_title(content, html_path)
    content = set_title_tag(content, title)
    content = set_meta_content(content, title, prop="og:title")
    content = set_meta_content(content, title, name="twitter:title")
    if 'property="og:title"' not in content:
        canonical = re.search(r'(<link rel="canonical"[^>]*/>\n)', content)
        if canonical:
            tag = f'\t<meta property="og:title" content="{html.escape(title, quote=True)}" />\n'
            content = content[: canonical.end()] + tag + content[canonical.end() :]
    if 'name="twitter:title"' not in content and 'property="og:title"' in content:
        content = sync_twitter_from_og(content)
    return content


def apply_description(content: str, html_path: Path, descriptions: dict[str, str]) -> str:
    rel = html_path.relative_to(ROOT).as_posix()
    description = descriptions.get(rel)
    if not description:
        return content

    content = set_meta_content(content, description, name="description")
    content = set_meta_content(content, description, prop="og:description")
    content = set_meta_content(content, description, name="twitter:description")
    return content


def update_json_ld_metadata(content: str, title: str, description: str | None) -> str:
    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content

    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    for node in data.get("@graph", []):
        if node.get("@type") == "WebPage":
            node["name"] = title
            if description:
                node["description"] = description

    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]


def page_base_url(html_path: Path) -> str:
    rel_dir = html_path.parent.relative_to(ROOT)
    if str(rel_dir) == ".":
        return f"{SITE}/"
    return f"{SITE}/{rel_dir.as_posix()}/"


def to_absolute(url: str, base: str) -> str:
    if not url or url.startswith(("http://", "https://", "//")):
        return url
    resolved = urljoin(base, url)
    if url.endswith("/") and not resolved.endswith("/"):
        resolved += "/"
    return resolved


def fix_seo_urls(content: str, base: str) -> str:
    def replace_link_href(match: re.Match[str]) -> str:
        tag = match.group(0)
        href_match = re.search(r'href=(["\'])([^"\']+)\1', tag)
        if not href_match:
            return tag
        absolute = to_absolute(href_match.group(2), base)
        return tag[: href_match.start(2)] + absolute + tag[href_match.end(2) :]

    content = re.sub(
        r'<link rel="canonical"[^>]*/?>',
        replace_link_href,
        content,
    )
    content = re.sub(
        r'<link rel="alternate" hreflang="[^"]+"[^>]*/?>',
        replace_link_href,
        content,
    )

    for prop in SEO_META_PROPS:
        content = re.sub(
            rf'(<meta property="{re.escape(prop)}" content=")([^"]*)(")',
            lambda m, p=prop: m.group(1) + to_absolute(m.group(2), base) + m.group(3),
            content,
        )

    content = re.sub(
        r'(<meta name="twitter:image" content=")([^"]*)(")',
        lambda m: m.group(1) + to_absolute(m.group(2), base) + m.group(3),
        content,
    )

    return content


def fix_json_ld_urls(content: str) -> str:
    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content

    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    def fix_node(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if (
                    key in ("url", "contentUrl", "thumbnailUrl")
                    and isinstance(value, str)
                    and value.startswith("/")
                ):
                    node[key] = SITE + value
                else:
                    fix_node(value)
        elif isinstance(node, list):
            for item in node:
                fix_node(item)

    fix_node(data)
    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]


def page_language(html_path: Path, content: str) -> str:
    rel = html_path.relative_to(ROOT).as_posix()
    for lang in ("en", "fr"):
        if rel.startswith(f"{lang}/"):
            return lang
    match = re.search(r'<html[^>]*\slang=["\'](en|fr)(?:-[a-z]+)?["\']', content, re.IGNORECASE)
    return match.group(1).lower() if match else "nl"


def replace_json_ld_refs(node: object, replacements: dict[str, str]) -> None:
    if isinstance(node, dict):
        for key, value in list(node.items()):
            if isinstance(value, str) and value in replacements:
                node[key] = replacements[value]
            else:
                replace_json_ld_refs(value, replacements)
    elif isinstance(node, list):
        for item in node:
            replace_json_ld_refs(item, replacements)


def fix_vacancy_breadcrumbs(graph: list[dict]) -> None:
    for node in graph:
        if node.get("@type") != "BreadcrumbList":
            continue
        for item in node.get("itemListElement", []):
            if item.get("item") == f"{SITE}/nl/vacatures/":
                item["item"] = CAREERS_URL
                item["name"] = CAREERS_BREADCRUMB_NAME


def localize_json_ld(graph: list[dict], lang: str) -> None:
    locale = WEBSITE_LOCALES[lang]
    replacements = {
        f"{SITE}/nl/#website": f"{SITE}/{lang}/#website",
        f"{SITE}/nl/#organization": f"{SITE}/{lang}/#organization",
    }
    replace_json_ld_refs(graph, replacements)

    for node in graph:
        node_type = node.get("@type")
        if node_type == "WebSite":
            node["@id"] = f"{SITE}/{lang}/#website"
            node["url"] = f"{SITE}/{lang}/"
            node["description"] = locale["description"]
            node["inLanguage"] = locale["inLanguage"]
            if isinstance(node.get("publisher"), dict):
                node["publisher"]["@id"] = f"{SITE}/{lang}/#organization"
        elif node_type == "Organization":
            node["@id"] = f"{SITE}/{lang}/#organization"
            node["url"] = f"{SITE}/{lang}/"


def build_job_posting(page_url: str, job: dict[str, str], description: str | None) -> dict:
    job_id = f"{page_url}#jobposting"
    return {
        "@type": "JobPosting",
        "@id": job_id,
        "title": job["title"],
        "description": description or job["title"],
        "datePosted": job["datePosted"],
        "validThrough": job.get("validThrough"),
        "employmentType": job["employmentType"],
        "hiringOrganization": {
            "@type": "Organization",
            "name": "Storycatchers",
            "sameAs": f"{SITE}/nl/",
            "logo": ORGANIZATION_LOGO,
        },
        "jobLocation": JOB_LOCATION,
        "applicantLocationRequirements": {
            "@type": "Country",
            "name": "BE",
        },
        "directApply": True,
        "applicationContact": {
            "@type": "ContactPoint",
            "email": job["applicationContact"],
            "contactType": "recruiting",
        },
        "identifier": {
            "@type": "PropertyValue",
            "name": "Storycatchers",
            "value": job["identifier"],
        },
        "mainEntityOfPage": {"@id": page_url},
    }


def enhance_json_ld(
    content: str,
    html_path: Path,
    job_postings: dict[str, dict[str, str]],
) -> str:
    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content

    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    graph = data.get("@graph", [])
    if not graph:
        return content

    fix_vacancy_breadcrumbs(graph)
    lang = page_language(html_path, content)
    if lang in WEBSITE_LOCALES:
        localize_json_ld(graph, lang)

    rel = html_path.relative_to(ROOT).as_posix()
    job = job_postings.get(rel)
    if job:
        page_url = page_base_url(html_path).rstrip("/") + "/"
        description = extract_meta_content(content, name="description")
        graph[:] = [node for node in graph if node.get("@type") != "JobPosting"]
        job_posting = build_job_posting(page_url, job, description)
        graph.append(job_posting)
        for node in graph:
            if node.get("@type") == "WebPage":
                node["mainEntity"] = {"@id": job_posting["@id"]}

    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]


def enhance_organization(content: str, html_path: Path) -> str:
    """Add address/contact fields and a LocalBusiness type to the Organization
    node on every page (not just /contact/), so AI crawlers landing on any
    page can answer "where is this company / how do I reach them" questions.
    """
    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content

    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    graph = data.get("@graph", [])
    for node in graph:
        node_type = node.get("@type")
        is_organization = node_type == "Organization" or (
            isinstance(node_type, list) and "Organization" in node_type
        )
        if not is_organization:
            continue
        node["@type"] = ["Organization", "LocalBusiness"]
        for key, value in CONTACT_ORG_FIELDS.items():
            if key not in node:
                node[key] = value

    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]


COUNTRY_NAMES = {"nl": "Belgi\u00eb", "en": "Belgium", "fr": "Belgique"}
SERVICE_PAGE_PATTERN = re.compile(r"^(?:nl/aanbod|en/services|fr/services)/([^/]+)/index\.html$")


def enhance_service(content: str, html_path: Path) -> str:
    """Add a Service node to each individual service/offering page (nl/aanbod/*,
    en/services/*, fr/services/*), linked to the Organization as provider, so AI answer
    engines can identify "what services does this company offer" directly
    from structured data instead of inferring it from marketing copy.
    """
    rel = html_path.relative_to(ROOT).as_posix()
    if not SERVICE_PAGE_PATTERN.match(rel):
        return content

    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content

    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    graph = data.get("@graph", [])
    if not graph or any(node.get("@type") == "Service" for node in graph):
        return content

    webpage = next((node for node in graph if node.get("@type") == "WebPage"), None)

    def is_org(node: dict) -> bool:
        node_type = node.get("@type")
        return node_type == "Organization" or (
            isinstance(node_type, list) and "Organization" in node_type
        )

    organization = next((node for node in graph if is_org(node)), None)
    if not webpage or not organization or not organization.get("@id"):
        return content

    page_url = webpage.get("@id") or webpage.get("url")
    name = webpage.get("name") or ""
    if name.endswith(TITLE_SUFFIX):
        name = name[: -len(TITLE_SUFFIX)]
    if not page_url or not name:
        return content

    lang = page_language(html_path, content)
    service: dict = {
        "@type": "Service",
        "@id": f"{page_url}#service",
        "name": name,
        "serviceType": name,
        "provider": {"@id": organization["@id"]},
        "areaServed": {"@type": "Country", "name": COUNTRY_NAMES[lang]},
        "url": page_url,
    }
    description = webpage.get("description")
    if description:
        service["description"] = description
    if webpage.get("image"):
        service["image"] = webpage["image"]

    webpage["about"] = {"@id": service["@id"]}
    graph.append(service)

    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]


NL_SERVICE_SLUGS = {
    "educatieve-videoreeksen", "evenementen", "hybride-conferenties", "interviews",
    "live-streaming", "mobiele-studio", "presentaties", "studios", "talkshows", "videoreeksen",
    "virtuele-producties", "webinars",
}
EN_SERVICE_SLUGS = {
    "educational-video-series", "events", "hybrid-conferences", "interviews",
    "live-streaming", "mobile-studio", "presentations", "talkshows", "video-series",
    "virtual-production", "webinar-studios", "webinars",
}
FR_SERVICE_SLUGS = {
    "conferences-hybrides", "evenements", "interviews", "presentations",
    "productions-virtuelles", "series-video", "streaming-en-direct", "studio-mobile",
    "studios", "talk-shows", "videos-educatives", "webinaires",
}
# Per language: (path prefix of the service pages, their slugs, catalog name)
SERVICE_CATALOGS = {
    "nl": ("nl/aanbod", NL_SERVICE_SLUGS, "Diensten"),
    "en": ("en/services", EN_SERVICE_SLUGS, "Services"),
    "fr": ("fr/services", FR_SERVICE_SLUGS, "Services"),
}

CASE_PAGE_PATTERN = re.compile(r"^(nl/cases|en/cases|fr/realisations)/([^/]+)/index\.html$")
SOLUTION_PAGE_PATTERN = re.compile(r"^(?:nl/oplossingen|en/solutions|fr/solutions)/([^/]+)/index\.html$")
INLINE_SERVICE_LINK_PATTERN = re.compile(r"(?:nl/aanbod|en/services|fr/services)/([a-z0-9-]+)/")


def enhance_organization_offer_catalog(content: str, html_path: Path) -> str:
    """List every service page as an OfferCatalog item on the Organization
    node (site-wide, not just on the service pages themselves), so an AI
    answer engine can enumerate the full set of services Storycatchers
    offers from a single JSON-LD node, instead of piecing it together page
    by page.
    """
    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content

    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    graph = data.get("@graph", [])

    def is_org(node: dict) -> bool:
        node_type = node.get("@type")
        return node_type == "Organization" or (
            isinstance(node_type, list) and "Organization" in node_type
        )

    organization = next((node for node in graph if is_org(node)), None)
    if not organization:
        return content

    lang = page_language(html_path, content)
    prefix, slugs, catalog_name = SERVICE_CATALOGS[lang]
    organization["hasOfferCatalog"] = {
        "@type": "OfferCatalog",
        "name": catalog_name,
        "itemListElement": [
            {
                "@type": "Offer",
                "itemOffered": {"@id": f"{SITE}/{prefix}/{slug}/#service"},
            }
            for slug in sorted(slugs)
        ],
    }

    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]

def enhance_case_mentions(content: str, html_path: Path) -> str:
    """Link a case-study WebPage to the specific service(s) it showcases, when
    the case's own body text already links to that service page. Only acts on
    an explicit, existing in-content link -- never guesses a service from the
    case's title or client name.
    """
    rel = html_path.relative_to(ROOT).as_posix()
    if not CASE_PAGE_PATTERN.match(rel):
        return content
    if rel.endswith("cases/index.html") or "/cases-overview/" in rel:
        return content

    # Only the visible page body: the JSON-LD in <head> lists every service (the
    # OfferCatalog), so searching there would link every case to every service.
    body = content.split("<body", 1)[-1].split('<footer class="footer">', 1)[0]
    lang = page_language(html_path, content)
    prefix, valid_slugs, _ = SERVICE_CATALOGS[lang]

    seen: list[str] = []
    for slug in INLINE_SERVICE_LINK_PATTERN.findall(body):
        if slug in valid_slugs and slug not in seen:
            seen.append(slug)

    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content
    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    graph = data.get("@graph", [])
    webpage = next((node for node in graph if node.get("@type") == "WebPage"), None)
    if not webpage:
        return content

    if seen:
        webpage["mentions"] = [
            {"@id": f"{SITE}/{prefix}/{slug}/#service"} for slug in seen
        ]
    else:
        webpage.pop("mentions", None)

    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]


def enhance_solution_audience(content: str, html_path: Path) -> str:
    """Tag each audience-segmented solutions page (nl/oplossingen/*,
    en/solutions/*, fr/solutions/*) with an Audience node derived from its own title, so an
    AI answer engine can match "solutions for X" queries directly.
    """
    rel = html_path.relative_to(ROOT).as_posix()
    if not SOLUTION_PAGE_PATTERN.match(rel):
        return content

    match = re.search(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        content,
        re.DOTALL,
    )
    if not match:
        return content
    try:
        data = json.loads(match.group(2))
    except json.JSONDecodeError:
        return content

    graph = data.get("@graph", [])
    webpage = next((node for node in graph if node.get("@type") == "WebPage"), None)
    if not webpage or "audience" in webpage:
        return content

    name = webpage.get("name", "")
    if name.endswith(TITLE_SUFFIX):
        name = name[: -len(TITLE_SUFFIX)]
    audience_match = re.match(r"^(?:Oplossingen voor|Solutions for|Solutions pour(?: les)?)\s+(.+)$", name, re.IGNORECASE)
    if not audience_match:
        return content
    audience_type = audience_match.group(1).strip()
    audience_type = audience_type[:1].upper() + audience_type[1:]

    webpage["audience"] = {"@type": "Audience", "audienceType": audience_type}

    updated_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return content[: match.start(2)] + updated_json + content[match.end(2) :]


def load_live_french_urls() -> dict[str, str]:
    """Map NL page URL -> FR page URL, only for FR pages that exist and are not
    noindex. A draft page is therefore never announced to search engines.
    """
    if not FR_URLS_PATH.exists():
        return {}
    live = {}
    for nl_rel, fr_rel in json.loads(FR_URLS_PATH.read_text(encoding="utf-8")).items():
        fr_path = ROOT / fr_rel
        if not fr_path.exists():
            continue
        robots = extract_meta_robots(fr_path.read_text(encoding="utf-8"))
        if "noindex" not in robots:
            live[page_base_url(ROOT / nl_rel)] = page_base_url(fr_path)
    return live


def extract_meta_robots(content: str) -> str:
    match = re.search(r"""<meta\s+name=['"]robots['"]\s+content=['"]([^'"]*)""", content, re.IGNORECASE)
    return match.group(1).lower() if match else ""


def sync_french_hreflang(content: str, french_urls: dict[str, str]) -> str:
    """Add (or remove) the French alternate next to the existing hreflang links.
    The page's own hreflang="nl" link tells which translation group it is in,
    so this works for NL, EN and FR pages alike.
    """
    content = re.sub(
        rf'<link rel="alternate" hreflang="{FR_HREFLANG}"[^>]*>\n', "", content
    )
    nl_link = re.search(r'<link rel="alternate" hreflang="nl" href="([^"]+)"', content)
    french_url = french_urls.get(nl_link.group(1)) if nl_link else None
    if not french_url:
        return content
    tag = f'<link rel="alternate" hreflang="{FR_HREFLANG}" href="{french_url}" />\n'
    return re.sub(
        r'(<link rel="alternate" hreflang="x-default")',
        lambda m: tag + m.group(1),
        content,
        count=1,
    )


def optimize_html(
    content: str,
    html_path: Path,
    descriptions: dict[str, str],
    job_postings: dict[str, dict[str, str]],
    french_urls: dict[str, str],
) -> str:
    base = page_base_url(html_path)
    content = LEGACY_META_BLOCK.sub(ESSENTIAL_META, content)
    content = fix_seo_urls(content, base)
    content = sync_french_hreflang(content, french_urls)
    content = fix_json_ld_urls(content)
    content = normalize_titles(content, html_path)
    content = apply_description(content, html_path, descriptions)
    content = sync_twitter_from_og(content)

    title = resolve_title(content, html_path)
    description = extract_meta_content(content, name="description")
    content = update_json_ld_metadata(content, title, description)

    content = enhance_json_ld(content, html_path, job_postings)
    content = enhance_organization(content, html_path)
    content = enhance_service(content, html_path)
    content = enhance_organization_offer_catalog(content, html_path)
    content = enhance_case_mentions(content, html_path)
    content = enhance_solution_audience(content, html_path)
    return content


def main() -> None:
    descriptions = load_descriptions()
    job_postings = load_job_postings()
    french_urls = load_live_french_urls()
    changed = 0
    for path in sorted(ROOT.rglob("*.html")):
        original = path.read_text(encoding="utf-8")
        updated = optimize_html(original, path, descriptions, job_postings, french_urls)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed += 1
            print(f"updated: {path.relative_to(ROOT)}")

    print(f"\nDone. Updated {changed} file(s).")


if __name__ == "__main__":
    main()
