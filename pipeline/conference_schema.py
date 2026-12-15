"""
Schema validation, normalization, cost-bucket classification, and export utilities
for Drug Discovery & Medicinal Chemistry Conferences.
"""
import re
from datetime import datetime, date, timedelta
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from typing import Dict, Any, List, Optional, Tuple

VALID_CATEGORIES = [
    "Medicinal Chemistry",
    "Organic Chemistry",
    "Computational Chemistry",
    "Process Chemistry",
    "DMPK",
    "Biochemistry",
    "Biophysics",
    "Structural Biology",
    "Cheminformatics",
    "AI",
    "Drug Discovery",
    "Chemical Biology",
    "Protein Degradation",
    "Peptides & Macrocycles",
    "Fragment-Based Drug Design",
    "HTE & Automation",
    "ADC & Bioconjugates",
    "Oncology",
    "Neuroscience",
    "Careers & Early Career"
]

CATEGORY_SYNONYMS = {
    "med chem": "Medicinal Chemistry",
    "medchem": "Medicinal Chemistry",
    "medicinal chemistry": "Medicinal Chemistry",
    "organic chemistry": "Organic Chemistry",
    "organic synthesis": "Organic Chemistry",
    "synthetic chemistry": "Organic Chemistry",
    "synthesis": "Organic Chemistry",
    "heterocyclic chemistry": "Organic Chemistry",
    "catalysis": "Organic Chemistry",
    "computational chemistry": "Computational Chemistry",
    "comp chem": "Computational Chemistry",
    "cadd": "Computational Chemistry",
    "molecular modelling": "Computational Chemistry",
    "molecular modeling": "Computational Chemistry",
    "process chemistry": "Process Chemistry",
    "process development": "Process Chemistry",
    "chemical development": "Process Chemistry",
    "scale-up": "Process Chemistry",
    "oprd": "Process Chemistry",
    "biocatalysis": "Process Chemistry",
    "dmpk": "DMPK",
    "adme": "DMPK",
    "admet": "DMPK",
    "pharmacokinetics": "DMPK",
    "drug metabolism": "DMPK",
    "biochem": "Biochemistry",
    "biochemistry": "Biochemistry",
    "protein science": "Biochemistry",
    "protein sciences": "Biochemistry",
    "biophys": "Biophysics",
    "biophysics": "Biophysics",
    "structural biology": "Structural Biology",
    "cryo-em": "Structural Biology",
    "crystallography": "Structural Biology",
    "cheminformatics": "Cheminformatics",
    "chemoinformatics": "Cheminformatics",
    "qsar": "Cheminformatics",
    "ai": "AI",
    "artificial intelligence": "AI",
    "machine learning": "AI",
    "ai/ml": "AI",
    "ml": "AI",
    "digital chemistry": "AI",
    "drug discovery": "Drug Discovery",
    "general drug discovery": "Drug Discovery",
    "chemical biology": "Chemical Biology",
    "chem bio": "Chemical Biology",
    "protac": "Protein Degradation",
    "protacs": "Protein Degradation",
    "tpd": "Protein Degradation",
    "targeted protein degradation": "Protein Degradation",
    "molecular glues": "Protein Degradation",
    "protein degradation": "Protein Degradation",
    "peptides": "Peptides & Macrocycles",
    "macrocycles": "Peptides & Macrocycles",
    "peptides & macrocycles": "Peptides & Macrocycles",
    "fbdd": "Fragment-Based Drug Design",
    "fragments": "Fragment-Based Drug Design",
    "fragment-based drug design": "Fragment-Based Drug Design",
    "hte": "HTE & Automation",
    "automation": "HTE & Automation",
    "lab automation": "HTE & Automation",
    "high-throughput": "HTE & Automation",
    "screening": "HTE & Automation",
    "adc": "ADC & Bioconjugates",
    "adcs": "ADC & Bioconjugates",
    "antibody-drug conjugates": "ADC & Bioconjugates",
    "bioconjugates": "ADC & Bioconjugates",
    "oncology": "Oncology",
    "neuroscience": "Neuroscience",
    "cns": "Neuroscience",
    "careers": "Careers & Early Career",
    "early career": "Careers & Early Career",
    "postgraduate": "Careers & Early Career"
}

VALID_COST_BUCKETS = [
    "Free",
    "Under £250",
    "£250–£600",
    "£600–£1,200",
    "£1,200+",
    "TBA"
]

COUNTRY_ALIASES = {
    "united kingdom": "UK",
    "england": "UK",
    "scotland": "UK",
    "wales": "UK",
    "northern ireland": "UK",
    "great britain": "UK",
    "gb": "UK",
    "u.k.": "UK",
    "uk": "UK",
    "republic of ireland": "Ireland",
    "ireland": "Ireland",
    "united states": "USA",
    "united states of america": "USA",
    "u.s.": "USA",
    "u.s.a.": "USA",
    "us": "USA",
    "usa": "USA",
    "the netherlands": "Netherlands",
    "holland": "Netherlands",
    "czech republic": "Czechia",
    "virtual": "Online",
    "online": "Online",
    "tbc": "TBA",
    "tba": "TBA"
}


def normalize_url(url: str) -> str:
    """Strip marketing tracking query parameters and trailing slashes from URL."""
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
        # Preserve trailing slashes on directory-style paths (e.g. /events/conformationaldesign27/)
        cleaned_path = parsed.path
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


def is_generic_homepage_url(url: str) -> bool:
    """
    Return True if the URL is a bare organisation homepage or generic top-level
    events index rather than a specific conference/event page.
    Wait: Dedicated single-conference domains (like efmc-ismc.org, rict2027.org,
    drugdiscoverychemistry.com, medchemfrontiers.org, eurochembio2027.org) ARE specific!
    """
    if not url:
        return True
    dedicated_domains = {
        "efmc-ismc.org", "www.efmc-ismc.org",
        "efmc-asmc.org", "www.efmc-asmc.org",
        "efmc-ymcs.org", "www.efmc-ymcs.org",
        "enamine-conferences.org", "www.enamine-conferences.org",
        "drugdiscoverychemistry.com", "www.drugdiscoverychemistry.com",
        "medchemfrontiers.org", "www.medchemfrontiers.org",
        "rict2027.org", "www.rict2027.org",
        "eurochembio2027.org", "www.eurochembio2027.org",
        "c-inf.net", "www.c-inf.net"
    }
    try:
        parsed = urlparse(url.strip())
        host = parsed.netloc.lower()
        path = parsed.path.strip("/")
        if host in dedicated_domains:
            return False
        if not path and not parsed.query:
            return True
        if path.lower() in ("events", "meetings", "events/all-events.html", "events/find-an-event"):
            return True
        return False
    except Exception:
        return True


def normalize_category(cat: str) -> str:
    """Map informal category names to canonical taxonomy."""
    c_clean = str(cat).strip()
    c_lower = c_clean.lower()
    if c_lower in CATEGORY_SYNONYMS:
        return CATEGORY_SYNONYMS[c_lower]
    for valid in VALID_CATEGORIES:
        if c_lower == valid.lower():
            return valid
    return c_clean


def normalize_country(country: str, location: str = "") -> str:
    """Normalize country name (e.g. 'United Kingdom' -> 'UK')."""
    c_clean = str(country or "").strip()
    if not c_clean and location and location.upper() not in ("TBA", "TBC"):
        parts = [p.strip() for p in location.split(",") if p.strip()]
        if parts:
            c_clean = parts[-1]
    c_lower = c_clean.lower()
    if c_lower in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[c_lower]
    return c_clean or "UK"


def normalize_hybrid(val: Any) -> str:
    """Normalize hybrid indicator to 'Y', 'N', or 'TBA'."""
    if isinstance(val, bool):
        return "Y" if val else "N"
    s = str(val or "").strip().upper()
    if s in ("TBA", "TBC"):
        return "TBA"
    if s in ("Y", "YES", "TRUE", "1", "HYBRID", "ONLINE"):
        return "Y"
    return "N"


def infer_cost_bucket(cost_str: str, explicit_bucket: str = "") -> str:
    """
    Infer standard registration cost bucket from free-text cost string.
    Buckets: 'Free' | 'Under £250' | '£250–£600' | '£600–£1,200' | '£1,200+' | 'TBA'
    """
    if explicit_bucket == "TBC":
        explicit_bucket = "TBA"
    if explicit_bucket in VALID_COST_BUCKETS:
        return explicit_bucket

    s = str(cost_str or "").strip()
    s_lower = s.lower()
    if not s or s_lower in ("tba", "tbc", "unknown", "n/a", "pending") or s_lower.startswith("tba") or s_lower.startswith("tbc"):
        return "TBA"
    if "free" in s_lower or s in ("£0", "$0", "€0", "0"):
        return "Free"

    matches = re.findall(r'([£$€]|CHF|GBP|EUR|USD)?\s*(\d[\d,]*(?:\.\d+)?)', s, re.IGNORECASE)
    if not matches:
        return "TBA"

    gbp_values = []
    for curr, num_str in matches:
        try:
            val = float(num_str.replace(",", ""))
        except ValueError:
            continue
        if not curr and val in (2025, 2026, 2027, 2028):
            continue
        curr_u = (curr or "£").upper()
        if curr_u in ("€", "EUR"):
            gbp_val = val * 0.85
        elif curr_u in ("$", "USD"):
            gbp_val = val * 0.78
        elif curr_u == "CHF":
            gbp_val = val * 0.88
        else:
            gbp_val = val
        gbp_values.append(gbp_val)

    if not gbp_values:
        return "TBA"

    ref_price = sum(gbp_values) / len(gbp_values)
    if ref_price <= 0:
        return "Free"
    elif ref_price < 250:
        return "Under £250"
    elif ref_price <= 600:
        return "£250–£600"
    elif ref_price <= 1200:
        return "£600–£1,200"
    else:
        return "£1,200+"


def clean_iso_date(raw_date: str) -> str:
    """Normalize a date string to YYYY-MM-DD (or preserve 'TBA' / 'YYYY-MM (TBA)')."""
    raw = str(raw_date or "").strip()
    if not raw or raw.upper() in ("TBA", "TBC"):
        return "TBA"
    m = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', raw)
    if m:
        y, mo, d = m.groups()
        return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return raw


def is_past_conference(start_date: str, end_date: str = "", reference_date: Optional[date] = None) -> bool:
    """Check whether a conference has concluded (endDate < today)."""
    if reference_date is None:
        reference_date = datetime.now().date()
    check_str = (end_date or start_date or "").strip()
    if not check_str or check_str.upper() in ("TBA", "TBC"):
        return False
    try:
        parts = [int(p) for p in check_str.split('-')]
        c_date = date(parts[0], parts[1], parts[2])
        return c_date < reference_date
    except Exception:
        return False


def validate_and_clean_conference(item: Dict[str, Any], reference_date: Optional[date] = None) -> Dict[str, Any]:
    """Validate, standardize, and clean a single conference dictionary."""
    title = str(item.get("title", "")).strip()
    organiser = str(item.get("organiser") or item.get("organizer") or "").strip() or "TBA"
    location = str(item.get("location", "")).strip() or "TBA"
    if location.upper() == "TBC":
        location = "TBA"
    country = normalize_country(item.get("country", ""), location)
    hybrid = normalize_hybrid(item.get("hybrid", "N"))
    description = str(item.get("description") or item.get("summary") or "").strip()

    raw_cost = str(item.get("cost", "TBA")).strip() or "TBA"
    if raw_cost.upper() == "TBC":
        raw_cost = "TBA"
    cost_bucket = infer_cost_bucket(raw_cost, str(item.get("costBucket", "")).strip())
    url = normalize_url(str(item.get("url", "")))

    start_date = clean_iso_date(item.get("startDate") or item.get("date") or "")
    end_date = clean_iso_date(item.get("endDate") or start_date)
    if not end_date and start_date:
        end_date = start_date
    if start_date != "TBA" and end_date != "TBA" and end_date < start_date:
        end_date = start_date

    # Categories normalization
    raw_cats = item.get("categories") or item.get("category") or item.get("tags") or []
    if isinstance(raw_cats, str):
        raw_cats = [c.strip() for c in re.split(r'[,;]', raw_cats) if c.strip()]
    cleaned_cats = []
    seen_cats = set()
    for c in raw_cats:
        nc = normalize_category(str(c))
        if nc and nc not in seen_cats:
            seen_cats.add(nc)
            cleaned_cats.append(nc)
    if not cleaned_cats:
        cleaned_cats = ["Medicinal Chemistry", "Drug Discovery"]

    is_past = is_past_conference(start_date, end_date, reference_date)

    return {
        "startDate": start_date,
        "endDate": end_date,
        "title": title,
        "organiser": organiser,
        "location": location,
        "categories": cleaned_cats,
        "country": country,
        "hybrid": hybrid,
        "description": description,
        "cost": raw_cost,
        "costBucket": cost_bucket,
        "url": url,
        "status": "past" if is_past else "upcoming"
    }


def format_google_calendar_csv_row(conf: Dict[str, Any]) -> str:
    """
    Produce a CSV row formatted for Google Calendar CSV import:
    Subject, Start Date, Start Time, End Date, End Time, All Day Event, Description, Location, Private
    """
    subject = conf.get("title", "").replace('"', '""')
    start_iso = conf.get("startDate", "")
    end_iso = conf.get("endDate") or start_iso

    desc_parts = [
        conf.get("description", ""),
        f"Organiser: {conf.get('organiser', '')}",
        f"Categories: {', '.join(conf.get('categories', []))}",
        f"Hybrid: {conf.get('hybrid', 'N')} | Cost: {conf.get('cost', 'TBA')}",
        f"Website / Registration: {conf.get('url', '')}"
    ]
    description = "\\n".join([p for p in desc_parts if p]).replace('"', '""')
    loc_str = f"{conf.get('location', '')}, {conf.get('country', '')}".strip(", ").replace('"', '""')

    return f'"{subject}","{start_iso}","","{end_iso}","","True","{description}","{loc_str}","False"'
