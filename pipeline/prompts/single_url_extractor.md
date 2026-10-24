# Single URL / Email Alert Extractor Prompt (for Gemini or Claude)

When you receive an email alert (from LinkedIn, Indeed, Bright Network, or a university careers list) or find a job URL you want to convert into the app schema, paste this prompt followed by the URL or email text:

---

```text
Please extract the details of this chemistry industrial placement role into the exact JSON format required for the Drug Discovery Resources portal:

Input URL / Text:
[PASTE URL OR RAW EMAIL TEXT HERE]

Extract and format as valid JSON:
{
  "company": "Employer Name",
  "title": "Exact Role Title",
  "categories": ["Organic Chemistry", "Medicinal Chemistry"],
  "location": "City, Region, UK",
  "city": "City",
  "region": "One of: East of England | South East | London | North West | Midlands | Scotland | Wales | Northern Ireland | North of England | UK Wide",
  "date_posted": "YYYY-MM-DD (or today if not stated)",
  "closing_date": "YYYY-MM-DD (or 'Rolling / Ongoing')",
  "url": "Direct Application URL",
  "role_bullets": [
    "Short 1-2 sentence bullet summarizing primary laboratory projects and day-to-day role responsibilities.",
    "Short 1-2 sentence bullet summarizing techniques, equipment, or collaborative scope."
  ],
  "requirements_bullets": [
    "Short 1-2 sentence bullet summarizing university degree (undergraduate Chemistry BSc/MChem sandwich student for 2027/28).",
    "Short 1-2 sentence bullet summarizing laboratory skills, coursework, and personal qualities sought."
  ],
  "salary": "Salary or 'Competitive'"
}

Ensure:
- Exactly 2 role bullets.
- Exactly 2 requirements bullets.
- Output ONLY valid JSON.
```
