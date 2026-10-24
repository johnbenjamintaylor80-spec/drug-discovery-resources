# Gemini Pro Daily Search Prompt (Copy & Paste into Gemini Advanced / Pro)

Enable **Web Search** in Gemini and paste the prompt below:

---

```text
Act as an automated recruitment scanner for UK Chemistry Undergraduate Industrial Placements for the 2027/28 academic year.

Your task:
1. Perform a live web search for currently open or recently announced 12-month undergraduate industrial placements (also known as "sandwich placements", "year in industry", or "student internships") in the UK suitable for chemistry undergraduate students for the 2027/28 academic cycle (starting summer/autumn 2027).
2. Look specifically across UK pharmaceutical companies, biotechs, contract research organisations (CROs), and research institutes (e.g. AstraZeneca, GSK, Pfizer, Eli Lilly, UCB, Charles River Laboratories, Sygnature Discovery, Evotec, Vertex Pharmaceuticals, Concept Life Sciences, Domainex, Almac, Pharmaron, CatSci, NuChem, Francis Crick Institute, Cancer Research Horizons).
3. Do NOT include PhD, Postdoc, Graduate schemes (for completed degrees), or school leaver apprenticeships. Include ONLY placements aimed at undergraduate students completing a sandwich year.
4. For each role found, extract and return a valid JSON array of objects.

Every object in the JSON array MUST match this exact schema:
[
  {
    "company": "Exact Employer Name (e.g. AstraZeneca)",
    "title": "Exact placement title (e.g. Undergraduate Industrial Placement: Synthetic & Medicinal Chemistry)",
    "categories": ["Organic Chemistry", "Medicinal Chemistry"],
    "location": "City, Region, UK (e.g. Macclesfield, North West)",
    "city": "City name",
    "region": "One of: East of England | South East | London | North West | Midlands | Scotland | Wales | Northern Ireland | North of England | UK Wide",
    "date_posted": "YYYY-MM-DD (or today's date if not stated)",
    "closing_date": "YYYY-MM-DD (or 'Rolling / Ongoing' if no explicit deadline)",
    "url": "Direct job application URL",
    "role_bullets": [
      "Short 1-2 sentence bullet describing hands-on laboratory responsibilities and project focus.",
      "Short 1-2 sentence bullet describing instruments, techniques, or research methods used."
    ],
    "requirements_bullets": [
      "Short 1-2 sentence bullet on degree requirements (BSc/MChem Chemistry undergraduate eligible for 27/28 placement year).",
      "Short 1-2 sentence bullet on required laboratory skills, coursework knowledge, and teamwork attitude."
    ],
    "salary": "Salary or stipend if mentioned (e.g. £24,000 per annum), else 'Competitive'"
  }
]

CRITICAL RULES:
- categories must be selected from: "Organic Chemistry", "Medicinal Chemistry", "Analytical Chemistry", "Computational Chemistry", "Process Chemistry", "Formulation Chemistry", "Chemical Biology", "Biochemistry & DMPK", "Fine & Speciality Chemicals", "Biology", "Biologics & Bioprocessing", "Data Science & AI", "Clinical & Regulatory". Use 1 to 3 categories per role.
- Exactly 2 concise bullets for role_bullets.
- Exactly 2 concise bullets for requirements_bullets.
- Return ONLY the raw JSON array. No markdown formatting, no commentary before or after.
```

---

### What to do with the output:
1. Copy the JSON response from Gemini.
2. In the web app (`placements.html`), click **"Quick Ingest / Add"**, paste into the **"Import JSON / Paste Roles"** box, and click **"Inspect & Merge"**.
3. The built-in duplicate checker will immediately verify all roles, notify you of any duplicates, and merge the new roles into your dataset!
