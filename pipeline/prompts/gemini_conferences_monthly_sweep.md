# Monthly Drug Discovery & Medicinal Chemistry Conferences Sweep Prompt

Use this prompt on the **first Monday of each month** in Gemini Pro / Advanced or Claude Pro (with Web Search enabled), or let the scheduled Antigravity Automation (`monthly-conferences-search`) execute it automatically at 07:00 UK time.

Before running a manual sweep, you can generate historical context from your existing database by running:
```powershell
python manage_conferences.py search-context
```

---

```text
Act as a specialist research scout and scientific conference curator for Medicinal Chemists, Organic Chemists, and Drug Discovery Scientists.

Your task:
1. Use Previous & Existing Conferences to Inform Your Search (Without Guessing):
   - Inspect the existing `conferences.json` database (or the output of `python manage_conferences.py search-context`) to identify:
     a) Productive organisers who frequently host high-value meetings (e.g., RSC-BMCS, SCI Fine Chemicals Group, ELRIG UK, UKQSAR, SMR, DMDG, EFMC, GDCh, SCT, SLAS, Scientific Update, CHI, GRC, CCDC, BNA/ARUK, Enamine).
     b) Recurring annual or biennial conference series that are now in the "past/archived" section — check whether their next edition has been officially announced.
     c) Existing upcoming conferences that currently have `"TBA"` for `cost`, `location`, or `hybrid` (e.g., Save-the-Date entries) — check if confirmed registration fees, venues, or programmes have now been published so they can be enriched.
   - STRICT NO-GUESSING RULE: Do NOT guess, extrapolate, or fabricate a future conference edition if it has not been officially announced by the organiser.
   - CAPTURE SAVE-THE-DATE / REGISTER INTEREST ANNOUNCEMENTS: If an organiser has posted a "Save the Date", "Register Your Interest", or preliminary announcement page, DO include it! If the exact venue/city, registration cost, or hybrid status is not yet confirmed, put `"TBA"` in those fields.

2. Search systematically across the following organiser groups for upcoming events scheduled from today onwards (over the next 12–18 months):
   - Major Professional Societies: Royal Society of Chemistry (RSC — BMCS `rscbmcs.org/events/`, Organic Chemistry Community, Heterocyclic & Synthesis Group, CICAG, Chemical Biology, PCTG `rsc.org/events/`), Society of Chemical Industry (SCI Fine Chemicals Group `soci.org/events/`), European Federation for Medicinal Chemistry and Chemical Biology (EFMC), American Chemical Society (ACS MEDI, ORGN, CINF), German Chemical Society (GDCh Medicinal Chemistry), French Medicinal Chemistry Society (SCT / RICT), Society for Medicines Research (`smr.org.uk`), Drug Metabolism Discussion Group (`dmdg.org`), Institute of Chemistry of Ireland (`chemistryireland.org`), National Cancer Institute (NCI).
   - Standalone Not-for-Profit Bodies: ELRIG (`elrig.org`), UKQSAR & Cheminformatics Group (`ukqsar.org`), SLAS (`slas.org`), Gordon Research Conferences (`grc.org`), Alzheimer's Research UK (`alzheimersresearchuk.org`) / British Neuroscience Association (`bna.org.uk`), Irish Association for Cancer Research (`iacr.ie`), Cambridge Crystallographic Data Centre (`ccdc.cam.ac.uk`).
   - High-Impact Commercial & Industry-Sponsored Conferences: Scientific Update (Winter Process Chemistry, OPR&D), Cambridge Healthtech Institute (CHI Drug Discovery Chemistry), and select high-calibre scientific symposia organised by companies such as Enamine (`enamine-conferences.org`), BioSolveIT, or IQVIA (ONLY include company-sponsored events if they feature genuine academic/pharma scientific speakers and case studies rather than a commercial sales pitch).

3. Apply strict geographic & impact filtering rules:
   - UK and Ireland (HIGHEST PRIORITY): Be as comprehensive as possible. Include all relevant 1-day and multi-day symposia, postgraduate meetings, regional organic/medchem meetings, and workshops across the UK and Ireland.
   - Mainland Europe: Include only substantial, high-impact scientific conferences (e.g., EFMC-ISMC, EFMC-ASMC, EuroChemBio, RICT, GDCh Frontiers in Medicinal Chemistry, SLAS Europe, Anglo-Nordic MedChem, Enamine Conference). Exclude small local meetings or low-impact tourist conferences.
   - USA and Rest of World (RoW): Include ONLY the highest-impact flagship international conferences (e.g., GRC Medicinal Chemistry, ACS Spring & Fall National Meetings, ACSMEDI-EFMC Medicinal Chemistry Frontiers, CHI Drug Discovery Chemistry, OPR&D).
   - Prioritise not-for-profit conferences run by professional organisations and standalone scientific bodies. Only include commercial for-profit conferences if they are very high impact.

4. Return a valid JSON array of conference objects matching this exact schema:

[
  {
    "startDate": "YYYY-MM-DD",
    "endDate": "YYYY-MM-DD",
    "title": "Full Conference Title",
    "organiser": "Organising Society / Body (e.g. RSC-BMCS & SCI)",
    "location": "Venue and City (e.g. Churchill College, Cambridge) or 'TBA'",
    "categories": ["Medicinal Chemistry", "Organic Chemistry", "Drug Discovery"],
    "country": "UK",
    "hybrid": "Y, N, or TBA",
    "description": "Concise 1-2 sentence description of the scientific scope, target audience, and key themes (note 'Save the Date' if details are preliminary).",
    "cost": "Standard registration cost (e.g. 'Free', '£160 (Member) / £220 (Non-member)', '€650', or 'TBA')",
    "url": "Direct URL to the specific official conference page or registration page (NEVER use a generic root homepage like https://www.rscbmcs.org or https://elrig.org unless the conference has its own dedicated page)"
  }
]

CRITICAL RULES:
- NEVER link to a generic organisation homepage when a specific event URL exists, and NEVER invent or guess a URL slug that has not been verified via search.
- Use `"TBA"` (not `"TBC"`) whenever location, cost, or hybrid format is not yet announced on a Save-the-Date page.
- Use only standard categories from this list (1 to 5 per conference):
  "Medicinal Chemistry", "Organic Chemistry", "Computational Chemistry", "Process Chemistry", "DMPK", "Biochemistry", "Biophysics", "Structural Biology", "Cheminformatics", "AI", "Drug Discovery", "Chemical Biology", "Protein Degradation", "Peptides & Macrocycles", "Fragment-Based Drug Design", "HTE & Automation", "ADC & Bioconjugates", "Oncology", "Neuroscience", "Careers & Early Career".
- startDate and endDate must strictly follow ISO format YYYY-MM-DD (if single-day, set endDate equal to startDate).
- Output ONLY the raw JSON array. No markdown code fences or conversational text.
```
