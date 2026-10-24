"""
Ingestion module for roles received via email, alerts, or raw text input.
"""
import os
import re
import json
import email
from email import policy
from typing import List, Dict, Any, Tuple
from pipeline.scraper import scrape_and_distill
from pipeline.duplicate_checker import check_duplicate
from pipeline.schema import validate_and_clean_role

def extract_urls_from_text(text: str) -> List[str]:
    """Find all HTTP/HTTPS URLs from raw text, filtering out standard tracking noise."""
    urls = re.findall(r'https?://[^\s<>"\')]+', text)
    cleaned = []
    for u in urls:
        u_strip = u.rstrip('.,;:')
        if not any(bad in u_strip.lower() for bad in ['unsubscribe', 'privacy', 'facebook.com', 'twitter.com', 'instagram.com']):
            if u_strip not in cleaned:
                cleaned.append(u_strip)
    return cleaned

def parse_eml_file(file_path: str) -> Tuple[str, List[str]]:
    """Parse an .eml email file, extracting subject, plain text body, and links."""
    with open(file_path, 'rb') as f:
        msg = email.message_from_binary_file(f, policy=policy.default)
    
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            cdispo = str(part.get('Content-Disposition'))
            if ctype == 'text/plain' and 'attachment' not in cdispo:
                body += part.get_payload(decode=True).decode('utf-8', errors='replace')
    else:
        body = msg.get_payload(decode=True).decode('utf-8', errors='replace')

    urls = extract_urls_from_text(body)
    return body, urls

def ingest_from_email_or_text(
    input_text: str = "",
    file_path: str = "",
    staging_path: str = "placements_staging.json",
    live_path: str = "placements.json"
) -> Dict[str, Any]:
    """
    Ingests job URLs or descriptions from raw text or an email file into staging.
    Runs duplicate checks against both live and staging, and stages new roles for curation.
    """
    if file_path and os.path.exists(file_path):
        if file_path.endswith('.eml'):
            body, urls = parse_eml_file(file_path)
        else:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                body = f.read()
            urls = extract_urls_from_text(body)
    else:
        body = input_text
        urls = extract_urls_from_text(body)

    staging_roles = []
    if os.path.exists(staging_path):
        with open(staging_path, 'r', encoding='utf-8') as f:
            staging_roles = json.load(f)

    live_roles = []
    if os.path.exists(live_path):
        with open(live_path, 'r', encoding='utf-8') as f:
            live_roles = json.load(f)

    all_known = live_roles + staging_roles
    added = []
    duplicates = []
    errors = []

    # If explicit URLs are found, scrape them
    if urls:
        print(f"Found {len(urls)} URLs in input.")
        for u in urls:
            try:
                # Quick URL duplicate check
                is_dup, reason, matched = check_duplicate({'url': u}, all_known)
                if is_dup:
                    duplicates.append({'url': u, 'reason': reason})
                    continue

                role = scrape_and_distill(u, raw_text_fallback=body)
                role['status'] = 'pending_review'
                is_dup2, reason2, _ = check_duplicate(role, all_known)
                if is_dup2:
                    duplicates.append({'url': u, 'reason': reason2})
                    continue

                added.append(role)
                staging_roles.append(role)
                all_known.append(role)
                print(f"Staged role for review: {role['company']} - {role['title']}")
            except Exception as e:
                errors.append({'url': u, 'error': str(e)})

    # If no URL was found but body text looks like a complete job posting
    elif len(body.strip()) > 100:
        print("No URL found; attempting to distill directly from raw text...")
        try:
            role = scrape_and_distill(url="", raw_text_fallback=body)
            role['status'] = 'pending_review'
            is_dup, reason, _ = check_duplicate(role, all_known)
            if is_dup:
                duplicates.append({'reason': reason})
            else:
                added.append(role)
                staging_roles.append(role)
                all_known.append(role)
                print(f"Staged role from text: {role['company']} - {role['title']}")
        except Exception as e:
            errors.append({'error': str(e)})

    if added:
        with open(staging_path, 'w', encoding='utf-8') as f:
            json.dump(staging_roles, f, indent=2)

    return {
        'added_count': len(added),
        'duplicate_count': len(duplicates),
        'error_count': len(errors),
        'added': added,
        'duplicates': duplicates,
        'errors': errors
    }
