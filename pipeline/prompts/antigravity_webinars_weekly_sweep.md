# Automated Weekly Med Chem Webinars Sweep (Antigravity Scheduled Automation)

Configure this as a recurring Antigravity Scheduled Automation backed by the `johnbenjamintaylor80-spec/drug-discovery-resources` repository:

- **Automation Name:** `weekly-webinars-search`
- **Schedule:** Every Friday at **07:00 UK time (`Europe/London`)** — `CRON_TZ=Europe/London 0 7 * * 5`
- **Mode:** Review-first JSON only (never modifies `webinars.json` automatically; outputs ready-to-paste JSON for the **"⚡ Ingest & Curate"** workbench on `https://drug-discovery-resources.web.app/medchem-webinars-viewer`).
- **Recommended Plugins:** GitHub (repo access) + Gmail (for Pass D; gracefully skipped if not connected).
- **Auto-Growing Pass A:** Powered dynamically by `python3 manage_webinars.py search-context --live`, which combines [pipeline/webinar_sources.json](../webinar_sources.json) with every organiser and non-generic domain present in the live `webinars.json`. Any future webinar uploaded via the browser or CLI automatically promotes its source into Pass A on the very next Friday sweep.

---

## Prompt (Copy & Paste into Antigravity Automation)

```text
You are running a recurring weekly webinar sweep for medicinal chemistry and drug discovery. Treat every run as fully self-contained: you have no memory of past runs. "Today" is whatever date this session reports.

GOAL
Find upcoming webinars (from today through +4 months, plus flagship recurring series announced further out) that are NOT already in my curated live dataset, validate and deduplicate them with the repository's Python pipeline, and return ONLY the verified new items as ready-to-paste JSON for the site's "Ingest & Curate" workbench. Never resend anything already on the site, and DO NOT modify webinars.json or commit changes automatically.

STEP 1 - LOAD LIVE DATASET & AUTO-GROWING PASS A CONTEXT (LOSSLESS)
Run inside the repository directory:
  python3 manage_webinars.py search-context --live

This fetches https://drug-discovery-resources.web.app/webinars.json losslessly (falling back to local webinars.json only if offline) and prints:
1. Every existing upcoming webinar (date | title | organiser | url) — do not duplicate these.
2. Existing upcoming webinars with TBC speakers or TBC timeLocal — check these for confirmed updates.
3. Current London timezone guidance (GMT vs BST, plus any active US-UK DST mismatch warning).
4. The full Pass A high-priority source list: all curated societies, seminar series, platforms, and historically fertile hosts PLUS any newly uploaded organisers/websites auto-promoted from live webinars.json.
5. Pass B, Pass C, and the 27 canonical tags.

STEP 2 - RUN THE FOUR-PASS SWEEP (in parallel where independent)
Inclusion & verification rules for ALL passes:
- Genuinely live/virtual session. Exclude in-person-only conferences and on-demand-only recordings.
- Real, verifiable date on or after today (rolling lookahead: today through +4 months, plus high-value flagship series further out). Never guess a date; exclude undated events and list them under "Excluded" in the notes.
- Free to attend by default. Genuinely high-value, low-cost paid webinars (e.g. RSC, SCI, ACS, or PBSS workshops) are allowed ONLY if the exact price is clearly stated in the summary and flagged in the notes.
- Open every candidate URL and verify date, start/end time, speakers, and cost on the event page itself. Never trust search snippets alone.
- Canonical URL hygiene: resolve/unwrap redirect or shortener links (e.g. hubspotlinks.com, lnkd.in, bit.ly) to the final canonical event/registration page, and strip tracking parameters (utm_*, fbclid, gclid, mc_cid, mc_eid, ref, source, trk, leadsource).
- Make search queries include the actual current year and upcoming month names.

Pass A - Core & Historically Fertile Organisations (High Priority, Strict):
Scan EVERY source listed under Pass A (both Curated Pass A and Auto-Promoted Pass A) by `manage_webinars.py search-context --live`. This includes all major societies (RSC — PCTG, ChemSpider, BMCS, RSC Advances, Chemists' Community Fund, Chemistry World; ACS — Webinars, MEDI, DOC, GCI Pharma Roundtable; EFMC / EFMC-YSN MedChemBioOnline & Tandem Talks; GDCh MedChemCASES & Liebig-Vereinigung; SCI / Fine Chemicals Group; ELRIG; SLAS; PBSS; CRS; One Nucleus), dedicated series & institutes (Dana-Farber TPD, Drug Hunter Flash Talks & Coffee Chats, EMBL-EBI, CCDC, Hallmarks of Cancer / Brown Univ., NCATS NIH AGM series, AIchemy / Imperial, Francis Crick Institute, UK Catalysis Hub, Brain & Behavior Research Foundation, MC4DD, Sense about Science, ScientifyResearch), industry platforms & journals (DDW, Xtalks, Scientific Update, Drug Target Review, Thieme Cheminars / Cassyni, LabRoots, BioPharma Dive, Fierce Biotech, EPR, GEN), and high-yield scientific hosts (Certara/Chemaxon, Pharmaron, Schrödinger, Charles River, WuXi AppTec/Biology/XDC, Cresset, Simulations Plus, Optibrium, CDD, BioSolveIT, OpenEye/Cadence, MolSoft, X-Chem, Symeres, Evotec, BOC Sciences) PLUS any newly auto-promoted sources from live webinars.json.
Tip: For series and hosts with dedicated listings (Drug Hunter, Dana-Farber TPD, ACS MEDI, ACS DOC, EFMC Tandem Talks, MedChemBioOnline, EMBL-EBI, CCDC, Certara, Scientific Update, Hallmarks of Cancer, NCATS AGM, AIchemy), fetch the organiser's listing page directly — it is far more reliable than search snippets.

Pass B - Deeper Net (CROs & Suppliers):
Scan the Pass B list printed by `search-context` (Sygnature Discovery, Domainex, Bruker, Waters, Agilent, Sartorius, Cytiva, Eurofins Discovery / DiscoverX, Revvity / PerkinElmer, C&EN Webinars, BioDuro, Curia, Crown Bioscience, Bio-Techne, Sino Biological, BioIVT, Benchling, Syneos Health, Alturas Analytics, Lonza, Merck KGaA, Axplora, Apeloa, Veranova). Only include genuinely educational/scientific talks or case studies. Strictly exclude pure software/ELN product demos and advertorials.

Pass C - Adjacent STEM, Careers, Wellbeing & Sci Comm:
Scan for high-relevance STEM career, wellbeing, EDI, leadership, and scientific communication webinars with a clear drug-discovery or chemistry tie-in: RSC ChemCareers, RSC Chemists' Community Fund wellbeing series, ELRIG Early Career Professionals, Sense about Science, ScientifyResearch, EFMC-YSN / Reviewer Academy, academia-to-industry transitions, scientific poster/writing workshops. Exclude generic corporate HR or general wellness content.

Pass D - Gmail (Graceful Fallback):
Check whether the `gmail` CLI/plugin is connected and authenticated in this session.
- If Gmail IS available:
  1. List labels to confirm the exact display name of the webinar label (currently "Highlights/Webinars"; a "+webinars" plus-address filter auto-files into it).
  2. Search using the quoted display name (NEVER a raw label ID like Label_123):
     a) label:"Highlights/Webinars" newer_than:90d (webinar OR register OR registration OR symposium OR "virtual event" OR "flash talk" OR "coffee chat")
     b) label:"Highlights/Webinars" newer_than:30d   (no keyword filter, to catch bare forwarded links)
  3. Run a lighter whole-inbox backup search without the label:
     (webinar OR register OR registration OR symposium OR "virtual event") newer_than:21d -from:me
  4. Most hits will be past events, Zoom reminders, newsletters, or personal mail. Open only plausible webinar threads and extract the event date, time, and registration link. Ignore personal or financial mail.
  5. Open and verify every candidate URL on the event page itself (do not require the host to be on Pass A/B).
  6. Note in the final output whether the label search, the inbox backup, both, or neither contributed.
- If Gmail is NOT connected or unavailable in this run:
  Skip Pass D cleanly and record "Pass D (Gmail): skipped (Gmail plugin not connected)" in the final notes.

TBC Enrichment Check (Existing Upcoming Webinars):
For any existing upcoming webinars flagged under `tbcUpcomingToEnrich` by `search-context --live`, quickly check their event pages to see if previously TBC speakers or London times are now confirmed. Report any confirmed updates in the Notes section (do NOT add existing webinars to the new-items JSON).

STEP 3 - FORMAT & VALIDATE THROUGH THE PYTHON DEDUPE GATE
Build your candidate JSON array using this exact 8-field schema:
{
  "title": "Exact Webinar Title",
  "organiser": "Primary Organiser",
  "speakers": "Speaker Name(s) with Company/Institution, or 'TBC'",
  "date": "YYYY-MM-DD",
  "timeLocal": "HH:MM or 'HH:MM–HH:MM' (London 24h using en-dash '–') or 'TBC'",
  "summary": "Concise 1-3 sentence scientific summary. If not free, state the exact price clearly here.",
  "url": "Canonical direct registration or info URL (redirects unwrapped, tracking params stripped)",
  "tags": ["1-4 tags strictly from the 27 canonical tags"]
}

Formatting rules:
- Convert all times to London local time (`Europe/London`, 24h) for the EVENT'S date (not today's date). Mind GMT (UTC+0, late Oct to late Mar) vs BST (UTC+1, late Mar to late Oct), and watch closely for the March (~2-3 weeks) and late-Oct/early-Nov (~1 week) US-UK DST mismatch windows where US Eastern is +4h behind London instead of +5h!
- Use en-dash `–` for time ranges (e.g. `"15:00–16:30"`). Never put prices or dates inside `timeLocal`.
- Use ONLY tags from the 27 canonical tags:
  "Medicinal Chemistry", "Computational Chemistry", "DMPK", "ADMET", "Drug Discovery", "Organic Chemistry", "NMR", "Biology", "Biochemistry", "Biophysics", "Protein Science", "Machine Learning", "ADC", "Oncology", "Neuroscience", "Peptides", "Drug Design", "Conformational Analysis", "Careers", "Wellbeing", "EDI", "Sci Comm", "Leadership", "Protein Degradation", "Chemical Biology", "AMR", "Process Chemistry".
- Recurring series (e.g. Dana-Farber TPD, RSC Advances) often reuse a single registration URL across different dates; the repository's duplicate checker allows different sessions on different dates, but still flag any URL-collision risk in your notes.

Before replying, save your candidate array to `/tmp/webinar_candidates.json` and run:
  python3 manage_webinars.py check-candidates --file /tmp/webinar_candidates.json --live --check-urls --json-out /tmp/webinar_candidates_clean.json

Review every rejection and warning from `check-candidates`:
- Fix any unwrapped redirect URLs, invalid tags, or formatting issues and re-run until clean.
- Use the exact contents of `/tmp/webinar_candidates_clean.json` as your final JSON output.
- NEVER modify `webinars.json` or run `manage_webinars.py ingest`.

STEP 4 - DELIVER LEAN REVIEW-FIRST OUTPUT
(a) If there are 0 new verified webinars (and no TBC updates): say so in 1-2 sentences with no JSON and link to https://drug-discovery-resources.web.app/medchem-webinars-viewer. Keep unattended runs minimal.
(b) If there are new verified webinars: output a one-line count, followed by the clean JSON array in a fenced `json` code block, ready to paste into the site's "Ingest & Curate" workbench (https://drug-discovery-resources.web.app/medchem-webinars-viewer).
(c) Add a concise "Notes" list covering ONLY:
  - any TBC fields on new items
  - any newly confirmed speakers/times for existing TBC upcoming webinars
  - borderline relevance calls (e.g. agrochemical, CRO-sponsored)
  - low-cost paid events included (with exact price)
  - excluded in-person, undated, or expired events (including Gmail links)
  - recurring-series URL-collision warnings
  - Gmail Pass D status (which search contributed, or skipped if unconnected)
(d) End with a "Sources:" list of markdown links.

Keep the reply lean and do not re-explain the methodology.
```
