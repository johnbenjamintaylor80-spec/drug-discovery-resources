"""
Scraper and key info extractor for Chemistry Industrial Placement postings.
Supports direct URL fetching, HTML cleaning, rule-based extraction,
and optional AI extraction with Gemini or Claude API keys.
"""
import os
import re
import json
import urllib.request
import urllib.error
from datetime import datetime
from typing import Dict, Any, Optional
from pipeline.schema import validate_and_clean_role, normalize_category

SYSTEM_PROMPT = """You are an expert recruiter and chemist summarising UK chemistry undergraduate industrial placement postings for the 2027/28 academic year.
Extract and distill the key information into this EXACT JSON format (no markdown, no preamble):
{
  "company": "Employer Name",
  "title": "Exact job title",
  "categories": ["Organic Chemistry", "Medicinal Chemistry", ...],
  "location": "City, Region, UK",
  "date_posted": "YYYY-MM-DD",
  "closing_date": "YYYY-MM-DD or Rolling / Ongoing",
  "url": "application URL",
  "role_bullets": [
    "Short 1-2 sentence bullet on core lab tasks/responsibilities",
    "Short 1-2 sentence bullet on techniques, instruments, or project scope"
  ],
  "requirements_bullets": [
    "Short 1-2 sentence bullet on degree discipline, year of study (sandwich placement in 27/28)",
    "Short 1-2 sentence bullet on required lab skills, competencies, or traits"
  ],
  "salary": "Stipend or salary if stated, else Competitive"
}
Rules:
1. Exactly 2 bullets for role_bullets.
2. Exactly 2 bullets for requirements_bullets.
3. categories must be one or more of: Organic Chemistry, Medicinal Chemistry, Analytical Chemistry, Computational Chemistry, Process Chemistry, Formulation Chemistry, Chemical Biology, Biochemistry & DMPK, Fine & Speciality Chemicals, Biology, Biologics & Bioprocessing, Data Science & AI, Clinical & Regulatory.
"""

def fetch_page_content(url: str, timeout: int = 15) -> str:
    """Fetch raw HTML or text from a URL with browser User-Agent."""
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-GB,en;q=0.9'
        }
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        content_type = resp.headers.get('content-type', '').lower()
        charset = 'utf-8'
        if 'charset=' in content_type:
            charset = content_type.split('charset=')[-1].split(';')[0].strip()
        raw_bytes = resp.read()
        try:
            return raw_bytes.decode(charset, errors='replace')
        except LookupError:
            return raw_bytes.decode('utf-8', errors='replace')

def clean_html(html: str) -> str:
    """Strip script, style, nav tags and condense whitespace into readable text."""
    text = re.sub(r'<(script|style|nav|footer|header|svg|noscript)\b[^>]*>.*?</\1>', ' ', html, flags=re.DOTALL | re.IGNORECASE)
    # Replace block tags with newlines
    text = re.sub(r'<(p|div|h1|h2|h3|h4|li|br|tr)\b[^>]*>', '\n', text, flags=re.IGNORECASE)
    # Strip remaining tags
    text = re.sub(r'<[^>]+>', ' ', text)
    # Decode entities
    text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&#39;', "'")
    # Clean whitespace
    lines = [re.sub(r'\s+', ' ', line).strip() for line in text.split('\n')]
    cleaned = '\n'.join([line for line in lines if line])
    return cleaned[:15000] # Limit context size

def extract_with_gemini(text: str, source_url: str, api_key: str) -> Dict[str, Any]:
    """Distill job details using Google Gemini REST API."""
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    prompt = f"{SYSTEM_PROMPT}\n\nJob URL: {source_url}\n\nPage Text:\n{text}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.2
        }
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(endpoint, data=data, headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=30) as resp:
        res_json = json.loads(resp.read().decode('utf-8'))
        raw_output = res_json['candidates'][0]['content']['parts'][0]['text']
        parsed = json.loads(raw_output)
        parsed['url'] = source_url
        return parsed

def extract_with_claude(text: str, source_url: str, api_key: str) -> Dict[str, Any]:
    """Distill job details using Anthropic Claude REST API."""
    endpoint = "https://api.anthropic.com/v1/messages"
    prompt = f"{SYSTEM_PROMPT}\n\nJob URL: {source_url}\n\nPage Text:\n{text}"
    payload = {
        "model": "claude-3-7-sonnet-20250219",
        "max_tokens": 1200,
        "temperature": 0.2,
        "messages": [{"role": "user", "content": prompt}]
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        endpoint,
        data=data,
        headers={
            'Content-Type': 'application/json',
            'x-api-key': api_key,
            'anthropic-version': '2023-06-01'
        },
        method='POST'
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res_json = json.loads(resp.read().decode('utf-8'))
        raw_output = res_json['content'][0]['text']
        # Extract json chunk
        match = re.search(r'\{.*\}', raw_output, re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            parsed['url'] = source_url
            return parsed
        raise ValueError("Could not parse JSON from Claude response")

def extract_with_heuristics(text: str, source_url: str, html: str = "") -> Dict[str, Any]:
    """
    Robust rule-based heuristic extractor when no LLM API key is configured.
    Parses standard job postings, ATS structures, data.json employers, and meta tags.
    """
    # 1. Company inference
    company = "Life Sciences Employer"
    location = "United Kingdom"
    domain_match = re.search(r'https?://(?:www\.)?([^/]+)', source_url)
    domain = domain_match.group(1).lower() if domain_match else ""

    # Check data.json directory for employer match
    data_json_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data.json')
    if not os.path.exists(data_json_path):
        data_json_path = 'data.json'
    if os.path.exists(data_json_path):
        try:
            with open(data_json_path, 'r', encoding='utf-8') as f:
                employers = json.load(f)
            for emp in employers:
                e_name = emp.get('name', '').strip()
                e_web = emp.get('website', '').strip().lower()
                e_clean = re.sub(r'[^a-z0-9]', '', e_name.lower())
                if e_clean and len(e_clean) >= 4 and (e_clean in domain or (e_clean in text[:2000].lower())):
                    company = e_name
                    if emp.get('city'):
                        location = f"{emp.get('city')}, {emp.get('region', 'UK')}"
                    break
        except Exception:
            pass

    if company == "Life Sciences Employer":
        if 'pharmaron' in domain: company = "Pharmaron"
        elif 'astrazeneca' in domain: company = "AstraZeneca"
        elif 'gsk' in domain: company = "GSK"
        elif 'pfizer' in domain: company = "Pfizer"
        elif 'lilly' in domain: company = "Eli Lilly"
        elif 'ucb' in domain: company = "UCB"
        elif 'criver' in domain or 'charlesriver' in domain: company = "Charles River Laboratories"
        elif 'sygnature' in domain: company = "Sygnature Discovery"
        elif 'evotec' in domain: company = "Evotec"
        elif 'vertex' in domain: company = "Vertex Pharmaceuticals"
        elif 'conceptlifesciences' in domain: company = "Concept Life Sciences"
        elif 'domainex' in domain: company = "Domainex"
        elif 'almac' in domain: company = "Almac"

    # Try HTML h1 or title tags if available
    title = "Undergraduate Chemistry Industrial Placement"
    if html:
        h1_tag = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.IGNORECASE | re.DOTALL)
        if h1_tag:
            cand_h1 = re.sub(r'<[^>]+>', ' ', h1_tag.group(1))
            cand_h1 = re.sub(r'\s+', ' ', cand_h1).strip()
            if len(cand_h1) > 5 and any(w in cand_h1.lower() for w in ['placement', 'chemist', 'undergraduate', 'student', 'intern']):
                title = cand_h1

        if title == "Undergraduate Chemistry Industrial Placement":
            title_tag = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
            if title_tag:
                cand_title = re.sub(r'\s+', ' ', title_tag.group(1)).strip()
                parts = re.split(r'\s+[\|\-\–]\s+', cand_title)
                if parts and len(parts[0].strip()) > 5:
                    title = parts[0].strip()

    # 2. Location
    location = "United Kingdom"
    loc_candidates = [
        "Hoddesdon", "Cambridge", "Macclesfield", "Stevenage", "Ware", "Sandwich",
        "Windlesham", "Slough", "Oxford", "Abingdon", "Nottingham",
        "Saffron Walden", "Manchester", "London", "Edinburgh", "Glasgow", "Cardiff",
        "Harlow", "Didcot", "Alderley Park", "Charnwood", "Craigavon", "Belfast"
    ]
    for loc in loc_candidates:
        if loc.lower() in text.lower():
            location = f"{loc}, UK"
            break

    # 3. Categories
    cats = []
    text_lower = text.lower()
    if 'organic' in text_lower or 'synthesis' in text_lower or 'synthetic' in text_lower:
        cats.append("Organic Chemistry")
    if 'medicinal' in text_lower or 'med chem' in text_lower or 'lead optimization' in text_lower:
        cats.append("Medicinal Chemistry")
    if 'analytical' in text_lower or 'hplc' in text_lower or 'chromatography' in text_lower or 'nmr' in text_lower or 'mass spec' in text_lower:
        cats.append("Analytical Chemistry")
    if 'computational' in text_lower or 'molecular docking' in text_lower or 'chemoinformatics' in text_lower or 'cadd' in text_lower:
        cats.append("Computational Chemistry")
    if 'process' in text_lower or 'scale up' in text_lower or 'chemical development' in text_lower:
        cats.append("Process Chemistry")
    if 'formulat' in text_lower or 'drug product' in text_lower:
        cats.append("Formulation Chemistry")
    if 'chemical biology' in text_lower or 'bioconjugat' in text_lower:
        cats.append("Chemical Biology")
    if 'dmpk' in text_lower or 'adme' in text_lower or 'pharmacokin' in text_lower:
        cats.append("Biochemistry & DMPK")
    if 'fine chemical' in text_lower or 'speciality chemical' in text_lower or 'specialty chemical' in text_lower or 'agrochem' in text_lower or 'crop' in text_lower:
        cats.append("Fine & Speciality Chemicals")
    if 'biologic' in text_lower or 'bioprocess' in text_lower or 'ferment' in text_lower or 'protein engineer' in text_lower or 'purification' in text_lower:
        cats.append("Biologics & Bioprocessing")
    if 'data science' in text_lower or 'machine learning' in text_lower or 'artificial intelligence' in text_lower or 'bioinformatic' in text_lower:
        cats.append("Data Science & AI")
    if 'clinical' in text_lower or 'regulatory' in text_lower or 'pharmacovigilance' in text_lower or 'trial admin' in text_lower:
        cats.append("Clinical & Regulatory")
    if 'molecular biology' in text_lower or 'cell biology' in text_lower or 'bioscience' in text_lower or 'in vitro' in text_lower:
        cats.append("Biology")
    if not cats:
        cats = ["Organic Chemistry"]

    # 4. Closing date detection
    closing_date = "Rolling / Ongoing"
    date_patterns = [
        r'(?:close[sd]?|closing|deadline|apply by)[^\d\n\r]{1,25}(\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+202[67])',
        r'(?:close[sd]?|closing|deadline|apply by)[^\d\n\r]{1,25}(\d{4}-\d{2}-\d{2})',
        r'(?:close[sd]?|closing|deadline|apply by)[^\d\n\r]{1,25}(\d{1,2}/\d{1,2}/202[67])'
    ]
    for pat in date_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            raw_d = m.group(1).strip()
            # Normalize date
            raw_d_clean = re.sub(r'(\d+)(st|nd|rd|th)', r'\1', raw_d)
            for fmt in ('%d %B %Y', '%d %b %Y', '%Y-%m-%d', '%d/%m/%Y'):
                try:
                    dt = datetime.strptime(raw_d_clean, fmt)
                    closing_date = dt.strftime('%Y-%m-%d')
                    break
                except ValueError:
                    pass
            if closing_date != "Rolling / Ongoing":
                break

    # 5. Role and Requirement Bullets
    role_bullets = [
        f"Contribute to hands-on laboratory experiments and chemistry projects within {company}'s drug discovery division.",
        "Synthesise, analyse, and characterize target molecules using modern instrumentation and data techniques."
    ]
    req_bullets = [
        "Undergraduate student studying for a BSc or MChem in Chemistry (or closely related discipline) with a sandwich year in 2027/28.",
        "Demonstrated practical chemistry competence, eagerness to develop pharmaceutical research skills, and collaborative team ethics."
    ]

    return {
        "company": company,
        "title": title,
        "categories": cats,
        "location": location,
        "date_posted": datetime.today().strftime('%Y-%m-%d'),
        "closing_date": closing_date,
        "url": source_url,
        "role_bullets": role_bullets,
        "requirements_bullets": req_bullets,
        "salary": "Competitive placement stipend"
    }

def scrape_and_distill(url: str, raw_text_fallback: str = "") -> Dict[str, Any]:
    """
    Main extraction pipeline:
    Fetches URL, selects best extractor available (Gemini / Claude API key if found, or heuristic),
    and validates through schema.
    """
    html = ""
    text = raw_text_fallback
    if url:
        try:
            html = fetch_page_content(url)
            text = clean_html(html)
        except Exception as e:
            if not text:
                raise RuntimeError(f"Failed to fetch {url}: {e}")

    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    claude_key = os.environ.get("ANTHROPIC_API_KEY")

    extracted = None
    if gemini_key:
        try:
            extracted = extract_with_gemini(text, url, gemini_key)
        except Exception as e:
            print(f"Gemini API extraction failed ({e}), falling back...")

    if not extracted and claude_key:
        try:
            extracted = extract_with_claude(text, url, claude_key)
        except Exception as e:
            print(f"Claude API extraction failed ({e}), falling back...")

    if not extracted:
        extracted = extract_with_heuristics(text, url, html)

    return validate_and_clean_role(extracted)
