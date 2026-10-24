"""
Schema definition and validation for Chemistry Industrial Placement roles.
"""
import re
from datetime import datetime
from typing import List, Dict, Any

ALLOWED_CATEGORIES = [
    # Chemistry (8)
    "Organic Chemistry",
    "Medicinal Chemistry",
    "Analytical Chemistry",
    "Computational Chemistry",
    "Process Chemistry",
    "Formulation Chemistry",
    "Chemical Biology",
    "Biochemistry & DMPK",
    # New Domains (5)
    "Fine & Speciality Chemicals",
    "Biology",
    "Biologics & Bioprocessing",
    "Data Science & AI",
    "Clinical & Regulatory",
    # Fallback
    "Other Chemistry"
]

def generate_role_id(company: str, title: str, location: str, year: str = "2027") -> str:
    """Create a stable, URL-friendly slug ID for a role."""
    combined = f"{company}-{title}-{location}-{year}"
    slug = re.sub(r'[^a-zA-Z0-9]+', '-', combined.lower()).strip('-')
    return slug[:100]

def normalize_url(url: str) -> str:
    """Strip tracking query parameters and trailing slashes, preserving differentiating hash fragments."""
    if not url:
        return ""
    url = url.strip()
    hash_part = ""
    if '#' in url:
        parts = url.split('#', 1)
        url = parts[0]
        hash_part = '#' + parts[1]
    if '?' in url:
        base, query = url.split('?', 1)
        params = query.split('&')
        clean_params = []
        tracking_prefixes = ('utm_', 'gh_src', 'ref', 'source', 'fbclid', 'gclid', 'trk', 'mid', 'src')
        for p in params:
            key = p.split('=')[0].lower()
            if not any(key.startswith(prefix) for prefix in tracking_prefixes):
                clean_params.append(p)
        url = base + ('?' + '&'.join(clean_params) if clean_params else '')
    return url.rstrip('/') + hash_part

def normalize_category(cat: str) -> str:
    """Maps free-text or AI tags to standardized category names."""
    c = cat.strip().lower()
    for allowed in ALLOWED_CATEGORIES:
        if c == allowed.lower():
            return allowed

    # New domain categories
    if 'fine' in c or 'specialit' in c or 'specialty' in c or 'agrochem' in c or 'crop' in c or 'industrial chem' in c:
        return "Fine & Speciality Chemicals"
    if 'biologic' in c or 'bioprocess' in c or 'ferment' in c or 'protein engineer' in c or 'purification' in c or 'biopharma' in c:
        return "Biologics & Bioprocessing"
    if 'data science' in c or 'ai' in c.split() or 'machine learning' in c or 'statistics' in c or 'statistic' in c or 'digital' in c:
        return "Data Science & AI"
    if 'clinical' in c or 'regulatory' in c or 'trial' in c or 'pharmacovigilance' in c or 'safety' in c:
        return "Clinical & Regulatory"
    if 'cell' in c or 'molecular bio' in c or 'bioscience' in c or 'biology' in c:
        return "Biology"

    # Chemistry categories
    if 'synth' in c or 'organic' in c:
        return "Organic Chemistry"
    if 'med' in c:
        return "Medicinal Chemistry"
    if 'analyt' in c or 'spectro' in c or 'chromat' in c or 'quality' in c:
        return "Analytical Chemistry"
    if 'comput' in c or 'in silico' in c or 'chemoinform' in c or 'cheminform' in c or 'cadd' in c or 'modelling' in c:
        return "Computational Chemistry"
    if 'process' in c or 'scale' in c or 'manufactur' in c or 'development' in c:
        return "Process Chemistry"
    if 'formulat' in c or 'drug product' in c:
        return "Formulation Chemistry"
    if 'chem bio' in c or 'chemical biology' in c or 'bioconjug' in c:
        return "Chemical Biology"
    if 'dmpk' in c or 'adme' in c or 'bioanal' in c or 'biochem' in c or 'pharmacokin' in c:
        return "Biochemistry & DMPK"
    return "Other Chemistry"

def validate_and_clean_role(role: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validates a placement role dictionary and cleans fields to match the exact schema:
    - Company, title, location, url
    - categories (list of valid names)
    - exactly 2 role bullets
    - exactly 2 requirements bullets
    - standardized date_posted, closing_date, region, status
    """
    company = str(role.get('company', '')).strip()
    title = str(role.get('title', '')).strip()
    if not company:
        raise ValueError("Company is required")
    if not title:
        raise ValueError("Job title is required")

    location = str(role.get('location', 'UK')).strip()
    url = normalize_url(str(role.get('url', '')))

    # Categories
    raw_cats = role.get('categories', [])
    if isinstance(raw_cats, str):
        raw_cats = [c.strip() for c in re.split(r'[,;/]', raw_cats) if c.strip()]
    cleaned_cats = []
    for c in raw_cats:
        norm = normalize_category(c)
        if norm not in cleaned_cats:
            cleaned_cats.append(norm)
    if not cleaned_cats:
        cleaned_cats = ["Organic Chemistry"]

    # Ensure 2 role bullets
    raw_rb = role.get('role_bullets', [])
    if isinstance(raw_rb, str):
        raw_rb = [b.strip() for b in raw_rb.split('\n') if b.strip()]
    clean_rb = [re.sub(r'^[•\-\*\d\.]+\s*', '', str(b)).strip() for b in raw_rb if str(b).strip()]
    if len(clean_rb) == 0:
        clean_rb = [
            f"Contribute to laboratory synthesis and drug discovery projects at {company}.",
            "Operate analytical instrumentation and collaborate with multidisciplinary research teams."
        ]
    elif len(clean_rb) == 1:
        clean_rb.append("Collaborate with senior scientists to analyse experimental data and present project outcomes.")
    elif len(clean_rb) > 2:
        clean_rb = clean_rb[:2]

    # Ensure 2 requirement bullets
    raw_qb = role.get('requirements_bullets', [])
    if isinstance(raw_qb, str):
        raw_qb = [b.strip() for b in raw_qb.split('\n') if b.strip()]
    clean_qb = [re.sub(r'^[•\-\*\d\.]+\s*', '', str(b)).strip() for b in raw_qb if str(b).strip()]
    if len(clean_qb) == 0:
        clean_qb = [
            "Undergraduate student currently enrolled in a Chemistry (BSc/MChem) degree with 2027/28 sandwich year.",
            "Strong foundational laboratory skills, self-motivation, and enthusiasm for pharmaceutical sciences."
        ]
    elif len(clean_qb) == 1:
        clean_qb.append("Demonstrated commitment to lab safety, critical thinking, and teamwork.")
    elif len(clean_qb) > 2:
        clean_qb = clean_qb[:2]

    # Dates
    date_posted = str(role.get('date_posted', datetime.today().strftime('%Y-%m-%d'))).strip()
    closing_date = str(role.get('closing_date', 'Rolling / Ongoing')).strip()

    # Determine status
    status = role.get('status')
    if not status:
        if closing_date and closing_date not in ('Rolling / Ongoing', 'Ongoing', 'Unknown', 'N/A'):
            try:
                c_date = datetime.strptime(closing_date[:10], '%Y-%m-%d').date()
                if c_date < datetime.today().date():
                    status = 'expired'
                else:
                    status = 'active'
            except ValueError:
                status = 'active'
        else:
            status = 'active'

    # Region inference
    region = role.get('region', '')
    if not region:
        loc_lower = location.lower()
        if any(w in loc_lower for w in ['cambridge', 'stevenage', 'ware', 'saffron', 'harlow', 'norwich', 'royston', 'hoddesdon']):
            region = 'East of England'
        elif any(w in loc_lower for w in ['macclesfield', 'manchester', 'cheshire', 'alderley', 'liverpool']):
            region = 'North West'
        elif any(w in loc_lower for w in ['london', 'uxbridge', 'white city']):
            region = 'London'
        elif any(w in loc_lower for w in ['oxford', 'abingdon', 'sandwich', 'slough', 'windlesham', 'reading', 'didcot', 'milton park']):
            region = 'South East'
        elif any(w in loc_lower for w in ['nottingham', 'birmingham', 'charnwood', 'leicester', 'loughborough']):
            region = 'Midlands'
        elif any(w in loc_lower for w in ['scotland', 'glasgow', 'edinburgh', 'dundee', 'aberdeen']):
            region = 'Scotland'
        elif any(w in loc_lower for w in ['wales', 'cardiff', 'swansea']):
            region = 'Wales'
        elif any(w in loc_lower for w in ['belfast', 'craigavon', 'northern ireland']):
            region = 'Northern Ireland'
        elif any(w in loc_lower for w in ['york', 'leeds', 'sheffield', 'newcastle', 'durham']):
            region = 'North of England'
        else:
            region = 'UK Wide'

    role_id = role.get('id') or generate_role_id(company, title, location)

    return {
        'id': role_id,
        'company': company,
        'title': title,
        'categories': cleaned_cats,
        'location': location,
        'city': role.get('city') or location.split(',')[0].strip(),
        'region': region,
        'date_posted': date_posted,
        'closing_date': closing_date,
        'url': url,
        'role_bullets': clean_rb,
        'requirements_bullets': clean_qb,
        'salary': role.get('salary', 'Competitive placement stipend'),
        'placement_year': role.get('placement_year', '2027/28'),
        'duration': role.get('duration', '12 months'),
        'status': status
    }

def is_valid_future_closing_date(closing_date: str) -> bool:
    """Verifies that a closing date is explicitly listed and in the future."""
    if not closing_date:
        return False
    cd_lower = closing_date.lower().strip()
    if any(kw in cd_lower for kw in ['rolling', 'ongoing', 'unknown', 'n/a']):
        return False
    try:
        c_date = datetime.strptime(closing_date[:10], '%Y-%m-%d').date()
        return c_date > datetime.today().date()
    except ValueError:
        return False
