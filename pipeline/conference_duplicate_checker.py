"""
Duplicate detection and auditing for Drug Discovery & Medicinal Chemistry Conferences.
"""
import re
from typing import Dict, Any, List, Tuple
from pipeline.conference_schema import normalize_url


def normalize_title_tokens(title: str) -> set:
    """Extract significant lowercase word tokens from a conference title."""
    tokens = set(re.findall(r'[a-z0-9]+', str(title).lower()))
    stop_words = {
        'conference', 'symposium', 'meeting', 'workshop', 'congress', 'annual',
        'international', 'european', 'national', 'spring', 'autumn', 'winter',
        'summer', 'the', 'and', 'for', 'with', 'from', 'in', 'on', 'at', 'an',
        'a', 'to', 'of', 'by', 'edition', 'st', 'nd', 'rd', 'th'
    }
    filtered = tokens - stop_words
    return filtered if filtered else tokens


def are_titles_similar(t1: str, t2: str) -> bool:
    """Assess whether two conference titles refer to the same event."""
    s1 = normalize_title_tokens(t1)
    s2 = normalize_title_tokens(t2)
    if not s1 or not s2:
        return t1.strip().lower() == t2.strip().lower()

    intersection = s1.intersection(s2)
    union = s1.union(s2)
    jaccard = len(intersection) / len(union) if union else 0.0

    if jaccard >= 0.65:
        return True
    if len(s1) >= 3 and s1.issubset(s2):
        return True
    if len(s2) >= 3 and s2.issubset(s1):
        return True
    return False


def check_conference_duplicate(
    candidate: Dict[str, Any],
    existing_conferences: List[Dict[str, Any]]
) -> Tuple[bool, str, str, Dict[str, Any]]:
    """
    Check if a candidate conference already exists in existing_conferences.
    Returns:
        (is_duplicate, match_type, reason, matched_conference)
        match_type: 'exact_url' | 'exact_title' | 'fuzzy_title' | 'date_organiser' | 'none'
    """
    c_url = normalize_url(candidate.get('url', ''))
    c_title = (candidate.get('title') or '').strip()
    c_start = (candidate.get('startDate') or '').strip()
    c_org = (candidate.get('organiser') or '').strip().lower()

    GenericUrls = {
        'https://www.rscbmcs.org',
        'https://www.rsc.org/events',
        'https://www.soci.org/events',
        'https://www.efmc.info',
        'https://elrig.org',
        'https://www.ukqsar.org',
        'https://smr.org.uk',
        'https://www.dmdg.org',
        'https://www.scientificupdate.com'
    }

    for item in existing_conferences:
        r_url = normalize_url(item.get('url', ''))
        r_start = (item.get('startDate') or '').strip()
        r_title = (item.get('title') or '').strip()

        # 1. Exact URL match (ignoring generic organisation homepages if titles/dates differ)
        if c_url and r_url and c_url == r_url and c_url not in GenericUrls:
            if c_start and r_start and c_start != r_start and not are_titles_similar(c_title, r_title):
                pass
            else:
                return (True, 'exact_url', f"Exact URL match with '{r_title}' ({r_start})", item)

        # 2. Identical title
        if c_title and r_title and c_title.lower() == r_title.lower():
            return (True, 'exact_title', f"Identical title match with '{r_title}' ({r_start})", item)

        # 3. Fuzzy title match in same year/month or same start date
        if c_title and r_title and are_titles_similar(c_title, r_title):
            if not c_start or not r_start or c_start[:7] == r_start[:7]:
                return (True, 'fuzzy_title', f"High title similarity with '{r_title}' ({r_start})", item)

        # 4. Same Start Date + Same Organiser + keyword overlap
        r_org = (item.get('organiser') or '').strip().lower()
        if c_start and r_start and c_start == r_start:
            if c_org and r_org and (c_org in r_org or r_org in c_org):
                toks1 = normalize_title_tokens(c_title)
                toks2 = normalize_title_tokens(r_title)
                if len(toks1.intersection(toks2)) >= 2:
                    return (True, 'date_organiser', f"Same organiser ({item.get('organiser')}) and start date ({c_start}) with '{r_title}'", item)

    return (False, 'none', "No duplicate found", {})


def audit_conference_dataset(conferences: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Scan a dataset of conferences and report any duplicate pairs."""
    duplicates_found = []
    seen = []
    for idx, c in enumerate(conferences):
        is_dup, m_type, reason, matched = check_conference_duplicate(c, seen)
        if is_dup:
            duplicates_found.append({
                'type': m_type,
                'index': idx,
                'conference': c,
                'matched_with': matched,
                'reason': reason
            })
        else:
            seen.append(c)
    return duplicates_found
