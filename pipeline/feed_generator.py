"""
Feed & Calendar generation module for Free Med Chem & Drug Discovery Webinars.
Provides permission-free, opt-in notification channels:
  1. Subscribable iCalendar (webinars.ics) - Auto-syncs directly into Outlook/Google Calendar
  2. RSS/Atom Feed (feed.xml) - Subscribable via Slack's native `/feed` command or RSS readers
  3. Pre-formatted Email Digest (.eml / .html) - Ready-to-send opt-in update for colleagues
"""
import os
import re
import html
from datetime import datetime, date, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate
from typing import Dict, Any, List, Optional, Tuple

from pipeline.webinar_schema import normalize_url, is_past_date, parse_london_time_range
from pipeline.slack_notifier import compute_webinar_fingerprint, format_date_human

DEFAULT_SITE_URL = "https://drug-discovery-resources.web.app/medchem-webinars-viewer.html"

def ics_escape(text: str) -> str:
    """Escape special characters for iCalendar RFC 5545."""
    if not text:
        return ""
    return str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

def fold_ics_line(line: str, max_len: int = 74) -> str:
    """Fold lines exceeding 75 octets per RFC 5545 specification."""
    if len(line.encode("utf-8")) <= max_len:
        return line
    parts = []
    remaining = line
    while len(remaining.encode("utf-8")) > max_len:
        # Slice safely
        cutoff = max_len
        while cutoff > 0 and len(remaining[:cutoff].encode("utf-8")) > max_len:
            cutoff -= 1
        parts.append(remaining[:cutoff])
        remaining = " " + remaining[cutoff:]
    parts.append(remaining)
    return "\r\n".join(parts)

def generate_ics_feed(
    webinars: List[Dict[str, Any]], 
    output_path: str = "webinars.ics",
    reference_date: Optional[date] = None
) -> str:
    """
    Generate an RFC 5545 compliant subscribable iCalendar (.ics) file.
    Colleagues can subscribe to this URL in Outlook or Google Calendar.
    """
    if reference_date is None:
        reference_date = datetime.now().date()

    # Filter to upcoming events only
    upcoming = [w for w in webinars if not is_past_date(w.get("date", ""), reference_date)]
    upcoming.sort(key=lambda x: (x.get("date", "9999-99-99"), x.get("timeLocal", "")))

    now_utc = datetime.now(timezone.utc)
    dtstamp = now_utc.strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Drug Discovery Resources//Med Chem Webinars//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Free Med Chem & Drug Discovery Webinars",
        "X-WR-CALDESC:Curated schedule of free webinars, symposia, and flash talks in medicinal chemistry, computational chemistry, and drug discovery.",
        "X-WR-TIMEZONE:Europe/London",
        "REFRESH-INTERVAL;VALUE=DURATION:P1D",
        "X-PUBLISHED-TTL:P1D"
    ]

    for i, w in enumerate(upcoming):
        date_str = str(w.get("date", "")).strip()
        if not date_str:
            continue
        date_compact = date_str.replace("-", "")
        times = parse_london_time_range(w.get("timeLocal", ""))
        fp = compute_webinar_fingerprint(w)
        uid = f"{date_compact}-{fp}@drugdiscoveryresources.web.app"

        title = w.get("title", "Untitled Webinar")
        organiser = w.get("organiser", "TBC")
        speakers = w.get("speakers", "TBC")
        summary = w.get("summary", "")
        url = w.get("url", "")
        tags = w.get("tags", [])

        desc_parts = []
        if summary:
            desc_parts.append(summary)
        if speakers and speakers.upper() != "TBC":
            desc_parts.append(f"Speaker(s): {speakers}")
        if organiser:
            desc_parts.append(f"Organiser: {organiser}")
        if tags:
            desc_parts.append(f"Tags: {', '.join(tags)}")
        if url:
            desc_parts.append(f"Registration Link: {url}")
        desc_parts.append("(Times shown in London local time. Check registration page to confirm details.)")
        full_description = "\n\n".join(desc_parts)

        lines.append("BEGIN:VEVENT")
        lines.append(fold_ics_line(f"UID:{uid}"))
        lines.append(f"DTSTAMP:{dtstamp}")

        if times:
            lines.append(f"DTSTART;TZID=Europe/London:{date_compact}T{times[0]}")
            lines.append(f"DTEND;TZID=Europe/London:{date_compact}T{times[1]}")
        else:
            try:
                parts = [int(p) for p in date_str.split("-")]
                d_cur = date(parts[0], parts[1], parts[2])
                d_next = d_cur + timedelta(days=1)
                next_compact = d_next.strftime("%Y%m%d")
            except Exception:
                next_compact = date_compact
            lines.append(f"DTSTART;VALUE=DATE:{date_compact}")
            lines.append(f"DTEND;VALUE=DATE:{next_compact}")

        lines.append(fold_ics_line(f"SUMMARY:{ics_escape(title)}"))
        lines.append(fold_ics_line(f"DESCRIPTION:{ics_escape(full_description)}"))
        if url:
            lines.append(fold_ics_line(f"URL:{url}"))
        if organiser:
            lines.append(fold_ics_line(f"ORGANIZER;CN={ics_escape(organiser)}:mailto:noreply@drugdiscoveryresources.invalid"))
        lines.append("STATUS:CONFIRMED")
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    content = "\r\n".join(lines) + "\r\n"

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)

    return content

def generate_rss_feed(
    webinars: List[Dict[str, Any]], 
    output_path: str = "feed.xml",
    site_url: str = DEFAULT_SITE_URL,
    reference_date: Optional[date] = None
) -> str:
    """
    Generate an RSS 2.0 XML feed.
    Compliant with strict RSS 2.0 specifications (no future pubDates, clean HTML).
    """
    if reference_date is None:
        reference_date = datetime.now().date()

    upcoming = [w for w in webinars if not is_past_date(w.get("date", ""), reference_date)]
    upcoming.sort(key=lambda x: (x.get("date", "9999-99-99"), x.get("timeLocal", "")))

    now_utc = datetime.now(timezone.utc)
    now_rfc822 = formatdate(now_utc.timestamp(), usegmt=True)

    items_xml = []
    for w in upcoming:
        title = html.escape(w.get("title", "Webinar"))
        url = html.escape(w.get("url", site_url))
        date_human = format_date_human(w.get("date", ""))
        time_local = w.get("timeLocal", "TBC")
        organiser = html.escape(w.get("organiser", "TBC"))
        speakers = html.escape(w.get("speakers", "TBC"))
        summary = html.escape(w.get("summary", ""))
        tags = [html.escape(t) for t in w.get("tags", [])]
        fp = compute_webinar_fingerprint(w)

        # In RSS specifications, pubDate must represent when the item was published
        # and MUST NOT be in the future, otherwise validators and feed readers reject it.
        item_pubdate = now_rfc822

        tags_text = ", ".join(tags) if tags else "Drug Discovery"

        desc_content = f"""
        <p><strong>Date:</strong> {date_human} at {time_local} (London local time)</p>
        <p><strong>Organiser:</strong> {organiser} {f"| <strong>Speaker:</strong> {speakers}" if speakers and speakers.upper() != "TBC" else ""}</p>
        <p><strong>Topics:</strong> {tags_text}</p>
        {f"<p>{summary}</p>" if summary else ""}
        <p>
          <a href="{url}">Register for this webinar</a> | 
          <a href="{site_url}">View on Webinars Portal</a>
        </p>
        """

        items_xml.append(f"""    <item>
      <title>[{w.get('date')}] {title}</title>
      <link>{url}</link>
      <guid isPermaLink="false">{fp}</guid>
      <pubDate>{item_pubdate}</pubDate>
      <description><![CDATA[{desc_content.strip()}]]></description>
    </item>""")

    feed_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Free Med Chem &amp; Drug Discovery Webinars</title>
    <link>{site_url}</link>
    <description>Curated schedule of upcoming free webinars, symposia, and flash talks in medicinal chemistry, computational chemistry, and drug discovery.</description>
    <language>en-gb</language>
    <lastBuildDate>{now_rfc822}</lastBuildDate>
    <atom:link href="https://drug-discovery-resources.web.app/feed.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(items_xml)}
  </channel>
</rss>
"""
    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(feed_content)

    return feed_content

def generate_atom_feed(
    webinars: List[Dict[str, Any]], 
    output_path: str = "atom.xml",
    site_url: str = DEFAULT_SITE_URL,
    reference_date: Optional[date] = None
) -> str:
    """
    Generate an RFC 4287 compliant Atom 1.0 XML feed.
    Google Chat's Feeds app and many modern aggregators natively prefer Atom.
    """
    if reference_date is None:
        reference_date = datetime.now().date()

    upcoming = [w for w in webinars if not is_past_date(w.get("date", ""), reference_date)]
    upcoming.sort(key=lambda x: (x.get("date", "9999-99-99"), x.get("timeLocal", "")))

    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    entries_xml = []
    for w in upcoming:
        title = html.escape(w.get("title", "Webinar"))
        url = html.escape(w.get("url", site_url))
        date_human = format_date_human(w.get("date", ""))
        time_local = w.get("timeLocal", "TBC")
        organiser = html.escape(w.get("organiser", "TBC"))
        speakers = html.escape(w.get("speakers", "TBC"))
        summary = html.escape(w.get("summary", ""))
        tags = [html.escape(t) for t in w.get("tags", [])]
        fp = compute_webinar_fingerprint(w)

        tags_text = ", ".join(tags) if tags else "Drug Discovery"

        content_html = f"""
        <p><strong>Date:</strong> {date_human} at {time_local} (London local time)</p>
        <p><strong>Organiser:</strong> {organiser} {f"| <strong>Speaker:</strong> {speakers}" if speakers and speakers.upper() != "TBC" else ""}</p>
        <p><strong>Topics:</strong> {tags_text}</p>
        {f"<p>{summary}</p>" if summary else ""}
        <p>
          <a href="{url}">Register for this webinar</a> | 
          <a href="{site_url}">View on Webinars Portal</a>
        </p>
        """

        entries_xml.append(f"""  <entry>
    <title>[{w.get('date')}] {title}</title>
    <link href="{url}" rel="alternate"/>
    <id>tag:drugdiscoveryresources.web.app,{w.get('date')}:{fp}</id>
    <updated>{now_iso}</updated>
    <summary>{summary}</summary>
    <content type="html"><![CDATA[{content_html.strip()}]]></content>
    <author>
      <name>{organiser}</name>
    </author>
  </entry>""")

    feed_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Free Med Chem &amp; Drug Discovery Webinars</title>
  <subtitle>Curated schedule of upcoming free webinars, symposia, and flash talks in medicinal chemistry, computational chemistry, and drug discovery.</subtitle>
  <link href="{site_url}" rel="alternate"/>
  <link href="https://drug-discovery-resources.web.app/atom.xml" rel="self" type="application/atom+xml"/>
  <id>https://drug-discovery-resources.web.app/atom.xml</id>
  <updated>{now_iso}</updated>
{chr(10).join(entries_xml)}
</feed>
"""
    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(feed_xml)

    return feed_xml

def build_email_digest_html(
    new_webinars: List[Dict[str, Any]],
    site_url: str = DEFAULT_SITE_URL
) -> str:
    """Generate modern, clean HTML email body for newly added webinars."""
    count = len(new_webinars)
    noun = "Webinar" if count == 1 else "Webinars"

    cards_html = []
    for w in new_webinars:
        title = html.escape(w.get("title", ""))
        url = html.escape(w.get("url", site_url))
        date_str = format_date_human(w.get("date", ""))
        time_local = html.escape(w.get("timeLocal", "TBC"))
        organiser = html.escape(w.get("organiser", "TBC"))
        speakers = html.escape(w.get("speakers", "TBC"))
        summary = html.escape(w.get("summary", ""))
        tags = [html.escape(t) for t in w.get("tags", [])]
        tags_badges = "".join([f'<span style="display:inline-block;background:#eff6ff;color:#1e40af;border:1px solid #bfdbfe;padding:2px 8px;border-radius:12px;font-size:11px;margin-right:4px;">{t}</span>' for t in tags[:4]])

        speaker_text = f" &bull; <em>{speakers}</em>" if speakers and speakers.upper() != "TBC" else ""

        cards_html.append(f"""
        <div style="margin-bottom:20px;padding:16px;border:1px solid #e2e8f0;border-radius:8px;background-color:#ffffff;">
          <h3 style="margin-top:0;margin-bottom:8px;font-size:16px;line-height:1.4;">
            <a href="{url}" style="color:#1d4ed8;text-decoration:none;">{title}</a>
          </h3>
          <div style="font-size:13px;color:#475569;margin-bottom:8px;">
            <strong>📅 {date_str}</strong> at <strong>{time_local}</strong> (London local time)<br/>
            <strong>🏢 {organiser}</strong>{speaker_text}
          </div>
          {f'<div style="margin-bottom:10px;">{tags_badges}</div>' if tags_badges else ''}
          {f'<p style="font-size:13px;color:#334155;line-height:1.5;margin-bottom:10px;">{summary}</p>' if summary else ''}
          <div style="font-size:13px;">
            <a href="{url}" style="display:inline-block;background-color:#2563eb;color:#ffffff;padding:6px 14px;border-radius:5px;text-decoration:none;font-weight:500;font-size:12px;">Register &rarr;</a>
          </div>
        </div>
        """)

    html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8"/>
  <title>New Med Chem Webinars Added</title>
</head>
<body style="font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;margin:0;padding:20px;background-color:#f8fafc;color:#1e293b;">
  <div style="max-width:640px;margin:0 auto;background:#ffffff;border-radius:10px;padding:24px;border:1px solid #e2e8f0;">
    <div style="border-bottom:2px solid #2563eb;padding-bottom:14px;margin-bottom:20px;">
      <h2 style="margin:0;color:#0f172a;font-size:20px;">🧪 New Drug Discovery & Med Chem {noun}</h2>
      <p style="margin:6px 0 0 0;font-size:14px;color:#64748b;">
        {count} new upcoming event(s) have been added to our webinar portal.
      </p>
    </div>

    {''.join(cards_html)}

    <div style="text-align:center;margin-top:24px;padding-top:20px;border-top:1px solid #e2e8f0;">
      <a href="{site_url}" style="display:inline-block;background-color:#0f172a;color:#ffffff;padding:10px 20px;border-radius:6px;text-decoration:none;font-weight:600;font-size:14px;">
        🌐 Open Full Webinars Portal
      </a>
      <p style="font-size:12px;color:#94a3b8;margin-top:12px;">
        Export calendar files (.ics), Google Calendar sync, and category filtering available on the portal.<br/>
        You received this email because you opted in to Med Chem Webinar alerts.
      </p>
    </div>
  </div>
</body>
</html>"""
    return html_content

def create_eml_digest(
    new_webinars: List[Dict[str, Any]],
    output_path: str = "latest_webinars_digest.eml",
    recipient: str = "",
    site_url: str = DEFAULT_SITE_URL
) -> str:
    """Create an RFC 822 .eml file that opens directly in Outlook as a pre-filled draft."""
    count = len(new_webinars)
    noun = "Webinar" if count == 1 else "Webinars"
    subject = f"🧪 {count} New Med Chem & Drug Discovery {noun} Added"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    if recipient:
        msg["To"] = recipient
    msg["Date"] = formatdate(localtime=True)

    plain_text_lines = [f"{count} New Med Chem & Drug Discovery {noun} Added:\n"]
    for w in new_webinars:
        plain_text_lines.append(f"• {w.get('title')} ({w.get('date')} at {w.get('timeLocal')}) - {w.get('organiser')}")
        plain_text_lines.append(f"  Register: {w.get('url')}\n")
    plain_text_lines.append(f"View all on portal: {site_url}")

    msg.attach(MIMEText("\n".join(plain_text_lines), "plain", "utf-8"))
    msg.attach(MIMEText(build_email_digest_html(new_webinars, site_url), "html", "utf-8"))

    content = msg.as_string()
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    return output_path
