# Storycatchers website

Static, no-build marketing site for [Storycatchers](https://storycatchers.be) (video/webinar/event productions, Antwerp). Plain HTML/CSS/JS — no bundler, no framework, no `package.json`. Content was originally migrated off WordPress; some tooling still reflects that (see `scripts/cleanup-wordpress-references.py`).

## Structure

- `nl/` — Dutch pages (primary language), `en/` — English pages. Every NL page has a mirrored EN counterpart at an analogous (translated) path, e.g. `nl/aanbod/webinars/` ↔ `en/services/webinars/`. A French version (`fr/`) is planned and follows the same rule.
- **NL is the master.** Every change is made first in the NL page and carried over to the EN version (and the FR version, once it exists) in the same PR. A PR that changes only one language is not merged unless Hans explicitly allows it (e.g. a page that deliberately exists only in Dutch, like a campaign landing page or `nl/productie/`). **Exception:** job postings (`nl/werken-bij-storycatchers/`, `nl/vacature/`) exist only in Dutch and are not linked from the EN or FR navigation. Redirect stubs for old URLs need no counterpart.
- `index.html` at the root just redirects to `nl/`.
- `assets/` — css, js, fonts, images, video. No build step: edit these files directly.
- `nl/productie/` — internal production docs, deliberately excluded from indexing (`robots.txt` disallow, not linked in `llms.txt`). Don't link to it from public pages.
- `scripts/` — Python maintenance scripts, run manually and locally (no CI hook committed here):
  - `optimize-seo-for-ai.py` — the SEO/AEO pipeline. Normalizes `<title>`, meta description, OG/Twitter tags, canonical/hreflang URLs, and JSON-LD (`WebPage`, `Organization`, `BreadcrumbList`, `JobPosting`, etc.) across every `*.html` file. Descriptions come from `seo-descriptions.json` (keyed by page path); job postings from `job-postings.json`. **Run this after adding or editing any page** so meta/structured data stay consistent — it's idempotent.
  - `generate-sitemap.py` — regenerates `sitemap.xml` from the HTML tree (skips `noindex` and redirect pages, follows hreflang links). `<lastmod>` is the day the page's own content last changed, tracked by fingerprint in `scripts/page-dates.json` (menu, footer and meta changes do not count). **Run after every content edit** and commit `page-dates.json` and `sitemap.xml` along with the page; never edit the dates by hand.
  - `sync-footer.py` — writes the shared footer from `scripts/partials/footer-nl.html` / `footer-en.html` into every page (`{{ROOT}}` = relative path to the site root). **Edit the partial, never a page's footer.** `--check` only reports pages that differ. Also runs in the deploy workflow.
  - `sync-csp.py` — writes the Content Security Policy into every page as a `<meta>` tag (GitHub Pages cannot send headers). **A new external service (Tag Manager tag, embed, form) only loads after its domain is added to `POLICY` in this script.** Run it after adding a page. Also runs in the deploy workflow.
  - `generate-video-posters.py`, `cleanup-wordpress-references.py` — one-off/occasional maintenance, not part of the regular edit loop.

## Local preview

```bash
./serve.command
```
or `python3 -m http.server 8811`, then open `http://localhost:8811/nl/`.

## AI/SEO discoverability

`robots.txt` allows all crawlers (wildcard `Allow: /`, so this already covers ClaudeBot/GPTBot/etc.) except `/nl/productie/`. `llms.txt` is a hand-curated index of key pages for LLM answer engines — update it when major sections are added/renamed, but it isn't meant to be exhaustive (`sitemap.xml` is exhaustive; `generate-sitemap.py` regenerates it). Every page carries `Organization`/`LocalBusiness` JSON-LD with address/contact info (not just `/contact/`), so keep `CONTACT_ORG_FIELDS` in `optimize-seo-for-ai.py` as the single source of truth for that data rather than hand-editing JSON-LD in individual pages.

## Editing pages

Pages are hand-authored HTML, not templated. The footer is the exception: it comes from `scripts/partials/` via `sync-footer.py`. Other shared chrome (nav, cookie banner) still has to be repeated across every page, in every language folder. After content edits: re-run `optimize-seo-for-ai.py`, then `generate-sitemap.py`.

## Git & deploy

Remote: `https://github.com/storycatchersbe/storycatchersbe.github.io.git`. Work on a feature branch, push, PR into `main`. Merging to `main` deploys automatically to GitHub Pages (custom domain via `CNAME`). See [README.md](README.md) for the full workflow.
