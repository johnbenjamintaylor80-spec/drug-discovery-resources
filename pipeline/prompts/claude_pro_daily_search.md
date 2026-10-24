# Claude Pro Daily Search Prompt (Copy & Paste into Claude.ai)

Ensure **Web Search** is enabled on your Claude Pro chat, then paste the following prompt:

---

```text
Please perform a web search to discover new UK Chemistry Undergraduate Industrial Placements for the 2027/28 academic year (often called "Sandwich Placements", "Industrial Trainee", or "Year in Industry" starting in 2027).

Search Targets:
- UK pharmaceutical companies, biotech hubs, contract research organisations (CROs), and research institutes (e.g., AstraZeneca, GSK, Pfizer, Eli Lilly, UCB, Charles River Laboratories, Sygnature Discovery, Evotec, Vertex, Concept Life Sciences, Domainex, Almac, Pharmaron, CatSci, Crick Institute).
- Key disciplines: Synthetic Organic Chemistry, Medicinal Chemistry, Analytical Chemistry, Computational Chemistry, Process Chemistry, Chemical Biology, DMPK.
- Filter criteria: Only roles intended for current 2nd/3rd year university undergraduate students doing a sandwich placement in 2027/28. Exclude graduate schemes and PhD positions.

Distill every placement you find into a JSON array formatted as follows:
[
  {
    "company": "Employer Name",
    "title": "Exact Role Title",
    "categories": ["Organic Chemistry", "Medicinal Chemistry"],
    "location": "City, Region, UK",
    "city": "City",
    "region": "One of: East of England | South East | London | North West | Midlands | Scotland | Wales | Northern Ireland | North of England | UK Wide",
    "date_posted": "YYYY-MM-DD",
    "closing_date": "YYYY-MM-DD (or 'Rolling / Ongoing')",
    "url": "Direct job application or posting URL",
    "role_bullets": [
      "Substantive 1-2 sentence bullet on laboratory tasks, therapeutic target work, or synthetic routes.",
      "Substantive 1-2 sentence bullet on instrumentation, analytical assays, or data techniques used."
    ],
    "requirements_bullets": [
      "Substantive 1-2 sentence bullet on degree requirements (undergraduate Chemistry BSc/MChem sandwich student for 27/28).",
      "Substantive 1-2 sentence bullet on lab competencies, analytical skills, and team-working qualities sought."
    ],
    "salary": "Stipend / salary if mentioned, else 'Competitive'"
  }
]

Constraints:
1. role_bullets must contain exactly 2 items.
2. requirements_bullets must contain exactly 2 items.
3. categories must be from: ["Organic Chemistry", "Medicinal Chemistry", "Analytical Chemistry", "Computational Chemistry", "Process Chemistry", "Formulation Chemistry", "Chemical Biology", "Biochemistry & DMPK", "Fine & Speciality Chemicals", "Biology", "Biologics & Bioprocessing", "Data Science & AI", "Clinical & Regulatory"].
4. Output MUST be valid JSON only. Do not wrap in conversational chit-chat.
```

---

### What to do with the output:
1. Copy the JSON response from Claude.
2. Open the web app (`placements.html`), click **"Quick Ingest / Add"**, paste into the **"Import JSON / Paste Roles"** box, and click **"Inspect & Merge"**.
3. Or save to a temporary file and run:
   ```bash
   python manage_placements.py ingest --file results.json
   ```
