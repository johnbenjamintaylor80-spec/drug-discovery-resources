"""
Slack notification engine for Free Med Chem & Drug Discovery Webinars.
Broadcasts newly added upcoming webinars to a designated Slack channel via Incoming Webhook.
"""
import os
import sys
import json
import hashlib
import urllib.request
import urllib.error
from datetime import datetime, date
from typing import Dict, Any, List, Tuple, Optional, Set

from pipeline.webinar_schema import normalize_url, is_past_date

DEFAULT_HISTORY_FILE = ".slack_webinar_history.json"
DEFAULT_CONFIG_FILE = ".slack_config.json"
DEFAULT_SITE_URL = "https://drug-discovery-resources.web.app/medchem-webinars-viewer.html"

def compute_webinar_fingerprint(webinar: Dict[str, Any]) -> str:
    """Generate a deterministic 16-character fingerprint hash for a webinar."""
    title_norm = str(webinar.get("title", "")).strip().lower()
    date_norm = str(webinar.get("date", "")).strip()
    url_norm = normalize_url(str(webinar.get("url", "")))
    org_norm = str(webinar.get("organiser", "")).strip().lower()
    raw = f"{date_norm}|{url_norm}|{title_norm}|{org_norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

def load_config(config_path: str = DEFAULT_CONFIG_FILE) -> Dict[str, Any]:
    """Load configuration from file and/or environment variables."""
    cfg = {
        "webhook_url": os.environ.get("SLACK_WEBHOOK_URL", ""),
        "site_url": os.environ.get("WEBINARS_SITE_URL", DEFAULT_SITE_URL),
        "channel_mention": ""
    }
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    if data.get("webhook_url"):
                        cfg["webhook_url"] = data.get("webhook_url")
                    if data.get("site_url"):
                        cfg["site_url"] = data.get("site_url")
                    if data.get("channel_mention"):
                        cfg["channel_mention"] = data.get("channel_mention")
        except Exception as e:
            print(f"Warning: Could not read {config_path}: {e}")
    return cfg

def load_history(history_path: str = DEFAULT_HISTORY_FILE) -> Dict[str, Any]:
    """Load dictionary of previously notified webinar fingerprints."""
    if not os.path.exists(history_path):
        return {"notified": {}, "last_broadcast": None}
    try:
        with open(history_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return {
                    "notified": data.get("notified", {}),
                    "last_broadcast": data.get("last_broadcast")
                }
    except Exception as e:
        print(f"Warning: Could not read {history_path}: {e}")
    return {"notified": {}, "last_broadcast": None}

def save_history(history_path: str, history_data: Dict[str, Any]):
    """Persist history record to disk."""
    history_data["last_updated"] = datetime.now().isoformat()
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history_data, f, indent=2)

def mark_all_as_notified(webinars: List[Dict[str, Any]], history_path: str = DEFAULT_HISTORY_FILE) -> int:
    """Mark all currently existing webinars as notified without sending a message."""
    history = load_history(history_path)
    count = 0
    now_str = datetime.now().isoformat()
    for w in webinars:
        fp = compute_webinar_fingerprint(w)
        if fp not in history["notified"]:
            history["notified"][fp] = {
                "title": w.get("title", ""),
                "date": w.get("date", ""),
                "organiser": w.get("organiser", ""),
                "notified_at": now_str
            }
            count += 1
    save_history(history_path, history)
    return count

def find_unnotified_webinars(
    webinars: List[Dict[str, Any]], 
    history: Dict[str, Any],
    reference_date: Optional[date] = None,
    force_all: bool = False
) -> List[Dict[str, Any]]:
    """Identify upcoming webinars that have not yet been notified."""
    if reference_date is None:
        reference_date = datetime.now().date()

    notified_set = set(history.get("notified", {}).keys())
    candidates = []

    for w in webinars:
        w_date = w.get("date", "")
        # Skip past webinars
        if is_past_date(w_date, reference_date):
            continue

        fp = compute_webinar_fingerprint(w)
        if force_all or (fp not in notified_set):
            candidates.append(w)

    # Sort chronologically by date
    candidates.sort(key=lambda x: (x.get("date", "9999-99-99"), x.get("timeLocal", "")))
    return candidates

def format_date_human(date_str: str) -> str:
    """Format YYYY-MM-DD into a readable format e.g. 'Thu 15 Oct 2026'."""
    try:
        dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
        return dt.strftime("%a, %d %b %Y")
    except Exception:
        return date_str

def build_slack_block_kit_payload(
    new_webinars: List[Dict[str, Any]],
    site_url: str = DEFAULT_SITE_URL,
    channel_mention: str = ""
) -> Dict[str, Any]:
    """
    Construct a Slack Block Kit JSON message for new webinars.
    Respects Slack's 50-block limit by summarising if list is very large.
    """
    count = len(new_webinars)
    noun = "Webinar" if count == 1 else "Webinars"
    
    fallback_text = f"🧪 {count} New Med Chem & Drug Discovery {noun} Uploaded!"
    
    intro_lines = []
    if channel_mention:
        intro_lines.append(f"{channel_mention} ")
    intro_lines.append(f"We've added *{count} new upcoming drug discovery & med chem {noun.lower()}* to the site:")
    intro_text = "".join(intro_lines)

    blocks: List[Dict[str, Any]] = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"🧪 New Drug Discovery & Med Chem {noun}",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": intro_text
            }
        },
        {"type": "divider"}
    ]

    # Show up to 8 webinars with full rich cards
    DISPLAY_LIMIT = 8
    primary_batch = new_webinars[:DISPLAY_LIMIT]
    overflow = new_webinars[DISPLAY_LIMIT:]

    for w in primary_batch:
        title = w.get("title", "Untitled Webinar").strip()
        url = w.get("url", site_url).strip()
        organiser = w.get("organiser", "TBC").strip()
        speakers = w.get("speakers", "TBC").strip()
        date_str = format_date_human(w.get("date", ""))
        time_local = w.get("timeLocal", "").strip() or "TBC"
        tags = w.get("tags", [])
        summary = w.get("summary", "").strip()

        # Format tag badges
        tag_str = " ".join([f"`{t}`" for t in tags[:4]]) if tags else ""

        # Title as link if url exists
        if url:
            title_md = f"*<{url}|{title}>*"
        else:
            title_md = f"*{title}*"

        meta_parts = [
            f"📅 *{date_str}* at *{time_local}* (London)",
            f"🏢 *{organiser}*" + (f" • _{speakers}_" if speakers and speakers.upper() != "TBC" else "")
        ]
        if tag_str:
            meta_parts.append(f"🏷️ {tag_str}")

        text_block = f"{title_md}\n" + "\n".join(meta_parts)
        if summary:
            # Truncate summary if very long
            truncated_summary = summary if len(summary) <= 220 else summary[:217] + "..."
            text_block += f"\n> {truncated_summary}"

        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": text_block
            }
        })
        blocks.append({"type": "divider"})

    # If there are more than 8 webinars, add a bulleted list for remaining
    if overflow:
        overflow_lines = [f"*Plus {len(overflow)} more upcoming events:*"]
        for extra in overflow:
            e_title = extra.get("title", "")
            e_date = format_date_human(extra.get("date", ""))
            e_org = extra.get("organiser", "")
            e_url = extra.get("url", site_url)
            overflow_lines.append(f"• <{e_url}|{e_title}> ({e_date}, {e_org})")
        
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "\n".join(overflow_lines)
            }
        })
        blocks.append({"type": "divider"})

    # Action block with primary link button to site
    blocks.append({
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "🌐 Open Full Webinars Portal",
                    "emoji": True
                },
                "url": site_url,
                "style": "primary"
            }
        ]
    })

    # Context footer note
    blocks.append({
        "type": "context",
        "elements": [
            {
                "type": "mrkdwn",
                "text": "Times shown in London local time. Access 1-click Google Calendar & .ICS downloads on the portal."
            }
        ]
    })

    return {
        "text": fallback_text,
        "blocks": blocks
    }

def build_test_payload(site_url: str = DEFAULT_SITE_URL) -> Dict[str, Any]:
    """Generate a quick test payload to verify Slack webhook configuration."""
    return {
        "text": "🧪 Med Chem Webinars Slackbot connection test: SUCCESS!",
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "🧪 Med Chem Webinars Bot Connection Test",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "🎉 *Your Slackbot webhook is connected and working perfectly!*\n\nWhen you upload new webinars and run the notification step, new events will be formatted and announced right here."
                }
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {
                            "type": "plain_text",
                            "text": "🌐 Visit Webinars Viewer",
                            "emoji": True
                        },
                        "url": site_url
                    }
                ]
            }
        ]
    }

def post_to_slack(webhook_url: str, payload: Dict[str, Any]) -> Tuple[bool, str]:
    """Send JSON payload to Slack Incoming Webhook URL."""
    if not webhook_url or not webhook_url.startswith("http"):
        return False, "Invalid or missing Webhook URL. Please set SLACK_WEBHOOK_URL or configure .slack_config.json"

    data_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=data_bytes,
        headers={"Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            if resp.status == 200 and body == "ok":
                return True, "ok"
            return True, f"HTTP {resp.status}: {body}"
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, f"HTTP Error {e.code}: {e.reason} ({err_body})"
    except urllib.error.URLError as e:
        return False, f"URL Error: {e.reason}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"
