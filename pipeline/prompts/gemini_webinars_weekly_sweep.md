# Gemini Pro Weekly Webinar Sweep Prompt (Copy & Paste into Gemini Advanced / Pro)

Enable **Web Search** in Gemini Advanced / Pro (and optionally run `python manage_webinars.py search-context --live` first to paste in your live upcoming list and any newly auto-promoted Pass A sources), then paste the prompt below:

---

```text
Act as a specialised research scout and curator for upcoming live webinars in Medicinal Chemistry and Drug Discovery. Treat every run as self-contained ("today" is the current session date).

Your task:
1. Perform a live web search for upcoming, publicly announced live webinars, online symposia, and virtual flash talks relevant to medicinal chemists and drug discovery scientists scheduled from today through the next 4 months (plus flagship recurring series announced further out). Do NOT include past/expired events.
2. Check across Pass A — Core Societies, Dedicated Series & Historically Fertile Organisers:
   - Societies & Networks: Royal Society of Chemistry (RSC PCTG, ChemSpider, BMCS, RSC Advances, Chemists' Community Fund, Chemistry World), American Chemical Society (ACS Webinars, ACS MEDI, ACS DOC Virtual Symposium, ACS GCI Pharma Roundtable), EFMC / EFMC-YSN (MedChemBioOnline, Tandem Talks, Reviewer Academy), GDCh (MedChemCASES, Liebig-Vereinigung, NextGenMedChem), SCI / SCI Fine Chemicals Group, ELRIG (incl. Early Career Professionals), SLAS, PBSS, Controlled Release Society, One Nucleus.
   - Dedicated Series & Institutes (check organiser sites directly where possible): Dana-Farber Targeted Protein Degradation (TPD) Webinar Series, Drug Hunter (Flash Talks & Coffee Chats), EMBL-EBI Training, CCDC, Hallmarks of Cancer Seminar Series (Brown University), NCATS (NIH) AGM Preclinical Translational Science series, AIchemy (Imperial College London), Francis Crick Institute, UK Catalysis Hub, Brain & Behavior Research Foundation, MC4DD, Sense about Science, ScientifyResearch.
   - Industry Platforms & Media: Drug Discovery World (DDW), Xtalks (Drug Discovery & Development), Scientific Update, Drug Target Review, Thieme Group (Thieme Cheminars / Synlett via Cassyni), LabRoots, BioPharma Dive, Fierce Biotech, European Pharmaceutical Review, GEN.
   - High-Yield Scientific Hosts: Certara (incl. Chemaxon & Simcyp), Pharmaron (DMPK series), Schrödinger, Charles River Laboratories, WuXi AppTec / WuXi Biology / WuXi XDC, Cresset, Simulations Plus, Optibrium, Collaborative Drug Discovery (CDD), BioSolveIT, OpenEye Scientific (Cadence), MolSoft, X-Chem, Symeres (Oncolines), Evotec, BOC Sciences.
3. Check Pass B (Deeper Net — scientific/educational content only, no product demos): Sygnature Discovery, Domainex, Bruker, Waters, Agilent, Sartorius, Cytiva, Eurofins Discovery, Revvity/PerkinElmer, C&EN Webinars, BioDuro, Curia, Crown Bioscience, Bio-Techne, Sino Biological, BioIVT, Benchling, Syneos Health, Alturas Analytics, Lonza, Merck KGaA, Axplora, Apeloa, Veranova.
4. Check Pass C (Adjacent STEM Careers / Wellbeing / Sci Comm): RSC ChemCareers, RSC Chemists' Community Fund wellbeing, ELRIG Early Career, Sense about Science, ScientifyResearch, academia-to-industry transitions, scientific poster/communication workshops (exclude generic corporate HR/wellness).
5. Filter & verify strictly:
   - Genuinely live/virtual session with a verifiable date on or after today (confirm date, time, speakers, and cost on the event page itself; never guess dates).
   - Free to attend by default. High-value low-cost paid webinars (e.g. RSC/SCI/ACS/PBSS) are allowed ONLY if the exact price is clearly stated in the summary.
   - Do NOT include purely commercial marketing product demos without scientific case-study content, in-person-only conferences, or on-demand-only recordings.
   - Canonical URL hygiene: resolve redirect/shortener links (hubspotlinks.com, lnkd.in, bit.ly) to the final canonical event URL and strip tracking parameters (utm_*, fbclid, gclid, mc_cid, mc_eid, ref, source, trk, leadsource).
6. Return a valid JSON array of webinar objects matching this exact schema:

[
  {
    "title": "Exact Webinar Title (e.g. RSC PCTG Webinar: Modern Biocatalysis for API Synthesis)",
    "organiser": "Primary Organiser Name (e.g. RSC Process Chemistry and Technology Group, Certara, or Xtalks)",
    "speakers": "Speaker Name(s) and Affiliation (e.g. Dr David Entwistle (Codexis), or 'TBC')",
    "date": "YYYY-MM-DD",
    "timeLocal": "HH:MM or 'HH:MM–HH:MM' (London 24h using en-dash '–', or 'TBC' if unknown)",
    "summary": "Concise 1-3 sentence scientific summary. If not free, state the exact price clearly here.",
    "url": "Canonical direct registration or event landing page URL",
    "tags": ["Medicinal Chemistry", "Drug Discovery", "Process Chemistry"]
  }
]

CRITICAL RULES:
- Use only standard tags from this list of 27 tags (1 to 4 tags per event):
  "Medicinal Chemistry", "Computational Chemistry", "DMPK", "ADMET", "Drug Discovery", "Organic Chemistry", "NMR", "Biology", "Biochemistry", "Biophysics", "Protein Science", "Machine Learning", "ADC", "Oncology", "Neuroscience", "Peptides", "Drug Design", "Conformational Analysis", "Careers", "Wellbeing", "EDI", "Sci Comm", "Leadership", "Protein Degradation", "Chemical Biology", "AMR", "Process Chemistry".
- date must strictly follow ISO format YYYY-MM-DD.
- timeLocal must be London local time (Europe/London, 24h) for the EVENT'S date (mind GMT vs BST and the March & Oct/Nov US-UK DST mismatch weeks where US Eastern is +4h instead of +5h). Use en-dash '–' for ranges and never put costs in timeLocal.
- Output ONLY the raw JSON array. No markdown code blocks, no backticks, and no conversational text before or after.
```

---

### What to do with the output:
1. Copy the JSON array returned by Gemini.
2. Optional pre-check via CLI: `python manage_webinars.py check-candidates --file sweep.json --live --check-urls`.
3. Open `medchem-webinars-viewer.html` (or `https://drug-discovery-resources.web.app/medchem-webinars-viewer`) and click **"⚡ Ingest & Curate"**.
4. Paste the JSON into **"Import JSON / Paste Block"** and click **"Inspect & De-duplicate"** to review and approve.
