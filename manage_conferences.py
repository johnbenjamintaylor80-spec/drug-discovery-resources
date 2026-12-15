#!/usr/bin/env python3
"""
CLI tool for managing Drug Discovery, Medicinal Chemistry & Organic Chemistry Conferences.
Capabilities:
  - View dataset statistics (upcoming vs past archive, country breakdown, cost buckets, categories)
  - Extract search context from previous/archived & upcoming conferences to inform monthly sweeps
  - Audit URLs for generic organisation homepages or broken links
  - Edit individual conference fields directly via CLI
  - Serve a local live-save web server so in-page edits in conferences.html auto-save to conferences.json
  - Audit database for duplicate entries
  - Automatically archive/flag conferences in the past (endDate < today)
  - Ingest monthly JSON sweeps or single conferences with smart de-duplication & TBA enrichment
  - Build subscribable .ics calendar feed (conferences.ics)
  - Export upcoming conferences to Google Calendar CSV
  - Backup, rollback, and integrity validation safeguards
"""
import os
import sys
import json
import shutil
import glob
import argparse
import urllib.request
import urllib.error
from http.server import HTTPServer, SimpleHTTPRequestHandler
from datetime import datetime, date, timedelta, timezone
from collections import Counter

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from pipeline.conference_schema import (
    validate_and_clean_conference,
    is_past_conference,
    is_generic_homepage_url,
    format_google_calendar_csv_row
)
from pipeline.conference_duplicate_checker import (
    check_conference_duplicate,
    audit_conference_dataset
)
from pipeline.verify_conference_urls import (
    fetch_url,
    verify_conferences_list
)

CONFERENCES_FILE = "conferences.json"
BACKUPS_DIR = "backups"


def create_backup(path: str = CONFERENCES_FILE, prefix: str = "conferences_backup") -> str:
    """Create a timestamped backup of the conferences dataset."""
    if not os.path.exists(path):
        return ""
    os.makedirs(BACKUPS_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUPS_DIR, f"{prefix}_{timestamp}.json")
    try:
        shutil.copyfile(path, backup_path)
        all_backups = sorted(glob.glob(os.path.join(BACKUPS_DIR, f"{prefix}_*.json")))
        if len(all_backups) > 30:
            for old in all_backups[:-30]:
                try:
                    os.remove(old)
                except Exception:
                    pass
        return backup_path
    except Exception as e:
        print(f"⚠️ Warning: Could not create backup: {e}")
        return ""


def load_dataset(path: str = CONFERENCES_FILE) -> tuple[dict, list]:
    """Load wrapper object and conferences array."""
    if not os.path.exists(path):
        return {"generated": datetime.now().strftime("%Y-%m-%d"), "conferences": []}, []
    with open(path, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
            if isinstance(data, list):
                return {"generated": datetime.now().strftime("%Y-%m-%d"), "conferences": data}, data
            elif isinstance(data, dict):
                return data, data.get("conferences", [])
            return {"generated": datetime.now().strftime("%Y-%m-%d"), "conferences": []}, []
        except Exception as e:
            print(f"Error loading {path}: {e}")
            return {"generated": datetime.now().strftime("%Y-%m-%d"), "conferences": []}, []


def save_dataset(data: dict, conferences: list, path: str = CONFERENCES_FILE, force: bool = False):
    """Save wrapper object back to file with automatic backup and shrinkage safeguards."""
    if os.path.exists(path):
        _, existing = load_dataset(path)
        if len(existing) > 8 and len(conferences) < (len(existing) * 0.5) and not force:
            print(f"\n❌ CRITICAL SAFEGUARD ERROR: Aborted save!")
            print(f"   The updated dataset has only {len(conferences)} conferences, but the existing dataset has {len(existing)}.")
            print(f"   Saving this would erase {len(existing) - len(conferences)} conferences (>50% reduction).")
            print(f"   If this was intentional, pass --force to bypass this safeguard.")
            sys.exit(1)

        backup_created = create_backup(path)
        if backup_created:
            print(f"🛡️  Created automatic safety backup: {backup_created}")

    data["generated"] = datetime.now().strftime("%Y-%m-%d")
    data["conferences"] = conferences
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"✓ Saved {len(conferences)} conferences to {path} (updated: {data['generated']})")


def cmd_stats(args):
    """Display statistics for conferences."""
    wrapper, conferences = load_dataset()
    today = datetime.now().date()

    total = len(conferences)
    past_count = sum(1 for c in conferences if is_past_conference(c.get("startDate", ""), c.get("endDate", ""), today))
    upcoming_count = total - past_count
    tba_count = sum(
        1 for c in conferences
        if c.get("cost") in ("TBA", "TBC") or "TBA" in c.get("location", "") or c.get("hybrid") == "TBA"
    )

    countries = Counter(c.get("country", "Unknown") for c in conferences)
    buckets = Counter(c.get("costBucket", "TBA") for c in conferences)
    hybrids = Counter(c.get("hybrid", "N") for c in conferences)
    all_cats = []
    for c in conferences:
        all_cats.extend(c.get("categories", []))
    cat_counts = Counter(all_cats)

    print("\n========================================================")
    print("📊 DRUG DISCOVERY CONFERENCES CALENDAR: DATASET STATS")
    print("========================================================")
    print(f"Dataset Last Generated: {wrapper.get('generated', 'N/A')}")
    print(f"Total Conferences:      {total}")
    print(f"  Upcoming Events:      {upcoming_count} (Save-the-Date / TBA fields: {tba_count})")
    print(f"  Past / Archived:      {past_count}")
    print(f"  Hybrid Events (Y):    {hybrids.get('Y', 0)} | In-Person Only (N): {hybrids.get('N', 0)} | TBA: {hybrids.get('TBA', 0)}")
    print("\n🌍 By Country:")
    for country, count in countries.most_common(10):
        print(f"  - {country}: {count}")
    print("\n💷 By Cost Bucket:")
    for b, count in buckets.most_common():
        print(f"  - {b}: {count}")
    print("\n🏷️ Top Categories:")
    for cat, count in cat_counts.most_common(10):
        print(f"  - {cat}: {count}")
    print("========================================================\n")


def cmd_search_context(args):
    """
    Generate historical intelligence from past and upcoming conferences in conferences.json
    to guide the monthly search without guessing unannounced conferences.
    """
    wrapper, conferences = load_dataset()
    today = datetime.now().date()

    past_events = [c for c in conferences if is_past_conference(c.get("startDate", ""), c.get("endDate", ""), today)]
    upcoming_events = [c for c in conferences if not is_past_conference(c.get("startDate", ""), c.get("endDate", ""), today)]

    organiser_counts = Counter(c.get("organiser", "Unknown") for c in conferences if c.get("organiser"))
    tba_events = [
        c for c in upcoming_events
        if c.get("cost") in ("TBA", "TBC")
        or "tba" in c.get("location", "").lower()
        or c.get("hybrid") == "TBA"
        or is_generic_homepage_url(c.get("url", ""))
    ]

    if getattr(args, "json", False):
        payload = {
            "generated": wrapper.get("generated"),
            "productiveOrganisers": [{"organiser": k, "eventCount": v} for k, v in organiser_counts.most_common()],
            "archivedPastConferencesToCheckNextEdition": [
                {
                    "title": c.get("title"),
                    "organiser": c.get("organiser"),
                    "previousDates": f"{c.get('startDate')} to {c.get('endDate')}",
                    "country": c.get("country"),
                    "previousUrl": c.get("url")
                }
                for c in past_events
            ],
            "upcomingSaveTheDateOrTbaToEnrich": [
                {
                    "title": c.get("title"),
                    "startDate": c.get("startDate"),
                    "organiser": c.get("organiser"),
                    "location": c.get("location"),
                    "cost": c.get("cost"),
                    "url": c.get("url")
                }
                for c in tba_events
            ]
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    print("\n======================================================================")
    print("🧭 MONTHLY SEARCH INTELLIGENCE (FROM PREVIOUS & CURRENT CONFERENCES)")
    print("======================================================================")
    print("Use these productive organisers, archived recurring series, and TBA")
    print("Save-the-Date entries to guide your monthly sweep.")
    print("⚠️ RULE: NEVER guess or extrapolate a future conference unless it has")
    print("   been officially announced (Save-the-Date / Register Interest is OK;")
    print("   use 'TBA' for unconfirmed location, cost, or hybrid fields).")

    print("\n🏛️ Top Productive Organisers in Database:")
    for org, cnt in organiser_counts.most_common(15):
        print(f"  • {org} ({cnt} conference{'s' if cnt != 1 else ''})")

    print(f"\n📁 Archived / Past Conferences ({len(past_events)}) — Check if Next Edition is Announced:")
    for c in past_events:
        print(f"  • [{c.get('startDate')}] {c.get('title')} — {c.get('organiser')} ({c.get('country')})")
        print(f"    Prev URL: {c.get('url')}")

    print(f"\n⏳ Upcoming Save-the-Date / 'TBA' Conferences ({len(tba_events)}) — Check if Location/Cost Now Confirmed:")
    for c in tba_events:
        missing = []
        if c.get("cost") in ("TBA", "TBC"):
            missing.append("cost=TBA")
        if "tba" in c.get("location", "").lower():
            missing.append(f"location={c.get('location')}")
        if c.get("hybrid") == "TBA":
            missing.append("hybrid=TBA")
        if is_generic_homepage_url(c.get("url", "")):
            missing.append("generic_url")
        print(f"  • [{c.get('startDate')}] {c.get('title')} ({', '.join(missing)})")
        print(f"    URL: {c.get('url')}")
    print("======================================================================\n")


def cmd_check_urls(args):
    """Audit conference URLs for generic organisation homepages or live HTTP / Soft-404 errors."""
    wrapper, conferences = load_dataset()
    print(f"🔍 Auditing URLs across {len(conferences)} conferences...")
    generic_flagged = []
    http_flagged = []

    for idx, c in enumerate(conferences, 1):
        url = (c.get("url") or "").strip()
        title = c.get("title", f"Item #{idx}")
        if not url or is_generic_homepage_url(url):
            generic_flagged.append((idx, title, url))

    if getattr(args, "http", False):
        ok_count, bad_count, details = verify_conferences_list(conferences)
        for idx, c, r in details:
            if not r["ok"]:
                http_flagged.append((idx, c.get("title", f"Item #{idx}"), c.get("url", ""), r["error"] or f"HTTP {r['status']}"))
        print(f"✓ Live HTTP Verification: {ok_count}/{len(conferences)} URLs returned HTTP 200 OK (with 0 Soft-404s).")

    if not generic_flagged and not http_flagged:
        print("✓ All conference URLs point to specific, live event pages (0 generic homepages, 0 dead links).")
        return

    if generic_flagged:
        print(f"\n⚠️ Found {len(generic_flagged)} conference(s) with generic homepage or missing URLs:")
        for idx, title, url in generic_flagged:
            print(f"  [{idx}] {title}\n      URL: {url or '(empty)'}")

    if http_flagged:
        print(f"\n❌ Found {len(http_flagged)} conference(s) with HTTP/404/Soft-404 errors:")
        for idx, title, url, err in http_flagged:
            print(f"  [{idx}] {title}\n      URL: {url} -> {err}")
        if getattr(args, "strict", False):
            sys.exit(1)


def cmd_edit(args):
    """Edit any field of a conference in conferences.json by title substring or 1-based index."""
    wrapper, conferences = load_dataset()
    matches = []

    if args.index is not None:
        idx = args.index - 1
        if 0 <= idx < len(conferences):
            matches = [(idx, conferences[idx])]
        else:
            print(f"Error: --index {args.index} is out of range (1..{len(conferences)}).")
            sys.exit(1)
    elif args.title:
        q = args.title.strip().lower()
        for idx, c in enumerate(conferences):
            if q in (c.get("title") or "").lower():
                matches.append((idx, c))
    else:
        print("Error: Provide either --title <substring> or --index <1-based number>.")
        sys.exit(1)

    if not matches:
        print(f"No conference found matching '{args.title}'.")
        sys.exit(1)
    if len(matches) > 1:
        print(f"⚠️ Multiple conferences matched '{args.title}'. Please be more specific or use --index:")
        for idx, c in matches:
            print(f"  --index {idx + 1}: {c.get('title')} ({c.get('startDate')})")
        sys.exit(1)

    target_idx, target = matches[0]
    field = args.field.strip()
    valid_fields = {
        "startDate", "endDate", "title", "organiser", "location",
        "categories", "country", "hybrid", "description", "cost", "costBucket", "url", "status"
    }
    if field not in valid_fields:
        print(f"Error: Unknown field '{field}'. Valid fields: {', '.join(sorted(valid_fields))}")
        sys.exit(1)

    old_val = target.get(field)
    if field == "categories":
        target[field] = [s.strip() for s in args.value.split(",") if s.strip()]
    else:
        target[field] = args.value.strip()
        if field == "cost" and "costBucket" not in args.field:
            target["costBucket"] = ""  # Re-infer costBucket on clean

    today = datetime.now().date()
    cleaned = validate_and_clean_conference(target, today)
    conferences[target_idx] = cleaned
    conferences.sort(key=lambda x: (x.get("startDate", "9999-99-99"), x.get("endDate", "9999-99-99")))

    save_dataset(wrapper, conferences, force=True)
    generate_conferences_ics(conferences)
    print(f"✓ Updated '{cleaned.get('title')}':")
    print(f"  {field}: '{old_val}' -> '{cleaned.get(field)}'")


def cmd_serve(args):
    """Run a local HTTP server with live-save API endpoint (/api/save-conferences) for zero-upload editing."""
    port = args.port or 8090

    class ConferenceLiveHandler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api/live-status"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True, "liveSave": True}).encode("utf-8"))
                return
            return super().do_GET()

        def do_POST(self):
            if self.path.startswith("/api/save-conferences"):
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(length).decode("utf-8")
                    payload = json.loads(raw)
                    items = payload.get("conferences", payload if isinstance(payload, list) else [])
                    today = datetime.now().date()
                    cleaned_list = [validate_and_clean_conference(c, today) for c in items if c.get("title")]
                    cleaned_list.sort(key=lambda x: (x.get("startDate", "9999-99-99"), x.get("endDate", "9999-99-99")))
                    wrapper, _ = load_dataset()
                    save_dataset(wrapper, cleaned_list, force=True)
                    generate_conferences_ics(cleaned_list)

                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers()
                    resp = {
                        "ok": True,
                        "count": len(cleaned_list),
                        "generated": wrapper.get("generated"),
                        "message": f"Saved {len(cleaned_list)} conferences directly to conferences.json and updated conferences.ics"
                    }
                    self.wfile.write(json.dumps(resp).encode("utf-8"))
                except Exception as e:
                    self.send_response(500)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode("utf-8"))
                return
            self.send_response(404)
            self.end_headers()

    server = HTTPServer(("127.0.0.1", port), ConferenceLiveHandler)
    print(f"🚀 Conferences Live-Edit Server running at: http://localhost:{port}/conferences.html")
    print("   Any field edits in the browser will automatically save to conferences.json and conferences.ics!")
    print("   Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped server.")


def cmd_check_duplicates(args):
    """Scan database for duplicates."""
    wrapper, conferences = load_dataset()
    print(f"Auditing {len(conferences)} conferences for duplicates...")
    dups = audit_conference_dataset(conferences)
    if not dups:
        print("✓ No duplicates found in database.")
        return
    print(f"\n⚠️ Found {len(dups)} duplicate pair(s):")
    for d in dups:
        c = d['conference']
        m = d['matched_with']
        print(f"  [{d['type'].upper()}] '{c.get('title')}' ({c.get('startDate')})")
        print(f"    Collides with: '{m.get('title')}' ({m.get('startDate')})\n")


def cmd_deprecate_past(args):
    """Audit and update status of conferences whose end date has passed."""
    wrapper, conferences = load_dataset()
    today = datetime.now().date()
    past_found = 0
    updated_list = []

    for c in conferences:
        cleaned = validate_and_clean_conference(c, today)
        if cleaned.get("status") == "past":
            past_found += 1
        updated_list.append(cleaned)

    print(f"Found {past_found} past/archived conference(s) out of {len(conferences)} total.")
    if args.remove:
        if args.dry_run:
            print(f"[DRY-RUN] Would remove {past_found} past conference(s), leaving {len(conferences) - past_found} upcoming.")
        else:
            active_only = [c for c in updated_list if c.get("status") != "past"]
            save_dataset(wrapper, active_only, force=args.force)
            print(f"Removed {past_found} past conference(s). Remaining upcoming: {len(active_only)}.")
    else:
        if args.dry_run:
            print(f"[DRY-RUN] Would mark {past_found} conference(s) with 'status': 'past' (archived).")
        else:
            save_dataset(wrapper, updated_list, force=args.force)
            print(f"Updated conference statuses in {CONFERENCES_FILE}.")


def cmd_ingest(args):
    """Ingest new conferences from file or text string with de-duplication and TBA enrichment."""
    wrapper, live_conferences = load_dataset()

    raw_content = ""
    if args.file:
        if not os.path.exists(args.file):
            print(f"Error: File not found: {args.file}")
            sys.exit(1)
        with open(args.file, "r", encoding="utf-8") as f:
            raw_content = f.read().strip()
    elif args.text:
        raw_content = args.text.strip()
    elif not sys.stdin.isatty():
        raw_content = sys.stdin.read().strip()
    else:
        print("Error: Specify --file, --text, or pipe JSON via stdin")
        sys.exit(1)

    try:
        data = json.loads(raw_content)
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e}")
        sys.exit(1)

    if isinstance(data, dict) and "conferences" in data:
        candidates = data["conferences"]
    elif isinstance(data, list):
        candidates = data
    else:
        candidates = [data]

    print(f"Processing {len(candidates)} candidate conference(s)...")

    added_count = 0
    updated_count = 0
    duplicate_count = 0
    today = datetime.now().date()

    for item in candidates:
        cleaned = validate_and_clean_conference(item, today)
        if not cleaned.get("title"):
            continue
        is_dup, match_type, reason, matched = check_conference_duplicate(cleaned, live_conferences)

        if is_dup:
            # Check if candidate enriches an existing Save-the-Date / TBA record
            enriched = False
            if matched:
                if matched.get("cost", "TBA") in ("TBA", "TBC") and cleaned.get("cost", "TBA") not in ("TBA", "TBC"):
                    matched["cost"] = cleaned["cost"]
                    matched["costBucket"] = cleaned["costBucket"]
                    enriched = True
                if ("tba" in matched.get("location", "").lower() or matched.get("location") in ("TBA", "TBC")) and "tba" not in cleaned.get("location", "").lower():
                    matched["location"] = cleaned["location"]
                    enriched = True
                if matched.get("hybrid") == "TBA" and cleaned.get("hybrid") in ("Y", "N"):
                    matched["hybrid"] = cleaned["hybrid"]
                    enriched = True
                if cleaned.get("url") and not is_generic_homepage_url(cleaned["url"]):
                    if not matched.get("url") or is_generic_homepage_url(matched.get("url", "")) or len(cleaned["url"]) > len(matched["url"]):
                        matched["url"] = cleaned["url"]
                        enriched = True
                if cleaned.get("description") and len(cleaned["description"]) > len(matched.get("description", "")):
                    matched["description"] = cleaned["description"]
                    enriched = True

            if enriched:
                updated_count += 1
                print(f"\n[ENRICHED EXISTING - {match_type.upper()}] {cleaned.get('title')}")
                print(f"  Updated TBA cost/location/URL/details on existing record.")
            else:
                duplicate_count += 1
                print(f"\n[DUPLICATE SKIPPED - {match_type.upper()}] {cleaned.get('title')}")
                print(f"  Reason: {reason}")
                if args.force:
                    print("  --force enabled: appending anyway.")
                    live_conferences.append(cleaned)
                    added_count += 1
        else:
            print(f"\n[ACCEPTED] {cleaned.get('title')}")
            print(f"  Dates: {cleaned.get('startDate')} to {cleaned.get('endDate')} | {cleaned.get('location')} ({cleaned.get('country')}) | Cost: {cleaned.get('cost')}")
            live_conferences.append(cleaned)
            added_count += 1

    # Refresh past/upcoming statuses and sort chronologically by startDate
    live_conferences = [validate_and_clean_conference(c, today) for c in live_conferences]
    live_conferences.sort(key=lambda x: (x.get("startDate", "9999-99-99"), x.get("endDate", "9999-99-99")))

    if added_count > 0 or updated_count > 0:
        save_dataset(wrapper, live_conferences, force=args.force)
        generate_conferences_ics(live_conferences)
        print(f"\n✓ Successfully merged {added_count} new and {updated_count} enriched conference(s) into {CONFERENCES_FILE} (Duplicates skipped: {duplicate_count}).")
    else:
        print(f"\nNo new conferences added. All {duplicate_count} candidate(s) were already present.")


def generate_conferences_ics(conferences: list, output_path: str = "conferences.ics"):
    """Generate an RFC 5545 .ics calendar feed of upcoming conferences."""
    today = datetime.now().date()
    dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def ics_escape(s: str) -> str:
        return str(s or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Drug Discovery Resources//Conferences Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Drug Discovery & Med Chem Conferences",
        "X-WR-CALDESC:Curated calendar of upcoming medicinal chemistry, organic chemistry, and drug discovery conferences."
    ]

    upcoming = [c for c in conferences if not is_past_conference(c.get("startDate", ""), c.get("endDate", ""), today)]
    for i, c in enumerate(upcoming):
        start_str = c.get("startDate", "")
        end_str = c.get("endDate") or start_str
        if not start_str:
            continue
        try:
            s_parts = [int(p) for p in start_str.split("-")]
            e_parts = [int(p) for p in end_str.split("-")]
            s_date = date(s_parts[0], s_parts[1], s_parts[2])
            # RFC 5545 VALUE=DATE DTEND is exclusive (day after end date)
            e_date_exclusive = date(e_parts[0], e_parts[1], e_parts[2]) + timedelta(days=1)
        except Exception:
            continue

        dtstart = s_date.strftime("%Y%m%d")
        dtend = e_date_exclusive.strftime("%Y%m%d")
        slug = "".join(ch for ch in c.get("title", "").lower() if ch.isalnum())[:30]
        uid = f"{dtstart}-{i}-{slug}@drugdiscoveryresources"

        desc_parts = [
            c.get("description", ""),
            f"Organiser: {c.get('organiser', '')}",
            f"Categories: {', '.join(c.get('categories', []))}",
            f"Hybrid: {c.get('hybrid', 'N')} | Standard Cost: {c.get('cost', 'TBA')}",
            f"Website / Registration: {c.get('url', '')}"
        ]
        desc = "\n".join(p for p in desc_parts if p)
        loc = f"{c.get('location', '')}, {c.get('country', '')}".strip(", ")

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{dtstamp}",
            f"DTSTART;VALUE=DATE:{dtstart}",
            f"DTEND;VALUE=DATE:{dtend}",
            f"SUMMARY:{ics_escape(c.get('title', ''))}",
            f"DESCRIPTION:{ics_escape(desc)}",
            f"LOCATION:{ics_escape(loc)}",
        ])
        if c.get("url"):
            lines.append(f"URL:{c.get('url')}")
        lines.extend([
            "STATUS:CONFIRMED",
            "END:VEVENT"
        ])

    lines.append("END:VCALENDAR")
    with open(output_path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\r\n".join(lines) + "\r\n")


def cmd_build_feeds(args):
    """Build conferences.ics calendar feed."""
    ics_out = args.ics_output or "conferences.ics"
    wrapper, conferences = load_dataset()
    generate_conferences_ics(conferences, output_path=ics_out)
    print(f"✓ Generated subscribable conferences calendar: {ics_out}")


def cmd_export_gcal(args):
    """Export conferences to a Google Calendar CSV file."""
    wrapper, conferences = load_dataset()
    output_path = args.output or "conferences_google_calendar.csv"
    today = datetime.now().date()

    if not args.all:
        events = [c for c in conferences if not is_past_conference(c.get("startDate", ""), c.get("endDate", ""), today)]
    else:
        events = conferences

    if not events:
        print("No conferences found to export.")
        return

    csv_lines = [
        "Subject,Start Date,Start Time,End Date,End Time,All Day Event,Description,Location,Private"
    ]
    for c in events:
        csv_lines.append(format_google_calendar_csv_row(c))

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(csv_lines))

    print(f"✓ Exported {len(events)} conference(s) to Google Calendar CSV: {output_path}")


def cmd_backup(args):
    """Create a manual timestamped backup of conferences.json."""
    path = args.path or CONFERENCES_FILE
    if not os.path.exists(path):
        print(f"Error: {path} not found.")
        sys.exit(1)
    backup_path = create_backup(path, prefix="conferences_manual_backup")
    if backup_path:
        _, conferences = load_dataset(path)
        print(f"✓ Created backup of {len(conferences)} conferences: {backup_path}")
    else:
        print("❌ Failed to create backup.")
        sys.exit(1)


def cmd_validate_integrity(args):
    """Integrity check for conferences.json before builds or deployments."""
    path = args.path or CONFERENCES_FILE
    min_count = getattr(args, "min_count", None) or 10
    print(f"🔍 Validating integrity of {path} (min threshold: {min_count})...")

    if not os.path.exists(path):
        print(f"❌ INTEGRITY FAILURE: {path} does not exist!")
        sys.exit(1)

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"❌ INTEGRITY FAILURE: {path} is not valid JSON: {e}")
        sys.exit(1)

    conferences = data.get("conferences", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
    count = len(conferences)

    if count < min_count:
        print(f"❌ INTEGRITY FAILURE: {path} contains only {count} conferences (minimum required: {min_count})!")
        sys.exit(1)

    today = datetime.now().date()
    upcoming = sum(1 for c in conferences if not is_past_conference(c.get("startDate", ""), c.get("endDate", ""), today))
    if upcoming == 0:
        print(f"❌ INTEGRITY FAILURE: {path} contains 0 upcoming conferences!")
        sys.exit(1)

    print(f"✓ Integrity verified: {count} total conferences ({upcoming} upcoming, {count - upcoming} archived).")


def cmd_rollback(args):
    """List or restore previous backups from the backups/ directory."""
    backups = sorted(glob.glob(os.path.join(BACKUPS_DIR, "conferences_*.json")))
    if not backups:
        print(f"No conference backups found in {BACKUPS_DIR}/.")
        return

    if args.list or (not args.file and not args.latest):
        print(f"\n📂 Available Conference Backups in '{BACKUPS_DIR}/':")
        print("---------------------------------------------------------------------")
        for i, b in enumerate(reversed(backups), 1):
            try:
                with open(b, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    cnt = len(d.get("conferences", [])) if isinstance(d, dict) else len(d)
                    gen = d.get("generated", "Unknown") if isinstance(d, dict) else "Unknown"
            except Exception:
                cnt = "?"
                gen = "?"
            mtime = datetime.fromtimestamp(os.path.getmtime(b)).strftime("%Y-%m-%d %H:%M:%S")
            print(f"  [{i}] {os.path.basename(b)}  ({cnt} conferences | Updated: {gen} | Saved: {mtime})")
        print("---------------------------------------------------------------------")
        return

    target = backups[-1] if args.latest else args.file
    if not os.path.exists(target):
        alt = os.path.join(BACKUPS_DIR, target)
        if os.path.exists(alt):
            target = alt
        else:
            print(f"Error: Backup file not found: {target}")
            sys.exit(1)

    create_backup(CONFERENCES_FILE, prefix="conferences_pre_rollback")
    shutil.copyfile(target, CONFERENCES_FILE)
    _, restored = load_dataset(CONFERENCES_FILE)
    print(f"✓ Successfully restored {len(restored)} conferences from {target} into {CONFERENCES_FILE}!")


def main():
    parser = argparse.ArgumentParser(description="Manage Drug Discovery & Medicinal Chemistry Conferences")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    subparsers.add_parser("stats", help="Show dataset summary statistics")
    subparsers.add_parser("check-duplicates", help="Audit dataset for duplicate entries")

    p_ctx = subparsers.add_parser("search-context", help="Extract productive organisers, recurring series, and TBA entries for monthly searches")
    p_ctx.add_argument("--json", action="store_true", help="Output search intelligence as JSON")

    p_urls = subparsers.add_parser("check-urls", help="Audit conference URLs for generic homepages or dead links")
    p_urls.add_argument("--http", action="store_true", help="Perform live HTTP requests and Soft-404 checks")
    p_urls.add_argument("--strict", action="store_true", help="Exit with code 1 if any URL fails HTTP verification")

    p_edit = subparsers.add_parser("edit", help="Quickly edit a single field of any conference in conferences.json")
    p_edit.add_argument("--title", help="Substring of the conference title to match")
    p_edit.add_argument("--index", type=int, help="1-based index of the conference in conferences.json")
    p_edit.add_argument("--field", required=True, help="Field name (e.g. url, cost, location, startDate, endDate, title, organiser, hybrid, country, categories, description)")
    p_edit.add_argument("--value", required=True, help="New value for the field")

    p_serve = subparsers.add_parser("serve", help="Run a local server where browser edits in conferences.html auto-save directly to conferences.json")
    p_serve.add_argument("--port", type=int, default=8090, help="Port to listen on (default: 8090)")

    p_dep = subparsers.add_parser("deprecate-past", help="Audit and archive past conference entries")
    p_dep.add_argument("--remove", action="store_true", help="Remove past events instead of archiving them")
    p_dep.add_argument("--dry-run", action="store_true", help="Simulate without writing to file")
    p_dep.add_argument("--force", action="store_true", help="Bypass shrinkage safeguard")

    p_ingest = subparsers.add_parser("ingest", help="Ingest conferences from JSON file or string")
    p_ingest.add_argument("--file", help="Path to JSON file containing conference(s)")
    p_ingest.add_argument("--text", help="Raw JSON string")
    p_ingest.add_argument("--force", action="store_true", help="Force add even if duplicate detected")

    p_export = subparsers.add_parser("export-gcal", help="Export upcoming conferences to Google Calendar CSV")
    p_export.add_argument("--output", default="conferences_google_calendar.csv", help="Output CSV path")
    p_export.add_argument("--all", action="store_true", help="Include archived past conferences")

    p_feeds = subparsers.add_parser("build-feeds", help="Build conferences.ics for calendar subscriptions")
    p_feeds.add_argument("--ics-output", default="conferences.ics", help="Output .ics file path")

    p_backup = subparsers.add_parser("backup", help="Create a timestamped safety backup of conferences.json")
    p_backup.add_argument("--path", default=CONFERENCES_FILE, help="Path to conferences.json")

    p_rollback = subparsers.add_parser("rollback", help="List or restore safety backups from backups/")
    p_rollback.add_argument("--list", action="store_true", help="List all available backups")
    p_rollback.add_argument("--latest", action="store_true", help="Restore the latest available backup")
    p_rollback.add_argument("--file", help="Specific backup file path to restore")

    p_val = subparsers.add_parser("validate-integrity", help="Verify dataset health and prevent corrupted builds")
    p_val.add_argument("--path", default=CONFERENCES_FILE, help="Path to conferences.json")
    p_val.add_argument("--min-count", type=int, default=10, help="Minimum acceptable conference count")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    dispatch = {
        "stats": cmd_stats,
        "check-duplicates": cmd_check_duplicates,
        "search-context": cmd_search_context,
        "check-urls": cmd_check_urls,
        "edit": cmd_edit,
        "serve": cmd_serve,
        "deprecate-past": cmd_deprecate_past,
        "ingest": cmd_ingest,
        "export-gcal": cmd_export_gcal,
        "build-feeds": cmd_build_feeds,
        "backup": cmd_backup,
        "rollback": cmd_rollback,
        "validate-integrity": cmd_validate_integrity,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
