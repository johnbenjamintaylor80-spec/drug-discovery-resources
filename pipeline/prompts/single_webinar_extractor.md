# Single Webinar Extractor Prompt (for Gemini or Claude)

Use this prompt whenever you want to convert a single webinar webpage URL or a block of raw text (from an email invitation, newsletter, or LinkedIn post) into the standardized JSON format for the Drug Discovery Resources portal:

---

```text
Please extract the details of this free drug discovery / medicinal chemistry webinar into the exact JSON format required for the portal:

Input URL or Raw Text:
[PASTE WEBPAGE URL OR RAW ANNOUNCEMENT TEXT HERE]

Extract and format as a valid JSON object:
{
  "title": "Full Webinar Title",
  "organiser": "Primary Organiser / Host (e.g. ACS MEDI, RSC, Drug Hunter, Xtalks, DDW)",
  "speakers": "Speaker Name(s) and Affiliation (e.g. Dr Sarah Jenkins (AstraZeneca), or 'TBC')",
  "date": "YYYY-MM-DD",
  "timeLocal": "HH:MM (London local time, e.g. '15:00' or '16:00–17:30', or 'TBC')",
  "summary": "1-3 sentence summary explaining the scientific scope, target class, therapeutic area, or synthetic / computational methodology.",
  "url": "Direct registration URL",
  "tags": [
    "Medicinal Chemistry",
    "Drug Discovery"
  ]
}

CRITICAL RULES:
- Standard tags only (1 to 4 tags): "Medicinal Chemistry", "Computational Chemistry", "DMPK", "ADMET", "Drug Discovery", "Organic Chemistry", "NMR", "Biology", "Biochemistry", "Biophysics", "Protein Science", "Machine Learning", "ADC", "Oncology", "Neuroscience", "Peptides", "Drug Design", "Conformational Analysis", "Careers", "Protein Degradation", "Chemical Biology", "AMR", "Process Chemistry".
- Format date strictly as YYYY-MM-DD.
- Convert the start time to London UK local time if originally given in US Eastern (EDT/EST = London -5h), Central (CDT/CST = London -6h), Pacific (PDT/PST = London -8h), or Central European Time (CET/CEST = London +1h).
- Return ONLY valid JSON.
```

---

### Ingestion into the App:
1. Copy the resulting JSON object.
2. In `medchem-webinars-viewer.html`, click **"⚡ Ingest & Curate"**.
3. Choose **"Import JSON / Paste Block"** (you can paste a single object `{...}` or an array `[{...}]`).
4. Click **"Inspect & De-duplicate"**, review details, and click **"Approve & Add"**!
