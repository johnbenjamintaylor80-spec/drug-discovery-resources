"""
Duplicate detection and auditing for Drug Discovery Webinars.
"""
import re
from typing import Dict, Any, List, Tuple, Optional
from pipeline.webinar_schema import normalize_url

def normalize_title_tokens(title: str) -> set:
    """Extract significant lowercase word tokens from a webinar title."""
    tokens = set(re.findall(r'[a-z0-9]+', str(title).lower()))
    stop_words = {
        'webinar', 'webcast', 'virtual', 'online', 'series', 'flash', 'talk',
        'talks', 'session', 'roundtable', 'symposium', 'the', 'and', 'for',
        'with', 'from', 'in', 'on', 'at', 'an', 'a', 'to', 'of', 'by', 'part',
        'overview', 'introduction', 'perspectives', 'rsc', 'acs', 'ddw'
    }
    filtered = tokens - stop_words
    return filtered if filtered else tokens

def are_titles_similar(t1: str, t2: str) -> bool:
    """Assess whether two titles describe the same webinar topic/event."""
    s1 = normalize_title_tokens(t1)
    s2 = normalize_title_tokens(t2)
    if not s1 or not s2:
        return t1.strip().lower() == t2.strip().lower()
    
    intersection = s1.intersection(s2)
    union = s1.union(s2)
    jaccard = len(intersection) / len(union) if union else 0.0

    # Strong token overlap or subset match for substantial titles
    if jaccard >= 0.65:
        return True
    if len(s1) >= 3 and s1.issubset(s2):
        return True
    if len(s2) >= 3 and s2.issubset(s1):
        return True
    return False

def check_webinar_duplicate(candidate: Dict[str, Any], existing_webinars: List[Dict[str, Any]]) -> Tuple[bool, str, str, Dict[str, Any]]:
    """
    Check if a candidate webinar already exists in existing_webinars.
    Returns:
        (is_duplicate, match_type, reason, matched_webinar)
        match_type: 'exact_url' | 'exact_title' | 'fuzzy_title' | 'date_organiser' | 'none'
    """
    c_url = normalize_url(candidate.get('url', ''))
    c_title = (candidate.get('title') or '').strip()
    c_date = (candidate.get('date') or '').strip()
    c_org = (candidate.get('organiser') or '').strip().lower()

    for item in existing_webinars:
        r_url = normalize_url(item.get('url', ''))
        r_date = (item.get('date') or '').strip()
        r_title = (item.get('title') or '').strip()

        # 1. Exact URL match
        if c_url and r_url and c_url == r_url:
            # Check if this is a recurring series link with different dates and titles
            if c_date and r_date and c_date != r_date and not are_titles_similar(c_title, r_title):
                # Different session in recurring series - allow it!
                pass
            else:
                return (True, 'exact_url', f"Exact URL match with '{item.get('title')}' ({item.get('date')})", item)

        # 2. Identical title
        if c_title and r_title and c_title.lower() == r_title.lower():
            return (True, 'exact_title', f"Identical title match with '{item.get('title')}' ({item.get('date')})", item)

        # 3. Fuzzy title match
        if c_title and r_title and are_titles_similar(c_title, r_title):
            # If dates match or either is missing, it's definitely the same event
            if not c_date or not r_date or c_date == r_date:
                return (True, 'fuzzy_title', f"High title similarity with '{item.get('title')}' ({item.get('date')})", item)

        # 4. Same Date + Same Organiser + overlapping keywords
        r_org = (item.get('organiser') or '').strip().lower()
        if c_date and r_date and c_date == r_date:
            if c_org and r_org and (c_org in r_org or r_org in c_org):
                # Check if titles share at least 2 significant words
                toks1 = normalize_title_tokens(c_title)
                toks2 = normalize_title_tokens(r_title)
                if len(toks1.intersection(toks2)) >= 2:
                    return (True, 'date_organiser', f"Same organiser ({item.get('organiser')}) and date ({c_date}) with '{item.get('title')}'", item)

    return (False, 'none', "No duplicate found", {})

def audit_webinar_dataset(webinars: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Scan a dataset of webinars and report all duplicate pairs found."""
    duplicates_found = []
    seen_urls = {}
    seen_titles = {}

    for idx, w in enumerate(webinars):
        u = normalize_url(w.get('url', ''))
        w_date = (w.get('date') or '').strip()
        w_title = (w.get('title') or '').strip()

        if u:
            if u in seen_urls:
                prior = seen_urls[u]
                prior_date = (prior.get('date') or '').strip()
                prior_title = (prior.get('title') or '').strip()
                # If same date or similar title, flag as duplicate
                if not w_date or not prior_date or w_date == prior_date or are_titles_similar(w_title, prior_title):
                    duplicates_found.append({
                        'type': 'url',
                        'index': idx,
                        'webinar': w,
                        'matched_with': prior
                    })
            else:
                seen_urls[u] = w

        t_norm = re.sub(r'[^a-z0-9]', '', (w.get('title') or '').lower())
        if t_norm:
            if t_norm in seen_titles:
                duplicates_found.append({
                    'type': 'exact_title',
                    'index': idx,
                    'webinar': w,
                    'matched_with': seen_titles[t_norm]
                })
            else:
                seen_titles[t_norm] = w

    return duplicates_found
