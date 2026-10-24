# Gemini Pro Weekly Webinar Sweep Prompt (Copy & Paste into Gemini Advanced / Pro)

Enable **Web Search** in Gemini Advanced / Pro and paste the prompt below:

---

```text
Act as a specialised research scout and curator for upcoming free live webinars in Medicinal Chemistry and Drug Discovery.

Your task:
1. Perform a live web search for upcoming, publicly-announced, free-to-attend webinars, online symposia, and virtual flash talks relevant to medicinal chemists and drug discovery scientists.
2. Focus on events scheduled for the upcoming weeks and months (from today onward). Do NOT include events that took place in the past.
3. Check across the top organisers, societies, institutes, and industry platforms in this field:
   - Royal Society of Chemistry (RSC Process Chemistry & Technology Group, ChemSpider, Biological & Medicinal Chemistry Sector)
   - American Chemical Society (ACS Webinars, ACS Division of Medicinal Chemistry / ACS MEDI)
   - Drug Discovery World (DDW Webinars)
   - Xtalks Life Science & Drug Discovery Webinars
   - Pharmaceutical & BioScience Society (PBSS webcasts / workshops)
   - Drug Hunter Flash Talks & Case Studies
   - Dana-Farber Cancer Institute Targeted Protein Degradation (TPD) Webinar Series
   - European Federation for Medicinal Chemistry and Chemical Biology (EFMC & EFMC Young Scientists Network MedChemBioOnline)
   - WuXi AppTec / WuXi Biology Webinars
   - Drug Target Review Online Roundtables
   - Other notable organisers: SLAS, BioPharma Dive, Fierce Biotech, EMBL-EBI, Schrödinger, Cresset, CCDC, ELRIG.
4. Filter strictly for:
   - Free to attend (registration may be required, but no paid delegate tickets).
   - Relevant to drug discovery, medicinal chemistry, computational chemistry/CADD, structural biology, DMPK, ADMET, chemical biology, or targeted protein degradation.
   - Do NOT include purely commercial marketing product demos with no scientific case study content.

5. De-duplication check:
   - Compare any candidates against previously listed webinars. If a webinar is already widely known or has the same title and date as an existing entry, do not include it unless there is an updated speaker/time confirmation.

6. Return a valid JSON array of webinar objects matching this exact schema:

[
  {
    "title": "Exact Webinar Title (e.g. RSC PCTG Webinar: Modern Biocatalysis for API Synthesis)",
    "organiser": "Primary Organiser Name (e.g. RSC Process Chemistry and Technology Group, or Xtalks / Curi Bio)",
    "speakers": "Speaker Name(s) and Affiliation (e.g. Dr David Entwistle (Codexis), or 'TBC')",
    "date": "YYYY-MM-DD",
    "timeLocal": "HH:MM (London local time in 24h format, e.g. '15:00' or '17:00–18:30', or 'TBC' if unknown)",
    "summary": "Concise 1-3 sentence summary of the scientific topic, key case studies, target classes, or methodologies discussed.",
    "url": "Direct registration or event landing page URL",
    "tags": ["Medicinal Chemistry", "Drug Discovery", "Process Chemistry"]
  }
]

CRITICAL RULES:
- Use only standard tags from this list (1 to 4 tags per event):
  "Medicinal Chemistry", "Computational Chemistry", "DMPK", "ADMET", "Drug Discovery", "Organic Chemistry", "NMR", "Biology", "Biochemistry", "Biophysics", "Protein Science", "Machine Learning", "ADC", "Oncology", "Neuroscience", "Peptides", "Drug Design", "Conformational Analysis", "Careers", "Protein Degradation", "Chemical Biology", "AMR", "Process Chemistry".
- date must strictly follow ISO format YYYY-MM-DD.
- timeLocal should indicate London local time (UK time).
- Output ONLY the raw JSON array. No markdown code blocks, no backticks, and no conversational text before or after.
```

---

### What to do with the output:
1. Copy the JSON array returned by Gemini.
2. Open `medchem-webinars-viewer.html` in your browser.
3. Click the **"⚡ Ingest & Curate"** button in the top action bar.
4. Paste the JSON into the **"Import JSON / Paste Block"** box and click **"Inspect & De-duplicate"**.
5. The built-in duplicate checker will inspect each event against your live database, flag duplicates, let you edit/review, and approve clean webinars into your live viewer!
