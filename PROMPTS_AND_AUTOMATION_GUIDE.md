# Drug Discovery Resources: Automation & Prompts Guide

This guide details the semi-automated workflows available to keep both the **Free Med Chem Webinars** and **Chemistry Industrial Placements (2027/28)** apps regularly updated using your **Gemini Pro** and **Claude Pro** subscriptions, as well as CLI and in-browser curation tools.

---

# SECTION A: Free Drug Discovery & Med Chem Webinars Pipeline

A 2-part semi-automated pipeline to discover, de-duplicate, curate, and publish free webinars, virtual symposia, and flash talks.

## 🚀 Part 1: Sourcing & Extraction Prompts

### Option 0 (Recommended): Automated Weekly Sweep via Antigravity (`weekly-webinars-search`)
- **Schedule:** Runs automatically every **Friday at 07:00 UK time (`Europe/London`)** (`CRON_TZ=Europe/London 0 7 * * 5`).
- **Prompt & Setup:** [pipeline/prompts/antigravity_webinars_weekly_sweep.md](pipeline/prompts/antigravity_webinars_weekly_sweep.md)
- **Living Pass A Source Registry:** [pipeline/webinar_sources.json](pipeline/webinar_sources.json) + [pipeline/webinar_sources.py](pipeline/webinar_sources.py) — includes all original core societies/series plus every historically fertile organiser and website from `webinars.json`, and **automatically promotes any newly uploaded organiser or non-generic domain** from live `webinars.json` into Pass A on every run.
- **Workflow:** Calls `python3 manage_webinars.py search-context --live` (lossless live dedupe + auto-growing Pass A + TBC enrichment list), runs the 4-pass web & Gmail sweep, validates candidates via `python3 manage_webinars.py check-candidates --live --check-urls`, and delivers a **review-first ready-to-paste JSON array** for the website's **"⚡ Ingest & Curate"** workbench without modifying `webinars.json` automatically.

### Option 1: Manual Weekly Sweep via Gemini Pro (Google Search Grounding)
1. Open [Gemini](https://gemini.google.com/) with your Pro / Advanced subscription.
2. Open [pipeline/prompts/gemini_webinars_weekly_sweep.md](pipeline/prompts/gemini_webinars_weekly_sweep.md) and copy the prompt text.
3. Paste it into Gemini and run.
4. Copy the resulting JSON array.
5. **Safest & Recommended (CLI Ingest)**: Save the JSON snippet or ingest directly via command line:
   ```bash
   python manage_webinars.py ingest --text "[paste JSON here]"
   ```
   *This automatically creates a safety backup, merges candidates with existing events, prevents duplicates, auto-promotes new sources into Pass A, and sorts chronologically.*
6. **Alternative (In-Browser Curation)**: In your web app (`medchem-webinars-viewer.html`), click **"⚡ Ingest & Curate"** at the top right, paste into **"Import JSON / Paste Block"**, and click **"Inspect & De-duplicate"**.
   *(Note: If opening the HTML file directly via `file://`, verify that your live database is loaded or click "📂 Load Existing webinars.json" first to avoid curating against an empty dataset).*

### Option 2: Manual Weekly Sweep via Claude Pro (Claude with Web Search)
1. Open [Claude.ai](https://claude.ai/) with your Pro subscription.
2. Ensure **Web Search** is active.
3. Copy the prompt from [pipeline/prompts/claude_webinars_weekly_sweep.md](pipeline/prompts/claude_webinars_weekly_sweep.md).
4. Run the prompt and copy the resulting JSON array.
5. Ingest via the in-browser **"⚡ Ingest & Curate"** modal or CLI:
   ```bash
   python manage_webinars.py ingest --text "[paste JSON here]"
   ```

### Option 3: Convert a Single Webpage URL or Newsletter Text
When you receive an email newsletter (e.g. from RSC, ACS, DDW, Drug Hunter) or find an event registration page:
1. Copy the prompt from [pipeline/prompts/single_webinar_extractor.md](pipeline/prompts/single_webinar_extractor.md).
2. Paste into Gemini or Claude along with the URL or copied email snippet.
3. Copy the outputted JSON object and paste it into the **"⚡ Ingest & Curate"** modal.

---

## 🛠️ Part 2: In-Browser Curation, De-Duplication & Viewer

### In-Browser Curation Workbench
Open `medchem-webinars-viewer.html` and click **"⚡ Ingest & Curate"**:
- **Automatic De-Duplication**: The engine compares incoming candidates against live data by:
  - Exact URL (canonicalized, stripping tracking/UTM parameters).
  - Fuzzy Title similarity (token overlap / Jaccard similarity ignoring filler words).
  - Organiser + Date overlap.
- **Categorization**:
  - 🟢 **New Webinars**: Clean entries ready for one-click approval.
  - 🟡 **Potential Duplicates / Updates**: Highlights differences against the existing record (e.g., confirmed speaker or start time).
  - 🔴 **Exact Duplicates**: Flagged and filtered.
- **In-Place Editing**: Tweak title, organiser, speaker, date, time (London local), summary, tags, and registration URL.
- **Save & Commit**: Click **"💾 Download updated webinars.json"** to overwrite the file in your project folder, or rely on browser `localStorage` for persistent instant preview.

### Past Event Deprecation
- Events whose date has passed (`date < today`) are automatically marked as deprecated/past.
- The viewer offers quick view toggles: **Upcoming Webinars (Active)** [Default], **Past Archive (Completed)**, and **All Webinars**.

### Export Capabilities
- **📄 Export to PDF**: Formatted clean multi-page print stylesheet preserving date badges and registration links.
- **📅 Export to .ICS**: RFC 5545 compliant calendar file supporting Europe/London timezone.
- **🗓️ Google Calendar CSV**: Standard Google Calendar CSV import format.
- **+ Google Cal (1-Click)**: Individual link on every webinar card for instant addition to your personal Google Calendar.

### Webinars CLI Quick Reference
```bash
# View webinar statistics (upcoming vs past, top organisers, tags)
python manage_webinars.py stats

# Print lossless upcoming list, TBC enrichments, DST guidance, and auto-growing Pass A sources
python manage_webinars.py search-context --live
python manage_webinars.py search-context --live --sync-sources

# Validate & deduplicate candidate sweep JSON against live webinars.json (without modifying webinars.json)
python manage_webinars.py check-candidates --file sweep_candidates.json --live --check-urls --json-out clean_new.json

# Audit database for duplicate entries
python manage_webinars.py check-duplicates

# Auto-deprecate past events in webinars.json
python manage_webinars.py deprecate-past

# Ingest new webinars from a JSON file
python manage_webinars.py ingest --file path/to/webinars.json

# Export upcoming events to Google Calendar CSV
python manage_webinars.py export-gcal --output webinars_gcal.csv

# Preview Slack notification for newly added webinars (Dry Run)
python manage_webinars.py notify-slack --dry-run

# Test Slack webhook connection
python manage_webinars.py notify-slack --test

# Broadcast new webinars to Slack
python manage_webinars.py notify-slack

# Mark all current webinars as already notified (to only notify future additions)
python manage_webinars.py notify-slack --mark-all-read

# Build calendar (.ics) and RSS (feed.xml) for zero-permission subscriptions
python manage_webinars.py build-feeds

# Create an immediate safety backup of webinars.json
python manage_webinars.py backup

# Verify dataset integrity and prevent accidental truncation
python manage_webinars.py validate-integrity

# View available backups
python manage_webinars.py rollback --list

# Restore the latest backup
python manage_webinars.py rollback --latest

# Generate an Outlook email draft digest (.eml) for opted-in colleagues
python manage_webinars.py email-digest
python manage_webinars.py email-digest --all --to "chem-team@company.com"
```

### 🔔 Zero-Permission Opt-In Methods for Colleagues (No IT Approval Needed)
If enterprise restrictions make registering a Slackbot difficult, use these zero-friction opt-in methods:

1. **📅 Subscribable Outlook / Google Calendar Feed (`webinars.ics`)**:
   - Colleagues open Outlook Calendar &rarr; Click **Add Calendar** &rarr; Select **Subscribe from web** (or *From Internet*) &rarr; Paste:
     `https://drug-discovery-resources.web.app/webinars.ics`
   - All upcoming webinars sync directly to their work calendar, popping up native reminders before each talk starts.
   - Updates are 100% automatic whenever you run `deploy_to_firebase.bat`.

2. **💬 Slack Native `/feed` Command (Zero Bot Approval)**:
   - Slack has a built-in RSS reader app (`/feed`) that is enabled by default in almost all workspaces.
   - Any colleague can type this command in any Slack channel or DM:
     `/feed subscribe https://drug-discovery-resources.web.app/feed.xml`
   - Slack automatically posts newly published webinars as they appear.

3. **📧 Email to Slack Channel**:
   - In Slack, click the channel name &rarr; **Integrations** &rarr; **Send emails to this channel**.
   - Copy the channel's email address. Any email sent to this address (or via `email-digest`) appears directly in the channel without any bot permissions!

4. **✉️ Colleague Email Digest (`.eml` generator)**:
   - Run `python manage_webinars.py email-digest`.
   - Double-click the generated `latest_webinars_digest.eml` file to instantly open a pre-formatted HTML email draft in Microsoft Outlook ready to review and send to colleagues who asked for updates.

### 💬 Slack Incoming Webhook (If Slack App Approved)
If you do obtain Slack app permissions:
1. Create an Incoming Webhook at `https://api.slack.com/apps`.
2. Copy `.slack_config.example.json` to `.slack_config.json` with your webhook URL.
3. Test your webhook: `python manage_webinars.py notify-slack --test`.
4. Run `python manage_webinars.py notify-slack --mark-all-read` once to establish baseline.
5. Deploying via `deploy_to_firebase.bat` will automatically announce new webinars to Slack!


---

# SECTION B: Chemistry Industrial Placements (2027/28) Pipeline

## 🚀 Placement Daily Search via Gemini Pro / Claude Pro
- **Gemini Pro Prompt**: [pipeline/prompts/gemini_pro_daily_search.md](file:///c:/Users/johnb/OneDrive/Documents/Drug%20Discovery%20Resources/pipeline/prompts/gemini_pro_daily_search.md)
- **Claude Pro Prompt**: [pipeline/prompts/claude_pro_daily_search.md](file:///c:/Users/johnb/OneDrive/Documents/Drug%20Discovery%20Resources/pipeline/prompts/claude_pro_daily_search.md)
- **Single Job Extractor Prompt**: [pipeline/prompts/single_url_extractor.md](file:///c:/Users/johnb/OneDrive/Documents/Drug%20Discovery%20Resources/pipeline/prompts/single_url_extractor.md)
- **Curation Workbench**: Open `curate.html` to review staging queue, verify closing dates, and approve roles to `placements.json`.

## 🛠️ Placements CLI Quick Reference
```bash
# Check placements statistics
python manage_placements.py stats

# Audit database for duplicate entries
python manage_placements.py check-duplicates

# Auto-deprecate roles whose closing date has passed
python manage_placements.py update-status

# Run search scanner across web and employer databases
python manage_placements.py scan
```

---

# SECTION C: Drug Discovery & Med Chem Conferences Calendar Pipeline

A monthly automated and CLI/in-browser pipeline to maintain `conferences.json` and `conferences.html` (prioritising UK & Ireland conferences alongside high-impact European and flagship US/RoW events).

## 🚀 Part 1: Monthly Automated Search (First Monday at 07:00 UK Time)
1. **Scheduled Antigravity Automation (`monthly-conferences-search`)**:
   - Runs automatically at **07:00 UK time (`Europe/London`) on the first Monday of each month** (`CRON_TZ=Europe/London 0 7 1-7 * 1`).
   - Searches major societies (RSC, SCI, EFMC, ACS, GDCh, SCT, SMR, DMDG, ICI, NCI), standalone not-for-profits (ELRIG, UKQSAR, SLAS, GRC, ARUK, IACR), and high-impact commercial/company organisers (Scientific Update, CHI, Enamine, IQVIA).
   - Automatically ingests the new JSON via `python manage_conferences.py ingest`, archives past conferences (`python manage_conferences.py deprecate-past`), and rebuilds `conferences.ics` (`python manage_conferences.py build-feeds`).
2. **Manual Prompt Option (Gemini Pro / Claude Pro)**:
   - Copy the prompt in [pipeline/prompts/gemini_conferences_monthly_sweep.md](file:///c:/Users/johnb/OneDrive/Documents/Drug%20Discovery%20Resources/pipeline/prompts/gemini_conferences_monthly_sweep.md).
   - Paste the resulting JSON into the **"⚡ Ingest & Curate"** modal in `conferences.html` or ingest via CLI:
     ```bash
     python manage_conferences.py ingest --file path/to/monthly_sweep.json
     ```

## 🛠️ Conferences CLI & In-Place Editing Quick Reference
```bash
# View conference statistics (upcoming vs archived, TBA Save-the-Dates, countries, cost buckets)
python manage_conferences.py stats

# Extract productive organisers, archived recurring series, and TBA entries to guide monthly searches
python manage_conferences.py search-context

# Audit all conference URLs to ensure no generic organisation homepages or broken links
python manage_conferences.py check-urls

# Quickly edit any field of a conference in conferences.json via CLI
python manage_conferences.py edit --title "Cambridge MedChem" --field cost --value "£680 (Member) / £850 (Non-member)"

# Start a local live-edit server so clicking "✏️ Edit" on conferences.html auto-saves to conferences.json & conferences.ics
python manage_conferences.py serve

# Audit database for duplicate entries
python manage_conferences.py check-duplicates

# Auto-archive past conferences (where endDate < today)
python manage_conferences.py deprecate-past

# Ingest new conferences from a JSON file (with duplicate & TBA enrichment)
python manage_conferences.py ingest --file path/to/monthly_conferences.json

# Build subscribable calendar feed (conferences.ics)
python manage_conferences.py build-feeds

# Export upcoming conferences to Google Calendar CSV
python manage_conferences.py export-gcal --output conferences_gcal.csv

# Validate dataset integrity before Firebase deployment
python manage_conferences.py validate-integrity
```
