"""
Automated daily scanner for new UK Chemistry Industrial Placements (2027/28).
Leverages web search queries and the 306-employer database to discover new roles.
"""
import os
import json
import re
import urllib.request
import urllib.parse
from typing import List, Dict, Any
from pipeline.schema import normalize_url, validate_and_clean_role
from pipeline.duplicate_checker import check_duplicate
from pipeline.scraper import scrape_and_distill

SEARCH_QUERIES = [
    '"Industrial Placement" "Chemistry" 2027 UK',
    '"Undergraduate Placement" "Chemistry" 2027 UK',
    '"Year in Industry" "Chemistry" 2027 UK',
    '"Medicinal Chemistry" "Placement" 2027 UK',
    '"Synthetic Chemistry" "Placement" 2027 UK',
    '"Analytical Chemistry" "Industrial Placement" 2027'
]

def search_duckduckgo(query: str, max_results: int = 10) -> List[str]:
    """Search DuckDuckGo HTML without external dependencies."""
    urls = []
    try:
        q = urllib.parse.quote_plus(query)
        req_url = f"https://html.duckduckgo.com/html/?q={q}"
        req = urllib.request.Request(
            req_url,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            }
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            html = resp.read().decode('utf-8', errors='ignore')
            # Extract result links
            # Duckduckgo links are often formatted like //duckduckgo.com/l/?uddg=...
            matches = re.findall(r'uddg=([^&"\']+)', html)
            for m in matches:
                target = urllib.parse.unquote(m)
                if target.startswith('http') and not any(bad in target.lower() for bad in ['duckduckgo', 'youtube', 'wikipedia', 'facebook', 'twitter']):
                    urls.append(target)
            # Direct href matches
            raw_links = re.findall(r'href="(https?://[^"]+)"', html)
            for link in raw_links:
                if not any(bad in link.lower() for bad in ['duckduckgo', 'yandex', 'bing', 'google']):
                    urls.append(link)
    except Exception as e:
        print(f"Web search query failed for '{query}': {e}")
    
    # Filter to relevant job or placement links
    relevant = []
    for u in urls:
        u_norm = normalize_url(u)
        u_low = u_norm.lower()
        if any(kw in u_low for kw in ['job', 'career', 'placement', 'intern', 'workday', 'greenhouse', 'vacancy']):
            if u_norm not in relevant:
                relevant.append(u_norm)
    return relevant[:max_results]

def run_daily_scan(
    staging_path: str = "placements_staging.json",
    live_path: str = "placements.json",
    dry_run: bool = False
) -> Dict[str, Any]:
    """
    Executes daily placement search into staging queue for manual curation.
    Checks duplicates against both published live roles and pending staging roles.
    """
    staging_roles = []
    if os.path.exists(staging_path):
        with open(staging_path, 'r', encoding='utf-8') as f:
            staging_roles = json.load(f)

    live_roles = []
    if os.path.exists(live_path):
        with open(live_path, 'r', encoding='utf-8') as f:
            live_roles = json.load(f)

    all_known_roles = live_roles + staging_roles
    print(f"Starting daily placement scan. Loaded {len(staging_roles)} staged roles, {len(live_roles)} live roles.")
    discovered_urls = []

    for query in SEARCH_QUERIES:
        print(f"Scanning query: {query}...")
        found = search_duckduckgo(query, max_results=5)
        for u in found:
            if u not in discovered_urls:
                discovered_urls.append(u)

    print(f"Found {len(discovered_urls)} candidate URLs across queries.")

    added = []
    duplicates_skipped = 0
    errors = 0

    for url in discovered_urls:
        dummy_candidate = {'url': url}
        is_dup, reason, _ = check_duplicate(dummy_candidate, all_known_roles)
        if is_dup:
            duplicates_skipped += 1
            continue

        try:
            print(f"Scraping new candidate role from {url}...")
            role = scrape_and_distill(url)
            role['status'] = 'pending_review'
            is_dup2, reason2, _ = check_duplicate(role, all_known_roles)
            if is_dup2:
                print(f"Skipping duplicate: {reason2}")
                duplicates_skipped += 1
                continue

            added.append(role)
            staging_roles.append(role)
            all_known_roles.append(role)
            print(f"Successfully staged for review: {role['company']} - {role['title']}")
        except Exception as e:
            print(f"Error scraping {url}: {e}")
            errors += 1

    if added and not dry_run:
        with open(staging_path, 'w', encoding='utf-8') as f:
            json.dump(staging_roles, f, indent=2)
        print(f"Saved {len(staging_roles)} staged roles to {staging_path}.")

    summary = {
        "staging_total": len(staging_roles),
        "live_total": len(live_roles),
        "candidates_found": len(discovered_urls),
        "new_roles_staged": len(added),
        "duplicates_skipped": duplicates_skipped,
        "errors": errors,
        "staged_roles": [{"company": r["company"], "title": r["title"]} for r in added]
    }
    return summary
