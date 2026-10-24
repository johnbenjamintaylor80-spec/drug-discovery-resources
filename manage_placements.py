#!/usr/bin/env python3
"""
CLI tool for managing Chemistry Industrial Placements.
Includes Curation and Screening Workflow:
  - Discovered or ingested roles go to STAGING first
  - Verified roles are APPROVED to LIVE public placements.json
"""
import os
import sys
import json
import argparse
from datetime import datetime

from pipeline.schema import validate_and_clean_role, is_valid_future_closing_date
from pipeline.scraper import scrape_and_distill
from pipeline.duplicate_checker import check_duplicate, audit_dataset
from pipeline.daily_scanner import run_daily_scan
from pipeline.email_ingest import ingest_from_email_or_text

DATA_FILE = "placements.json"
STAGING_FILE = "placements_staging.json"

def sync_html_embedded_data(roles):
    """Keep embedded dataset in placements.html updated for offline/file:/// opening."""
    html_file = "placements.html"
    if not os.path.exists(html_file):
        return
    with open(html_file, "r", encoding="utf-8") as f:
        html = f.read()
    start_tag = "const EMBEDDED_PLACEMENTS = "
    end_tag = ";\n\n// Load dataset"
    s_idx = html.find(start_tag)
    if s_idx != -1:
        e_idx = html.find(end_tag, s_idx)
        if e_idx != -1:
            new_block = start_tag + json.dumps(roles, indent=2)
            html = html[:s_idx] + new_block + html[e_idx:]
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(html)

def load_file(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except Exception:
            return []

def save_file(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def cmd_add(args):
    """Add a role to staging (or directly to live if --publish)."""
    live_roles = load_file(DATA_FILE)
    staging_roles = load_file(STAGING_FILE)
    all_roles = live_roles + staging_roles

    url = args.url.strip()
    print(f"Fetching and distilling job details from: {url}")
    try:
        role = scrape_and_distill(url)
    except Exception as e:
        print(f"Error extracting role: {e}")
        sys.exit(1)

    is_dup, reason, matched = check_duplicate(role, all_roles)
    if is_dup:
        print(f"\n[DUPLICATE DETECTED] {reason}")
        if not args.force:
            print("Role was not added. Use --force to override.")
            return

    if args.publish:
        c_date_str = role.get('closing_date', '')
        if not is_valid_future_closing_date(c_date_str):
            print(f"\n[REJECTED FOR LIVE] Closing date '{c_date_str}' is rolling, missing, or in the past.")
            print("Only active roles with a listed future closing date can be published.")
            return

        role['status'] = 'active'
        live_roles.append(role)
        save_file(DATA_FILE, live_roles)
        sync_html_embedded_data(live_roles)
        print(f"\n[PUBLISHED DIRECTLY TO LIVE] {role['company']} - {role['title']}")
    else:
        role['status'] = 'pending_review'
        staging_roles.append(role)
        save_file(STAGING_FILE, staging_roles)
        print(f"\n[STAGED FOR REVIEW] Added to {STAGING_FILE}:")
        print(f"  ID:           {role['id']}")
        print(f"  Company:      {role['company']}")
        print(f"  Title:        {role['title']}")
        print(f"  URL:          {role['url']}")
        print("Run 'python manage_placements.py approve <id>' or use curate.html to publish to public site.")

def cmd_scan(args):
    """Execute automated daily scan into staging queue."""
    print("Initiating automated web search scan into staging queue...")
    summary = run_daily_scan(staging_path=STAGING_FILE, live_path=DATA_FILE, dry_run=args.dry_run)
    print("\nScan completed:")
    print(f"  Candidates found:      {summary['candidates_found']}")
    print(f"  New roles staged:      {summary['new_roles_staged']}")
    print(f"  Duplicates skipped:    {summary['duplicates_skipped']}")
    print(f"  Errors:                {summary['errors']}")
    print(f"  Total roles in Staging:{summary['staging_total']}")
    print(f"  Total live roles:      {summary['live_total']}")

def cmd_ingest(args):
    """Ingest role from email or raw text into staging."""
    res = ingest_from_email_or_text(
        input_text=args.text or "",
        file_path=args.file or "",
        staging_path=STAGING_FILE,
        live_path=DATA_FILE
    )
    print("\nIngestion Summary (Saved to Staging):")
    print(f"  Added to staging: {res['added_count']}")
    print(f"  Duplicates:       {res['duplicate_count']}")
    print(f"  Errors:           {res['error_count']}")
    for d in res['duplicates']:
        print(f"    - Duplicate: {d.get('reason', d.get('url'))}")

def cmd_staging(args):
    """List all candidate roles currently pending curation review in staging."""
    staging = load_file(STAGING_FILE)
    if not staging:
        print("Staging queue is empty! No roles pending review.")
        return
    print(f"\n--- Staging Review Queue ({len(staging)} pending roles) ---")
    for idx, r in enumerate(staging, 1):
        print(f"\n[{idx}] {r.get('company')} — {r.get('title')}")
        print(f"    ID:       {r.get('id')}")
        print(f"    Location: {r.get('location')} ({r.get('region')})")
        print(f"    URL:      {r.get('url')}")
        print(f"    Closes:   {r.get('closing_date')}")
        print(f"    Bullets:  - {r.get('role_bullets', [''])[0]}")

def cmd_approve(args):
    """Approve a role from staging and publish it to the live public site."""
    staging = load_file(STAGING_FILE)
    live = load_file(DATA_FILE)

    target_id = args.id.strip()
    matched = None
    remaining_staging = []
    for r in staging:
        if r.get('id') == target_id or target_id in r.get('url', ''):
            matched = r
        else:
            remaining_staging.append(r)

    if not matched:
        print(f"[ERROR] Could not find role '{target_id}' in staging.")
        return

    c_date_str = matched.get('closing_date', '')
    if not is_valid_future_closing_date(c_date_str):
        print(f"[REJECTED] Cannot publish to live site: closing date '{c_date_str}' is rolling, missing, or in the past.")
        print("Only active roles with an explicitly listed future closing date can be published.")
        if not args.force:
            return

    # Check duplicate in live
    is_dup, reason, _ = check_duplicate(matched, live)
    if is_dup and not args.force:
        print(f"[ALERT] Duplicate in live dataset: {reason}. Use --force to publish anyway.")
        return

    matched['status'] = 'active'
    live.append(matched)
    save_file(DATA_FILE, live)
    save_file(STAGING_FILE, remaining_staging)
    sync_html_embedded_data(live)
    print(f"[APPROVED & PUBLISHED] '{matched['company']} - {matched['title']}' is now live!")

def cmd_reject(args):
    """Discard a phantom or irrelevant role from staging."""
    staging = load_file(STAGING_FILE)
    target_id = args.id.strip()
    initial_len = len(staging)
    filtered = [r for r in staging if r.get('id') != target_id and target_id not in r.get('url', '')]
    if len(filtered) == initial_len:
        print(f"[ERROR] Could not find role '{target_id}' in staging.")
        return
    save_file(STAGING_FILE, filtered)
    print(f"[REJECTED & DISCARDED] Role removed from staging.")

def cmd_clear_test_roles(args):
    """Clear out synthetic/placeholder test entries from placements.json."""
    live = load_file(DATA_FILE)
    print(f"Current live roles: {len(live)}")
    if not args.confirm:
        print("To confirm clearing all test placeholder roles, pass --confirm.")
        return
    save_file(DATA_FILE, [])
    sync_html_embedded_data([])
    print("All test placeholder roles cleared. placements.json is now clean and empty.")

def cmd_seed_portals(args):
    """Seed real, verified official early careers portal links for top UK employers."""
    portals = [
        {
            "id": "astrazeneca-early-careers-undergraduate-placements-uk",
            "company": "AstraZeneca",
            "title": "AstraZeneca UK Undergraduate Placements Programme",
            "categories": ["Organic Chemistry", "Medicinal Chemistry", "Analytical Chemistry", "Computational Chemistry"],
            "location": "Cambridge & Macclesfield, UK",
            "city": "Cambridge / Macclesfield",
            "region": "East of England",
            "date_posted": "2026-09-01",
            "closing_date": "Rolling / Ongoing",
            "url": "https://careers.astrazeneca.com/students",
            "role_bullets": [
                "Official AstraZeneca Early Careers portal for 12-month sandwich placements in oncology, biopharmaceuticals, and chemical development.",
                "Placements open annually in early autumn for students seeking a year-in-industry."
            ],
            "requirements_bullets": [
                "Enrolled on an undergraduate degree in Chemistry, MChem, or related life science discipline.",
                "Eligible to work in the UK for a sandwich placement year."
            ],
            "salary": "Competitive placement salary + benefits",
            "placement_year": "2027/28",
            "duration": "12 months",
            "status": "active"
        },
        {
            "id": "gsk-early-careers-undergraduate-placements-uk",
            "company": "GSK",
            "title": "GSK UK Industrial Placements Programme",
            "categories": ["Medicinal Chemistry", "Analytical Chemistry", "Process Chemistry"],
            "location": "Stevenage & Ware, East of England",
            "city": "Stevenage",
            "region": "East of England",
            "date_posted": "2026-09-01",
            "closing_date": "Rolling / Ongoing",
            "url": "https://www.gsk.com/en-gb/careers/internships-and-placements/",
            "role_bullets": [
                "Official GSK Early Talent portal for UK laboratory-based chemistry industrial placements.",
                "Recruitment operates on a rolling basis across synthetic, analytical, and formulation disciplines."
            ],
            "requirements_bullets": [
                "Undergraduate student in Chemistry on course for a 2:1 or higher with accredited placement year.",
                "Strong passion for science and practical chemistry techniques."
            ],
            "salary": "Competitive placement salary",
            "placement_year": "2027/28",
            "duration": "12 months",
            "status": "active"
        },
        {
            "id": "pfizer-uk-undergraduate-placements",
            "company": "Pfizer",
            "title": "Pfizer UK Undergraduate Student Placement Programme",
            "categories": ["Analytical Chemistry", "Process Chemistry", "Medicinal Chemistry"],
            "location": "Sandwich & Cambridge, South East",
            "city": "Sandwich",
            "region": "South East",
            "date_posted": "2026-09-01",
            "closing_date": "Rolling / Ongoing",
            "url": "https://www.pfizer.co.uk/careers/undergraduates",
            "role_bullets": [
                "Official Pfizer UK Undergraduate portal for 12-month industrial placements starting summer/autumn.",
                "Offers practical research experience supporting drug candidate development at Sandwich and Cambridge hubs."
            ],
            "requirements_bullets": [
                "Undergraduate student currently completing second or penultimate year of a Chemistry degree.",
                "Requires full application form submission directly through the Pfizer portal."
            ],
            "salary": "Competitive salary + site amenities",
            "placement_year": "2027/28",
            "duration": "12 months",
            "status": "active"
        },
        {
            "id": "charles-river-early-discovery-chemistry-careers",
            "company": "Charles River Laboratories",
            "title": "Charles River Discovery Chemistry Placements",
            "categories": ["Medicinal Chemistry", "Organic Chemistry"],
            "location": "Saffron Walden & Harlow, East of England",
            "city": "Saffron Walden",
            "region": "East of England",
            "date_posted": "2026-09-01",
            "closing_date": "Rolling / Ongoing",
            "url": "https://jobs.criver.com",
            "role_bullets": [
                "Official Charles River Laboratories careers site for early discovery and medicinal chemistry openings.",
                "Work directly on customer-partnered drug design and lead optimisation synthesis projects."
            ],
            "requirements_bullets": [
                "Chemistry undergraduate student seeking practical industrial research experience.",
                "Good organic synthesis fundamentals and lab safety practices."
            ],
            "salary": "Competitive placement stipend",
            "placement_year": "2027/28",
            "duration": "12 months",
            "status": "active"
        }
    ]
    save_file(DATA_FILE, portals)
    sync_html_embedded_data(portals)
    print(f"Seeded {len(portals)} verified official UK employer career portal links to placements.json.")

def cmd_check_duplicates(args):
    """Audit the database for duplicate roles."""
    roles = load_file(DATA_FILE)
    print(f"Auditing {len(roles)} live roles for duplicates...")
    dups = audit_dataset(roles)
    if not dups:
        print("[OK] No duplicates found! All live entries are distinct.")
    else:
        print(f"[ALERT] Found {len(dups)} duplicate(s):")
        for d in dups:
            r = d['role']
            m = d['matched_with']
            print(f"  - [{d['type']}] '{r['company']} - {r['title']}' matches '{m['company']} - {m['title']}'")

def cmd_update_status(args):
    """Check closing dates and deprecate expired roles."""
    roles = load_file(DATA_FILE)
    today = datetime.today().date()
    updated = 0
    for r in roles:
        c_date_str = r.get('closing_date', '')
        if c_date_str and c_date_str not in ('Rolling / Ongoing', 'Ongoing', 'Unknown', 'N/A'):
            try:
                c_date = datetime.strptime(c_date_str[:10], '%Y-%m-%d').date()
                new_status = 'expired' if c_date < today else 'active'
                if r.get('status') != new_status:
                    r['status'] = new_status
                    updated += 1
            except ValueError:
                pass

    if updated:
        save_file(DATA_FILE, roles)
        sync_html_embedded_data(roles)
        print(f"Updated status on {updated} role(s).")
    else:
        print("Status is up to date for all live roles.")

def cmd_stats(args):
    """Display statistics about current placements."""
    live = load_file(DATA_FILE)
    staging = load_file(STAGING_FILE)
    active = [r for r in live if r.get('status') == 'active']
    expired = [r for r in live if r.get('status') == 'expired']

    print("\n=== Chemistry Placements (2027/28) Status ===")
    print(f"Live Public Roles:     {len(live)} (Active: {len(active)}, Expired: {len(expired)})")
    print(f"Staging Queue Pending: {len(staging)} (Awaiting your manual review)")

def main():
    parser = argparse.ArgumentParser(description="Manage & Curate Chemistry Industrial Placements.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # add
    p_add = subparsers.add_parser("add", help="Scrape role into staging (or live with --publish)")
    p_add.add_argument("--url", required=True, help="Job posting URL")
    p_add.add_argument("--publish", action="store_true", help="Publish directly to live site bypassing staging")
    p_add.add_argument("--force", action="store_true", help="Add even if duplicate detected")

    # scan
    p_scan = subparsers.add_parser("scan", help="Run automated daily scan into staging queue")
    p_scan.add_argument("--dry-run", action="store_true", help="Search and report without saving")

    # ingest
    p_ingest = subparsers.add_parser("ingest", help="Ingest from email file or text into staging")
    p_ingest.add_argument("--file", help="Path to .eml or text file")
    p_ingest.add_argument("--text", help="Raw text string to ingest")

    # staging
    subparsers.add_parser("staging", help="List roles awaiting curation review")

    # approve
    p_app = subparsers.add_parser("approve", help="Approve and publish role from staging")
    p_app.add_argument("id", help="Role ID or partial URL to approve")
    p_app.add_argument("--force", action="store_true", help="Force publish even if similar role exists")

    # reject
    p_rej = subparsers.add_parser("reject", help="Discard role from staging")
    p_rej.add_argument("id", help="Role ID or partial URL to reject")

    # clear-test-roles
    p_clr = subparsers.add_parser("clear-test-roles", help="Clear synthetic test placeholders")
    p_clr.add_argument("--confirm", action="store_true", help="Confirm clearing")

    # seed-portals
    subparsers.add_parser("seed-portals", help="Seed real official UK employer early careers portal links")

    # check-duplicates
    subparsers.add_parser("check-duplicates", help="Audit database for duplicate roles")

    # update-status
    subparsers.add_parser("update-status", help="Update active/expired status based on closing date")

    # stats
    subparsers.add_parser("stats", help="Display summary statistics")

    args = parser.parse_args()
    if args.command == "add": cmd_add(args)
    elif args.command == "scan": cmd_scan(args)
    elif args.command == "ingest": cmd_ingest(args)
    elif args.command == "staging": cmd_staging(args)
    elif args.command == "approve": cmd_approve(args)
    elif args.command == "reject": cmd_reject(args)
    elif args.command == "clear-test-roles": cmd_clear_test_roles(args)
    elif args.command == "seed-portals": cmd_seed_portals(args)
    elif args.command == "check-duplicates": cmd_check_duplicates(args)
    elif args.command == "update-status": cmd_update_status(args)
    elif args.command == "stats": cmd_stats(args)

if __name__ == '__main__':
    main()
