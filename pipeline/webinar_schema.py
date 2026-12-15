"""
Schema validation, normalization, and export utilities for Free Drug Discovery Webinars.
"""
import re
from datetime import datetime, date
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from typing import Dict, Any, List, Optional, Tuple

VALID_TAGS = [
    "Medicinal Chemistry", "Computational Chemistry", "DMPK", "ADMET", 
    "Drug Discovery", "Organic Chemistry", "NMR", "Biology", 
    "Biochemistry", "Biophysics", "Protein Science", "Machine Learning", 
    "ADC", "Oncology", "Neuroscience", "Peptides", "Drug Design", 
    "Conformational Analysis", "Careers", "Wellbeing", "EDI", 
    "Sci Comm", "Leadership", "Protein Degradation", "Chemical Biology", 
    "AMR", "Process Chemistry"
]

TAG_SYNONYMS = {
    "med chem": "Medicinal Chemistry",
    "medchem": "Medicinal Chemistry",
    "medicinal chem": "Medicinal Chemistry",
    "comp chem": "Computational Chemistry",
    "computational chem": "Computational Chemistry",
    "cadd": "Computational Chemistry",
    "chemoinformatics": "Computational Chemistry",
    "cheminformatics": "Computational Chemistry",
    "molecular modeling": "Computational Chemistry",
    "ai/ml": "Machine Learning",
    "ml": "Machine Learning",
    "ai": "Machine Learning",
    "artificial intelligence": "Machine Learning",
    "deep learning": "Machine Learning",
    "protac": "Protein Degradation",
    "protacs": "Protein Degradation",
    "tpd": "Protein Degradation",
    "targeted protein degradation": "Protein Degradation",
    "molecular glues": "Protein Degradation",
    "molecular glue": "Protein Degradation",
    "adme": "ADMET",
    "dmpk / admet": "DMPK",
    "pk/pd": "DMPK",
    "antibody drug conjugate": "ADC",
    "adcs": "ADC",
    "cancer": "Oncology",
    "immuno-oncology": "Oncology",
    "antimicrobial resistance": "AMR",
    "antibiotics": "AMR",
    "antibacterial": "AMR",
    "organic synthesis": "Organic Chemistry",
    "synthetic chemistry": "Organic Chemistry",
    "process dev": "Process Chemistry",
    "chemical development": "Process Chemistry",
    "scale-up": "Process Chemistry",
    "biocatalysis": "Process Chemistry"
}

def normalize_url(url: str) -> str:
    """Strip marketing tracking query parameters and fragments from registration URL."""
    if not url:
        return ""
    try:
        parsed = urlparse(url.strip())
        tracking_params = {
            'utm_source', 'utm_medium', 'utm_campaign', 'utm_term',
            'utm_content', 'ref', 'source', 'trk', 'fbclid', 'gclid',
            'mc_cid', 'mc_eid', 'leadsource'
        }
        qs = parse_qs(parsed.query)
        cleaned_qs = {k: v for k, v in qs.items() if k.lower() not in tracking_params}
        new_query = urlencode(cleaned_qs, doseq=True)
        cleaned_path = parsed.path.rstrip('/')
        return urlunparse((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            cleaned_path,
            '',
            new_query,
            ''
        ))
    except Exception:
        return url.strip()

def normalize_tag(tag: str) -> str:
    """Map informal tag names to canonical taxonomy."""
    t_clean = tag.strip()
    t_lower = t_clean.lower()
    if t_lower in TAG_SYNONYMS:
        return TAG_SYNONYMS[t_lower]
    for valid in VALID_TAGS:
        if t_lower == valid.lower():
            return valid
    return t_clean

def is_valid_tag(tag: str) -> bool:
    """Return True if tag is strictly in the canonical VALID_TAGS list."""
    return tag in VALID_TAGS

def is_past_date(date_str: str, reference_date: Optional[date] = None) -> bool:
    """Check whether a webinar date (YYYY-MM-DD) is in the past."""
    if not date_str:
        return False
    if reference_date is None:
        reference_date = datetime.now().date()
    try:
        parts = [int(p) for p in date_str.split('-')]
        w_date = date(parts[0], parts[1], parts[2])
        return w_date < reference_date
    except Exception:
        return False

def validate_and_clean_webinar(item: Dict[str, Any], reference_date: Optional[date] = None) -> Dict[str, Any]:
    """Validate, standardize, and clean a single webinar dictionary."""
    title = str(item.get("title", "")).strip()
    organiser = str(item.get("organiser", "")).strip()
    speakers = str(item.get("speakers", "")).strip() or "TBC"
    summary = str(item.get("summary", "")).strip()
    url = normalize_url(str(item.get("url", "")))
    
    # Date validation
    raw_date = str(item.get("date", "")).strip()
    date_match = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', raw_date)
    if date_match:
        y, m, d = date_match.groups()
        clean_date = f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    else:
        clean_date = raw_date

    # Time validation / cleaning (normalize spaced or compact hyphen / 'to' to en-dash)
    raw_time = str(item.get("timeLocal", "")).strip() or "TBC"
    time_cleaned = re.sub(r'(\d{1,2}:\d{2})\s*(?:-|to)\s*(\d{1,2}:\d{2})', r'\1–\2', raw_time)
    time_cleaned = time_cleaned.replace(" - ", "–").replace(" to ", "–")

    # Tags normalization
    raw_tags = item.get("tags", [])
    if isinstance(raw_tags, str):
        raw_tags = [t.strip() for t in raw_tags.split(",")]
    cleaned_tags = []
    seen_tags = set()
    for t in raw_tags:
        nt = normalize_tag(str(t))
        if nt and nt not in seen_tags:
            seen_tags.add(nt)
            cleaned_tags.append(nt)
    if not cleaned_tags:
        cleaned_tags = ["Drug Discovery"]

    is_past = is_past_date(clean_date, reference_date)

    return {
        "title": title,
        "organiser": organiser,
        "speakers": speakers,
        "date": clean_date,
        "timeLocal": time_cleaned,
        "summary": summary,
        "url": url,
        "tags": cleaned_tags,
        "status": "past" if is_past else "upcoming"
    }

def parse_london_time_range(time_local: str) -> Optional[Tuple[str, str]]:
    """
    Parse timeLocal (e.g. '14:00', '15:00–16:30', '17:00-18:00') into (HHMMSS, HHMMSS).
    Defaults to 1-hour duration if only start time is provided.
    """
    if not time_local or time_local.upper() == "TBC":
        return None
    m = re.search(r'(\d{1,2}):(\d{2})(?:\s*[–-]\s*(\d{1,2}):(\d{2}))?', time_local)
    if not m:
        return None
    start_h, start_m = int(m.group(1)), int(m.group(2))
    if m.group(3) and m.group(4):
        end_h, end_m = int(m.group(3)), int(m.group(4))
    else:
        end_h = min(start_h + 1, 23)
        end_m = start_m
    return (f"{start_h:02d}{start_m:02d}00", f"{end_h:02d}{end_m:02d}00")

def format_google_calendar_csv_row(webinar: Dict[str, Any]) -> str:
    """
    Produce a CSV row formatted according to Google Calendar CSV specifications:
    Subject, Start Date, Start Time, End Date, End Time, All Day Event, Description, Location, Private
    """
    subject = webinar.get("title", "").replace('"', '""')
    date_iso = webinar.get("date", "") # YYYY-MM-DD
    # Google Calendar CSV prefers MM/DD/YYYY or YYYY-MM-DD
    times = parse_london_time_range(webinar.get("timeLocal", ""))
    
    if times:
        start_time = f"{times[0][:2]}:{times[0][2:4]}"
        end_time = f"{times[1][:2]}:{times[1][2:4]}"
        all_day = "False"
    else:
        start_time = ""
        end_time = ""
        all_day = "True"

    desc_parts = [
        webinar.get("summary", ""),
        f"Speakers: {webinar.get('speakers', 'TBC')}",
        f"Organiser: {webinar.get('organiser', '')}",
        f"Tags: {', '.join(webinar.get('tags', []))}",
        f"Register: {webinar.get('url', '')}",
        "(Times in London local time. Check registration page to confirm.)"
    ]
    description = "\\n".join([p for p in desc_parts if p]).replace('"', '""')
    location = "Online / Webinar"

    return f'"{subject}","{date_iso}","{start_time}","{date_iso}","{end_time}","{all_day}","{description}","{location}","False"'
