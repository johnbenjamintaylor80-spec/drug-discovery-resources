# Claude Pro Weekly Webinar Sweep Prompt (Copy & Paste into Claude.ai)

Ensure **Web Search** is enabled in your Claude Pro chat session, then paste the prompt below:

---

```text
Act as a research scout and curator for upcoming free live webinars in Medicinal Chemistry and Drug Discovery.

Your task:
1. Search the web for upcoming, free-to-attend live webinars, virtual symposia, and flash talks in medicinal chemistry, chemical biology, and drug discovery scheduled from today forward.
2. Focus on events hosted by reputable organisations, including:
   - Royal Society of Chemistry (RSC PCTG, ChemSpider, BMCS)
   - American Chemical Society (ACS Webinars, ACS MEDI)
   - Drug Discovery World (DDW)
   - Xtalks (Drug Discovery and Development series)
   - Pharmaceutical & BioScience Society (PBSS)
   - Drug Hunter (Flash Talks and case studies)
   - Dana-Farber Targeted Protein Degradation (TPD) Webinar Series
   - EFMC / EFMC-YSN (MedChemBioOnline)
   - WuXi Biology / WuXi AppTec webinars
   - Drug Target Review roundtables
   - Other notable organisers: SLAS, BioPharma Dive, Fierce Biotech, EMBL-EBI, Schrödinger, Cresset, CCDC, ELRIG.
3. Strict inclusion criteria:
   - Must be free to attend (no paid conference passes).
   - Relevant to early drug discovery, medicinal chemistry, computational chemistry, structural biology, DMPK, ADMET, peptides, antibodies/ADCs, or targeted protein degradation.
   - Do NOT include past/expired events.

4. De-duplication instructions:
   - Verify that any webinar you include is distinct from previously publicized recurring webinars. If a webinar has already been indexed under the exact same title and date, do not duplicate it.

5. Extract and format as a valid JSON array of objects:

[
  {
    "title": "Exact Title of the Webinar",
    "organiser": "Primary Organiser (e.g. RSC / ACS MEDI / Drug Hunter / Xtalks)",
    "speakers": "Speaker Name(s) with Company/Institution, or 'TBC'",
    "date": "YYYY-MM-DD",
    "timeLocal": "HH:MM (London local time in 24h format, e.g. '16:00' or '17:00–18:30', or 'TBC')",
    "summary": "Concise 1-3 sentence summary highlighting the scientific focus, disease area, target class, or chemistry methodology.",
    "url": "Direct registration or information page link",
    "tags": ["Medicinal Chemistry", "Drug Discovery"]
  }
]

CRITICAL RULES:
- Use only standard tags from this controlled list (1 to 4 tags per event):
  "Medicinal Chemistry", "Computational Chemistry", "DMPK", "ADMET", "Drug Discovery", "Organic Chemistry", "NMR", "Biology", "Biochemistry", "Biophysics", "Protein Science", "Machine Learning", "ADC", "Oncology", "Neuroscience", "Peptides", "Drug Design", "Conformational Analysis", "Careers", "Protein Degradation", "Chemical Biology", "AMR", "Process Chemistry".
- Date must be in YYYY-MM-DD format.
- London local time (UK time) for timeLocal.
- Return ONLY valid JSON array. No markdown formatting, backticks, or preamble/postscript text.
```

---

### What to do with the output:
1. Copy the JSON array returned by Claude.
2. Open `medchem-webinars-viewer.html` in your browser.
3. Click the **"⚡ Ingest & Curate"** button in the top action bar.
4. Paste the JSON into the **"Import JSON / Paste Block"** box and click **"Inspect & De-duplicate"**.
5. The built-in duplicate checker will inspect each event against your live database, flag duplicates, let you edit/review, and approve clean webinars into your live viewer!
