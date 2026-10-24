#!/usr/bin/env python3
"""
CLI tool for managing Free Drug Discovery & Med Chem Webinars.
Capabilities:
  - View dataset statistics (upcoming, past/deprecated, organisers, tags)
  - Audit database for duplicate entries
  - Automatically deprecate/flag events in the past
  - Ingest weekly JSON batches or single webinars with de-duplication
  - Export upcoming webinars to Google Calendar CSV
"""
import os
import sys
import json
import shutil
import glob
import argparse
from datetime import datetime, date
from collections import Counter

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from pipeline.webinar_schema import (
    validate_and_clean_webinar,
    is_past_date,
    format_google_calendar_csv_row
)
from pipeline.webinar_duplicate_checker import (
    check_webinar_duplicate,
    audit_webinar_dataset
)

WEBINARS_FILE = "webinars.json"
BACKUPS_DIR = "backups"

def create_backup(path: str = WEBINARS_FILE, prefix: str = "webinars_backup") -> str:
    """Create a timestamped backup of the webinars dataset."""
    if not os.path.exists(path):
        return ""
    os.makedirs(BACKUPS_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUPS_DIR, f"{prefix}_{timestamp}.json")
    try:
        shutil.copyfile(path, backup_path)
        # Keep a rolling window of the last 30 backups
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

def load_dataset(path: str = WEBINARS_FILE) -> tuple[dict, list]:
    """Load wrapper object and webinars array."""
    if not os.path.exists(path):
        return {"generated": datetime.now().strftime("%Y-%m-%d"), "webinars": []}, []
    with open(path, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
            if isinstance(data, list):
                return {"generated": datetime.now().strftime("%Y-%m-%d"), "webinars": data}, data
            elif isinstance(data, dict):
                return data, data.get("webinars", [])
            return {"generated": datetime.now().strftime("%Y-%m-%d"), "webinars": []}, []
        except Exception as e:
            print(f"Error loading {path}: {e}")
            return {"generated": datetime.now().strftime("%Y-%m-%d"), "webinars": []}, []

def save_dataset(data: dict, webinars: list, path: str = WEBINARS_FILE, force: bool = False):
    """Save wrapper object back to file with automatic backup and shrinkage safeguards."""
    # 1. Check existing dataset for safety guardrail
    if os.path.exists(path):
        _, existing = load_dataset(path)
        if len(existing) > 10 and len(webinars) < (len(existing) * 0.5) and not force:
            print(f"\n❌ CRITICAL SAFEGUARD ERROR: Aborted save!")
            print(f"   The updated dataset has only {len(webinars)} webinars, but the existing dataset has {len(existing)}.")
            print(f"   Saving this would erase {len(existing) - len(webinars)} webinars (>50% reduction).")
            print(f"   If this was intentional, pass --force to bypass this safeguard.")
            sys.exit(1)

        # 2. Automatically create backup before overwriting
        backup_created = create_backup(path)
        if backup_created:
            print(f"🛡️  Created automatic safety backup: {backup_created}")

    data["generated"] = datetime.now().strftime("%Y-%m-%d")
    data["webinars"] = webinars
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"✓ Saved {len(webinars)} webinars to {path} (updated: {data['generated']})")

def cmd_stats(args):
    """Display statistics for webinars."""
    wrapper, webinars = load_dataset()
    today = datetime.now().date()

    total = len(webinars)
    past_count = sum(1 for w in webinars if is_past_date(w.get("date", ""), today))
    upcoming_count = total - past_count

    organisers = Counter(w.get("organiser", "Unknown") for w in webinars)
    all_tags = []
    for w in webinars:
        all_tags.extend(w.get("tags", []))
    tag_counts = Counter(all_tags)

    print("\n==================================================")
    print("📊 FREE DRUG DISCOVERY WEBINARS: DATASET STATS")
    print("==================================================")
    print(f"Dataset Last Generated: {wrapper.get('generated', 'N/A')}")
    print(f"Total Webinars:         {total}")
    print(f"  Upcoming Events:      {upcoming_count}")
    print(f"  Past / Deprecated:    {past_count}")
    print("\n🏢 Top Organisers:")
    for org, count in organisers.most_common(6):
        print(f"  - {org}: {count}")
    print("\n🏷️ Top Topic Tags:")
    for tag, count in tag_counts.most_common(8):
        print(f"  - {tag}: {count}")
    print("==================================================\n")

def cmd_check_duplicates(args):
    """Scan database for duplicates."""
    wrapper, webinars = load_dataset()
    print(f"Auditing {len(webinars)} webinars for duplicates...")
    dups = audit_webinar_dataset(webinars)
    if not dups:
        print("✓ No duplicates found in database.")
        return
    print(f"\n⚠️ Found {len(dups)} duplicate pair(s):")
    for d in dups:
        w = d['webinar']
        m = d['matched_with']
        print(f"  [{d['type'].upper()}] '{w.get('title')}' ({w.get('date')})")
        print(f"    Collides with: '{m.get('title')}' ({m.get('date')})\n")

def cmd_deprecate_past(args):
    """Audit and update status of events whose date has passed."""
    wrapper, webinars = load_dataset()
    today = datetime.now().date()
    past_found = 0
    updated_list = []

    for w in webinars:
        cleaned = validate_and_clean_webinar(w, today)
        if cleaned.get("status") == "past":
            past_found += 1
        updated_list.append(cleaned)

    print(f"Found {past_found} past event(s) out of {len(webinars)} total.")
    if args.remove:
        if args.dry_run:
            print(f"[DRY-RUN] Would remove {past_found} past event(s), leaving {len(webinars) - past_found} upcoming.")
        else:
            active_only = [w for w in updated_list if w.get("status") != "past"]
            save_dataset(wrapper, active_only)
            print(f"Removed {past_found} past event(s). Remaining upcoming: {len(active_only)}.")
    else:
        if args.dry_run:
            print(f"[DRY-RUN] Would mark {past_found} event(s) with 'status': 'past'.")
        else:
            save_dataset(wrapper, updated_list)
            print(f"Updated webinar statuses in {WEBINARS_FILE}.")

def cmd_ingest(args):
    """Ingest new webinars from file or text string with de-duplication."""
    wrapper, live_webinars = load_dataset()

    raw_content = ""
    if args.file:
        if not os.path.exists(args.file):
            print(f"Error: File not found: {args.file}")
            sys.exit(1)
        with open(args.file, "r", encoding="utf-8") as f:
            raw_content = f.read().strip()
    elif args.text:
        raw_content = args.text.strip()
    else:
        print("Error: Specify either --file or --text")
        sys.exit(1)

    try:
        data = json.loads(raw_content)
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e}")
        sys.exit(1)

    candidates = data if isinstance(data, list) else [data]
    print(f"Processing {len(candidates)} candidate webinar(s)...")

    added_count = 0
    duplicate_count = 0
    today = datetime.now().date()

    for item in candidates:
        cleaned = validate_and_clean_webinar(item, today)
        is_dup, match_type, reason, matched = check_webinar_duplicate(cleaned, live_webinars)

        if is_dup:
            duplicate_count += 1
            print(f"\n[DUPLICATE SKIPPED - {match_type.upper()}] {cleaned.get('title')}")
            print(f"  Reason: {reason}")
            if args.force:
                print("  --force enabled: appending anyway.")
                live_webinars.append(cleaned)
                added_count += 1
        else:
            print(f"\n[ACCEPTED] {cleaned.get('title')}")
            print(f"  Date: {cleaned.get('date')} | Time: {cleaned.get('timeLocal')} | Org: {cleaned.get('organiser')}")
            live_webinars.append(cleaned)
            added_count += 1

    # Sort chronologically by date
    live_webinars.sort(key=lambda x: x.get("date", "9999-99-99"))

    if added_count > 0:
        save_dataset(wrapper, live_webinars)
        print(f"\n✓ Successfully merged {added_count} webinar(s) into {WEBINARS_FILE} (Duplicates skipped: {duplicate_count}).")
    else:
        print(f"\nNo new webinars added. All {duplicate_count} candidate(s) were duplicates.")

def cmd_export_gcal(args):
    """Export webinars to a Google Calendar CSV file."""
    wrapper, webinars = load_dataset()
    output_path = args.output or "webinars_google_calendar.csv"
    today = datetime.now().date()

    # Filter to upcoming only unless --all specified
    if not args.all:
        events = [w for w in webinars if not is_past_date(w.get("date", ""), today)]
    else:
        events = webinars

    if not events:
        print("No events found to export.")
        return

    csv_lines = [
        "Subject,Start Date,Start Time,End Date,End Time,All Day Event,Description,Location,Private"
    ]
    for w in events:
        csv_lines.append(format_google_calendar_csv_row(w))

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(csv_lines))

    print(f"✓ Exported {len(events)} event(s) to Google Calendar CSV: {output_path}")
    print("  You can now import this file directly into Google Calendar (Settings -> Import & Export).")

def cmd_notify_slack(args):
    """Broadcast new upcoming webinars to Slack via Incoming Webhook."""
    from pipeline.slack_notifier import (
        load_config, load_history, save_history,
        find_unnotified_webinars, mark_all_as_notified,
        build_slack_block_kit_payload, build_test_payload,
        post_to_slack, compute_webinar_fingerprint,
        DEFAULT_HISTORY_FILE
    )

    history_file = args.history_file or DEFAULT_HISTORY_FILE
    config = load_config()
    webhook_url = args.webhook_url or config.get("webhook_url", "")
    site_url = config.get("site_url", "https://drug-discovery-resources.web.app/medchem-webinars-viewer.html")
    channel_mention = config.get("channel_mention", "")

    wrapper, webinars = load_dataset()

    # Mark all read mode
    if args.mark_all_read:
        count = mark_all_as_notified(webinars, history_file)
        print(f"✓ Marked {count} webinar(s) as already notified in {history_file}.")
        print("  Only newly uploaded webinars going forward will trigger notifications.")
        return

    # Test mode
    if args.test:
        print("Sending test verification message to Slack...")
        if not webhook_url:
            print("❌ Error: No Slack Webhook URL found.")
            print("Configure it in .slack_config.json, set SLACK_WEBHOOK_URL, or pass --webhook-url")
            sys.exit(1)
        test_payload = build_test_payload(site_url)
        success, msg = post_to_slack(webhook_url, test_payload)
        if success:
            print("✓ Test notification successfully delivered to Slack!")
        else:
            print(f"❌ Failed to deliver test notification: {msg}")
            sys.exit(1)
        return

    # Check if webhook configured when running in if-configured mode
    if args.if_configured and not webhook_url:
        print("ℹ️  Slack notifications skipped (no webhook configured in .slack_config.json or SLACK_WEBHOOK_URL).")
        return

    history = load_history(history_file)
    new_events = find_unnotified_webinars(webinars, history, force_all=args.force)

    if not new_events:
        print(f"✓ No new upcoming webinars to notify since last broadcast.")
        print(f"  (Tracking {len(history.get('notified', {}))} previously notified events in {history_file})")
        return

    print(f"\n📢 Found {len(new_events)} new upcoming webinar(s) to broadcast:")
    for w in new_events:
        print(f"  • [{w.get('date')}] {w.get('title')} ({w.get('organiser')})")

    payload = build_slack_block_kit_payload(new_events, site_url=site_url, channel_mention=channel_mention)

    if args.dry_run:
        print("\n[DRY RUN] Message generated successfully! Payload blocks:")
        print(json.dumps(payload, indent=2))
        print(f"\n[DRY RUN] Webhook target: {webhook_url or '(None configured)'}")
        return

    if not webhook_url:
        print("\n⚠️ No Slack Webhook URL configured!")
        print("To send notifications to your Slack channel, configure your webhook:")
        print("  1. Create an Incoming Webhook in Slack (api.slack.com/apps)")
        print("  2. Add it to .slack_config.json or set SLACK_WEBHOOK_URL")
        print("You can run with --dry-run to preview the message without sending.")
        sys.exit(1)

    print(f"\nPosting announcement to Slack...")
    success, msg = post_to_slack(webhook_url, payload)
    if success:
        now_str = datetime.now().isoformat()
        for w in new_events:
            fp = compute_webinar_fingerprint(w)
            history["notified"][fp] = {
                "title": w.get("title", ""),
                "date": w.get("date", ""),
                "organiser": w.get("organiser", ""),
                "notified_at": now_str
            }
        history["last_broadcast"] = now_str
        save_history(history_file, history)
        print(f"✓ Successfully posted {len(new_events)} webinar(s) to Slack! History updated.")
    else:
        print(f"❌ Failed to post to Slack: {msg}")
        sys.exit(1)

def cmd_build_feeds(args):
    """Generate webinars.ics, feed.xml (RSS 2.0), and atom.xml (Atom 1.0)."""
    from pipeline.feed_generator import generate_ics_feed, generate_rss_feed, generate_atom_feed
    from pipeline.slack_notifier import load_config

    config = load_config()
    site_url = config.get("site_url", "https://drug-discovery-resources.web.app/medchem-webinars-viewer.html")
    ics_out = args.ics_output or "webinars.ics"
    rss_out = args.rss_output or "feed.xml"
    atom_out = getattr(args, "atom_output", None) or "atom.xml"

    wrapper, webinars = load_dataset()
    generate_ics_feed(webinars, output_path=ics_out)
    generate_rss_feed(webinars, output_path=rss_out, site_url=site_url)
    generate_atom_feed(webinars, output_path=atom_out, site_url=site_url)
    print(f"✓ Generated subscribable calendar: {ics_out}")
    print(f"✓ Generated RSS 2.0 feed:           {rss_out}")
    print(f"✓ Generated Atom 1.0 feed:          {atom_out}")
    print("  Compatible with Google Chat Feeds, Slack (/feed), and Outlook.")

def cmd_email_digest(args):
    """Generate an email digest file (.eml) that opens as a pre-filled draft in Outlook."""
    from pipeline.feed_generator import create_eml_digest
    from pipeline.slack_notifier import (
        load_config, load_history, save_history,
        find_unnotified_webinars, compute_webinar_fingerprint,
        DEFAULT_HISTORY_FILE
    )
    history_file = args.history_file or DEFAULT_HISTORY_FILE
    config = load_config()
    site_url = config.get("site_url", "https://drug-discovery-resources.web.app/medchem-webinars-viewer.html")

    wrapper, webinars = load_dataset()
    history = load_history(history_file)
    new_events = find_unnotified_webinars(webinars, history, force_all=args.all)

    if not new_events:
        print(f"✓ No new upcoming webinars found since last broadcast.")
        print(f"  Run with --all to generate a digest of all upcoming webinars.")
        return

    out_eml = args.output or "latest_webinars_digest.eml"
    create_eml_digest(new_events, output_path=out_eml, recipient=args.to or "", site_url=site_url)
    print(f"✓ Created Outlook email digest: {out_eml}")
    print(f"  Includes {len(new_events)} webinar(s).")
    print(f"  Double-click '{out_eml}' in Windows to open directly in Microsoft Outlook as a pre-filled draft!")

    if args.mark_read:
        now_str = datetime.now().isoformat()
        for w in new_events:
            fp = compute_webinar_fingerprint(w)
            history["notified"][fp] = {
                "title": w.get("title", ""),
                "date": w.get("date", ""),
                "organiser": w.get("organiser", ""),
                "notified_at": now_str
            }
        save_history(history_file, history)
        print(f"  Marked {len(new_events)} webinar(s) as notified in {history_file}.")

def cmd_backup(args):
    """Create a manual timestamped backup of webinars.json."""
    path = args.path or WEBINARS_FILE
    if not os.path.exists(path):
        print(f"Error: {path} not found.")
        sys.exit(1)
    backup_path = create_backup(path, prefix="webinars_manual_backup")
    if backup_path:
        _, webinars = load_dataset(path)
        print(f"✓ Created backup of {len(webinars)} webinars: {backup_path}")
    else:
        print("❌ Failed to create backup.")
        sys.exit(1)

def cmd_validate_integrity(args):
    """Integrity check for webinars.json before builds or deployments."""
    path = args.path or WEBINARS_FILE
    min_count = getattr(args, "min_count", None) or 20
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

    webinars = data.get("webinars", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
    count = len(webinars)

    if count < min_count:
        print(f"❌ INTEGRITY FAILURE: {path} contains only {count} webinars (minimum required: {min_count})!")
        print("   This indicates the dataset may have been accidentally truncated or overwritten.")
        sys.exit(1)

    today = datetime.now().date()
    upcoming = sum(1 for w in webinars if not is_past_date(w.get("date", ""), today))
    if upcoming == 0:
        print(f"❌ INTEGRITY FAILURE: {path} contains 0 upcoming webinars!")
        sys.exit(1)

    # Check for latest backup to compare size drop
    backups = sorted(glob.glob(os.path.join(BACKUPS_DIR, "webinars_*.json")))
    if backups:
        latest_backup = backups[-1]
        try:
            with open(latest_backup, "r", encoding="utf-8") as bf:
                b_data = json.load(bf)
                b_webinars = b_data.get("webinars", []) if isinstance(b_data, dict) else b_data
                b_count = len(b_webinars)
                if b_count > 10 and count < (b_count * 0.7):
                    print(f"❌ INTEGRITY FAILURE: Current count ({count}) dropped by >30% compared to latest backup ({latest_backup}: {b_count})!")
                    sys.exit(1)
        except Exception:
            pass

    print(f"✓ Integrity verified: {count} total webinars ({upcoming} upcoming, {count - upcoming} archive).")

def cmd_rollback(args):
    """List or restore previous backups from the backups/ directory."""
    backups = sorted(glob.glob(os.path.join(BACKUPS_DIR, "webinars_*.json")))
    if not backups:
        print(f"No backups found in {BACKUPS_DIR}/.")
        return

    if args.list or (not args.file and not args.latest):
        print(f"\n📂 Available Backups in '{BACKUPS_DIR}/':")
        print("---------------------------------------------------------------------")
        for i, b in enumerate(reversed(backups), 1):
            try:
                with open(b, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    cnt = len(d.get("webinars", [])) if isinstance(d, dict) else len(d)
                    gen = d.get("generated", "Unknown") if isinstance(d, dict) else "Unknown"
            except Exception:
                cnt = "?"
                gen = "?"
            mtime = datetime.fromtimestamp(os.path.getmtime(b)).strftime("%Y-%m-%d %H:%M:%S")
            print(f"  [{i}] {os.path.basename(b)}  ({cnt} webinars | Updated: {gen} | Saved: {mtime})")
        print("---------------------------------------------------------------------")
        print("To restore the latest backup:  python manage_webinars.py rollback --latest")
        print("To restore a specific backup: python manage_webinars.py rollback --file backups/<filename>")
        return

    target = None
    if args.latest:
        target = backups[-1]
    elif args.file:
        target = args.file
        if not os.path.exists(target):
            alt = os.path.join(BACKUPS_DIR, target)
            if os.path.exists(alt):
                target = alt
            else:
                print(f"Error: Backup file not found: {args.file}")
                sys.exit(1)

    create_backup(WEBINARS_FILE, prefix="webinars_pre_rollback")
    shutil.copyfile(target, WEBINARS_FILE)
    wrapper, restored = load_dataset(WEBINARS_FILE)
    print(f"✓ Successfully restored {len(restored)} webinars from {target} into {WEBINARS_FILE}!")

def main():
    parser = argparse.ArgumentParser(description="Manage Free Med Chem & Drug Discovery Webinars")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # stats
    subparsers.add_parser("stats", help="Show dataset summary statistics")

    # check-duplicates
    subparsers.add_parser("check-duplicates", help="Audit dataset for duplicate entries")

    # deprecate-past
    p_deprecate = subparsers.add_parser("deprecate-past", help="Audit and update past webinar entries")
    p_deprecate.add_argument("--remove", action="store_true", help="Remove past events instead of flagging them")
    p_deprecate.add_argument("--dry-run", action="store_true", help="Simulate without writing to file")

    # ingest
    p_ingest = subparsers.add_parser("ingest", help="Ingest webinars from JSON file or string")
    p_ingest.add_argument("--file", help="Path to JSON file containing webinar(s)")
    p_ingest.add_argument("--text", help="Raw JSON string")
    p_ingest.add_argument("--force", action="store_true", help="Force add even if duplicate detected")

    # export-gcal
    p_export = subparsers.add_parser("export-gcal", help="Export upcoming events to Google Calendar CSV")
    p_export.add_argument("--output", default="webinars_google_calendar.csv", help="Output CSV path")
    p_export.add_argument("--all", action="store_true", help="Include past events as well as upcoming")

    # build-feeds (Calendar .ics and RSS feed.xml)
    p_feeds = subparsers.add_parser("build-feeds", help="Build webinars.ics and feed.xml for opt-in subscriptions")
    p_feeds.add_argument("--ics-output", default="webinars.ics", help="Output .ics file path")
    p_feeds.add_argument("--rss-output", default="feed.xml", help="Output .xml file path")

    # email-digest
    p_email = subparsers.add_parser("email-digest", help="Generate an Outlook .eml draft digest of new webinars")
    p_email.add_argument("--all", action="store_true", help="Include all upcoming webinars, not just new ones")
    p_email.add_argument("--to", help="Pre-filled recipient email address or distribution list")
    p_email.add_argument("--output", default="latest_webinars_digest.eml", help="Output .eml file path")
    p_email.add_argument("--mark-read", action="store_true", help="Mark included webinars as notified in history")
    p_email.add_argument("--history-file", help="Custom history tracking file path")

    # notify-slack
    p_slack = subparsers.add_parser("notify-slack", help="Broadcast newly added webinars to Slack")
    p_slack.add_argument("--dry-run", action="store_true", help="Preview Slack message without sending")
    p_slack.add_argument("--test", action="store_true", help="Send a test verification message to Slack")
    p_slack.add_argument("--mark-all-read", action="store_true", help="Mark all existing webinars as notified without sending")
    p_slack.add_argument("--force", action="store_true", help="Broadcast all upcoming webinars even if previously notified")
    p_slack.add_argument("--if-configured", action="store_true", help="Silently skip if webhook URL is not configured")
    p_slack.add_argument("--webhook-url", help="Slack Incoming Webhook URL override")
    p_slack.add_argument("--history-file", help="Custom history tracking file path")

    # backup
    p_backup = subparsers.add_parser("backup", help="Create a timestamped safety backup of webinars.json")
    p_backup.add_argument("--path", default=WEBINARS_FILE, help="Path to webinars.json")

    # rollback
    p_rollback = subparsers.add_parser("rollback", help="List or restore safety backups from backups/")
    p_rollback.add_argument("--list", action="store_true", help="List all available backups")
    p_rollback.add_argument("--latest", action="store_true", help="Restore the latest available backup")
    p_rollback.add_argument("--file", help="Specific backup file path to restore")

    # validate-integrity
    p_val = subparsers.add_parser("validate-integrity", help="Verify dataset health and prevent corrupted builds")
    p_val.add_argument("--path", default=WEBINARS_FILE, help="Path to webinars.json")
    p_val.add_argument("--min-count", type=int, default=20, help="Minimum acceptable webinar count")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    dispatch = {
        "stats": cmd_stats,
        "check-duplicates": cmd_check_duplicates,
        "deprecate-past": cmd_deprecate_past,
        "ingest": cmd_ingest,
        "export-gcal": cmd_export_gcal,
        "build-feeds": cmd_build_feeds,
        "email-digest": cmd_email_digest,
        "notify-slack": cmd_notify_slack,
        "backup": cmd_backup,
        "rollback": cmd_rollback,
        "validate-integrity": cmd_validate_integrity,
    }

    dispatch[args.command](args)

if __name__ == "__main__":
    main()
