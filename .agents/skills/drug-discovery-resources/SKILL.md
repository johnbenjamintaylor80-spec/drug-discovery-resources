---
name: drug-discovery-resources
description: Conventions, architecture, data schema, sync rules, safety guardrails, and CLI/deployment workflows for maintaining the Drug Discovery Resources website (Firebase Hosting, zero-build HTML/CSS/JS, JSON datasets, and Python 3 pipelines).
---
# Drug Discovery Resources Project Guide

Use this guide whenever maintaining, curating, or modifying the **Drug Discovery Resources** website (`https://drug-discovery-resources.web.app/`, Firebase project ID: `drug-discovery-resources`).

## 1. Tech Stack & Visual Design System
- **Architecture:** Zero-build static site — self-contained HTML files with inline CSS and vanilla JavaScript (no bundler, no npm frontend dependencies, no external JS/CSS frameworks), backed by JSON datasets and pure Python 3 standard-library CLI scripts.
- **Editorial Identity:** Personal, educational, non-affiliated resource for medicinal chemists and early-career drug discovery scientists. Preserve the non-affiliation disclaimer and footer notices across all pages.
- **Visual System:**
  - Header gradient: `linear-gradient(135deg, #0d3a54, #1a7a9a)`
  - Primary accent: `#0f4d6b`
  - Page background: `#f0f4f8` with white rounded cards
  - Typography: Georgia serif headings; system sans-serif body (`-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif`)
  - Responsive mobile breakpoint: `640px`
  - Brand assets: `ddr-logo.png`, `ddr-logo-og.png` (1200x630), `ddr-logo-square.png` (512x512), `favicon-32x32.png`, `apple-touch-icon.png`

## 2. Site Map & Key Files
- **Portal & Info Pages:** `index.html`, `about.html`, `contact.html`, `disclaimer.html`, `privacy.html`
- **Free Med Chem Webinars (Primary Focus):**
  - Viewer & in-browser curation UI: `medchem-webinars-viewer.html` (~1,540 lines, inline `<style>` & `<script>`)
  - Master dataset: `webinars.json`
  - Generated subscribable feeds: `webinars.ics` (iCalendar), `feed.xml` (RSS 2.0), `atom.xml` (Atom 1.0)
  - CLI & pipeline: `manage_webinars.py`, `pipeline/webinar_schema.py`, `pipeline/webinar_duplicate_checker.py`, `pipeline/feed_generator.py`, `pipeline/slack_notifier.py`
  - Sourcing prompts: `pipeline/prompts/gemini_webinars_weekly_sweep.md`, `claude_webinars_weekly_sweep.md`, `single_webinar_extractor.md`
- **Other Modules:**
  - Conferences: `conferences.html`, `conferences.json`, `conferences.ics`, `manage_conferences.py`, `pipeline/conference_*.py`
  - Industrial Placements (2027/28): `placements.html`, `curate.html`, `placements.json`, `manage_placements.py`, `.github/workflows/daily_placements_scraper.yml`
  - UK Employers Map: `employers-map.html`, `data.json`
- **Docs, Backups, Tests & Deploy:** `PROMPTS_AND_AUTOMATION_GUIDE.md`, `backups/` (rolling timestamped JSON safety backups; ignored in `firebase.json`), `tests/` (`python -m unittest discover tests`), `deploy_to_firebase.bat`, `login_firebase.bat`, `firebase.json`, `.firebaserc`.
- **Firebase Hosting (`firebase.json`):** serves `.` as public root, `cleanUrls: true`, strict `no-cache, no-store, must-revalidate` on HTML/JSON/ICS/XML, 24h cache on images; rewrites `/feed` & `/rss` -> `/feed.xml`, `/atom` -> `/atom.xml`, `/calendar` -> `/webinars.ics`, `/conferences-calendar` -> `/conferences.ics`.

## 3. `medchem-webinars-viewer.html` Architecture & Sync Rule
- **Data Loading (`loadData()`):** Over `http:`/`https:`, always fetches `webinars.json?t=<timestamp>` with `{ cache: "no-store" }`; falls back to `localStorage` (`ddr_curated_webinars_v1`) only offline or via `file://`. Auto-refreshes on `pageshow` and `visibilitychange` (>10 min hidden).
- **Views & State:** Segmented switcher `upcoming` (`!w.date || w.date >= today`), `past` (`w.date < today`), `all`; live search (`title`, `organiser`, `speakers`, `summary`); collapsible top-14 topic tag bar (`TAG_COLORS`); chronological sort (`asc`/`desc`); client-side hide persisted in `localStorage` (`medchem-viewer-deleted-v1`, keyed via `idFor(w)`) with `Restore`.
- **In-Browser Curation Modal:** Import Batch JSON/Text, Add Single Webinar, Review Queue; offline/`file://` manual file picker when `DATA.length === 0`; download warns if >50% of records would be lost.
- **Exports & Subscriptions:** Per-card `+ Google Cal` (upcoming only), `Register` / `Event Info`; action bar `.ics` (`Europe/London` TZID, RFC 5545 folded lines), Google Calendar `.csv`, `Export PDF` (`window.print()`), filtered JSON; Subscribe modal (`webinars.ics`, Slack `/feed subscribe https://drug-discovery-resources.web.app/feed.xml`, RSS/Atom).
- **CRITICAL SYNC RULE:** Whenever modifying tag taxonomy, URL normalization, or deduplication logic, keep `medchem-webinars-viewer.html` (`TAG_COLORS`, `normalizeUrlClient`, `checkDuplicateClient`) in sync with `pipeline/webinar_schema.py` (`VALID_TAGS`, `TAG_SYNONYMS`) and `pipeline/webinar_duplicate_checker.py`:
  1. Exact canonicalized URL (strip `utm_*`, `ref`, `source`, `trk`, `fbclid`, `gclid`, `mc_cid`, `mc_eid`, trailing slash), except recurring series sharing a link with different dates and dissimilar titles are allowed.
  2. Exact title (case-insensitive).
  3. Fuzzy title (Jaccard >= 0.65 on stopword-filtered tokens, or subset match for >=3 tokens) when dates match or are missing.
  4. Same date + overlapping organiser name + >=2 shared significant title tokens.

## 4. `webinars.json` Schema & Editorial Standards
Top-level JSON: `{ "generated": "YYYY-MM-DD", "webinars": [ ... ] }`.
Each webinar object:
- `title` (required string): Exact webinar title.
- `organiser` (required string): Primary society/platform/organiser (e.g., `RSC`, `ACS MEDI`, `Drug Hunter`, `ELRIG`, `EFMC`, `Schrödinger`, `DDW`, `Scientific Update`, `Dana-Farber`).
- `speakers` (string): Speaker name(s) & affiliation, or `"TBC"`.
- `date` (required string): Strict ISO `YYYY-MM-DD`.
- `timeLocal` (string): 24-hour London local time (`Europe/London`), e.g. `"15:00"`, `"15:00–16:30"` (en-dash `–`), or `"TBC"`.
- `summary` (string): 1–3 sentence scientific summary.
- `url` (required string): Direct event/registration page URL (no generic org homepages; tracking params stripped).
- `tags` (string[], 1–4 canonical tags): Must come strictly from `VALID_TAGS` in `pipeline/webinar_schema.py`:
  `Medicinal Chemistry`, `Computational Chemistry`, `DMPK`, `ADMET`, `Drug Discovery`, `Organic Chemistry`, `NMR`, `Biology`, `Biochemistry`, `Biophysics`, `Protein Science`, `Machine Learning`, `ADC`, `Oncology`, `Neuroscience`, `Peptides`, `Drug Design`, `Conformational Analysis`, `Careers`, `Wellbeing`, `EDI`, `Sci Comm`, `Leadership`, `Protein Degradation`, `Chemical Biology`, `AMR`, `Process Chemistry`.
- `status` (optional string): `"upcoming"` or `"past"`.

**Editorial Rules:**
- Free-to-attend webinars only (no paid delegate tickets; no pure commercial product demos without scientific case-study content).
- **Never delete past webinars** unless explicitly asked — they populate the Archive tab.

## 5. CLI Commands, Safety Guardrails & Deployment
Always prefer `manage_webinars.py` over manual edits to `webinars.json`:
- `python manage_webinars.py stats`
- `python manage_webinars.py ingest --file <path>` (or `--text "<json>"`)
- `python manage_webinars.py check-duplicates`
- `python manage_webinars.py deprecate-past` (`--dry-run` supported; never pass `--remove` unless asked)
- `python manage_webinars.py build-feeds`
- `python manage_webinars.py backup` / `validate-integrity` / `rollback --list` / `rollback --latest`
- `python -m unittest discover tests` (run after any Python pipeline change)

**Data-Loss Safety Guardrails (NEVER bypass unless explicitly instructed):**
1. Always create a backup (`python manage_webinars.py backup`) before modifying `webinars.json`.
2. `save_dataset()` automatically aborts if the dataset shrinks by >50%.
3. `validate-integrity` blocks deployment if `webinars.json` has <20 total webinars, 0 upcoming webinars, or drops >30% vs the latest backup in `backups/`.
4. Whenever `webinars.json` changes, always run `python manage_webinars.py validate-integrity` and `python manage_webinars.py build-feeds` so `webinars.ics`, `feed.xml`, and `atom.xml` stay in sync.
5. **Deployment (only when explicitly requested):** follow `deploy_to_firebase.bat` — backup -> `validate-integrity` (webinars & conferences) -> `build-feeds` (both) -> `npx --yes firebase-tools deploy --only hosting` -> `python manage_webinars.py notify-slack --if-configured`.
