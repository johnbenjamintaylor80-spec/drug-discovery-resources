"""
Duplicate detection and auditing for Industrial Placement roles.
"""
import re
from typing import Dict, Any, List, Tuple
from pipeline.schema import normalize_url

def normalize_text_key(text: str) -> str:
    """Strip punctuation and whitespace for fuzzy key comparison."""
    return re.sub(r'[^a-z0-9]', '', str(text).lower())

def are_titles_similar(t1: str, t2: str) -> bool:
    """Checks if two job titles are effectively referring to the same placement role."""
    norm1 = set(re.findall(r'[a-z0-9]+', t1.lower()))
    norm2 = set(re.findall(r'[a-z0-9]+', t2.lower()))
    
    # Remove filler words
    stop = {'undergraduate', 'student', 'placement', 'industrial', 'year', 'in', 'industry', 'internship', 'intern', 'the', 'and', 'for', 'at'}
    s1 = norm1 - stop
    s2 = norm2 - stop
    
    if not s1 or not s2:
        return norm1 == norm2
    
    intersection = s1.intersection(s2)
    union = s1.union(s2)
    jaccard = len(intersection) / len(union) if union else 0.0
    return jaccard >= 0.65 or s1.issubset(s2) or s2.issubset(s1)

def check_duplicate(candidate: Dict[str, Any], existing_roles: List[Dict[str, Any]]) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Checks whether candidate role already exists in existing_roles list.
    Returns:
      (is_duplicate, reason, matched_role_or_none)
    """
    c_url = normalize_url(candidate.get('url', ''))
    c_id = candidate.get('id', '')
    c_company = candidate.get('company', '').strip().lower()
    c_title = candidate.get('title', '').strip().lower()
    c_loc = candidate.get('location', '').strip().lower()

    for r in existing_roles:
        r_url = normalize_url(r.get('url', ''))
        # 1. Exact URL match
        if c_url and r_url and c_url == r_url:
            return (True, f"Exact URL match with '{r.get('company')} - {r.get('title')}'", r)

        # 2. Exact ID match
        if c_id and r.get('id') and c_id == r.get('id'):
            return (True, f"ID collision with '{r.get('id')}'", r)

        # 3. Same company and similar title
        r_comp = r.get('company', '').strip().lower()
        if c_company and r_comp and (c_company in r_comp or r_comp in c_company):
            # If both roles have different non-empty hash fragments on the same portal, they are discrete roles
            c_hash = c_url.split('#', 1)[1] if '#' in c_url else ''
            r_hash = r_url.split('#', 1)[1] if '#' in r_url else ''
            if c_hash and r_hash and c_hash != r_hash:
                continue
            r_title = r.get('title', '').strip().lower()
            if are_titles_similar(c_title, r_title):
                # Also verify location roughly overlaps if both provided
                r_loc = r.get('location', '').strip().lower()
                loc_overlap = not c_loc or not r_loc or any(word in r_loc for word in c_loc.split()) or any(word in c_loc for word in r_loc.split())
                if loc_overlap:
                    return (True, f"Fuzzy match with existing '{r.get('company')} - {r.get('title')}' ({r.get('location')})", r)

    return (False, "No duplicate found", {})

def audit_dataset(roles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Scans an entire dataset and returns a list of duplicate pairs found."""
    duplicates_found = []
    seen_urls = {}
    seen_keys = {}

    for idx, r in enumerate(roles):
        u = normalize_url(r.get('url', ''))
        if u:
            if u in seen_urls:
                duplicates_found.append({
                    'type': 'url',
                    'index': idx,
                    'role': r,
                    'matched_with': seen_urls[u]
                })
            else:
                seen_urls[u] = r

        key = normalize_text_key(r.get('company', '')) + '|' + normalize_text_key(r.get('title', ''))
        if key in seen_keys:
            duplicates_found.append({
                'type': 'company_title',
                'index': idx,
                'role': r,
                'matched_with': seen_keys[key]
            })
        else:
            seen_keys[key] = r

    return duplicates_found
