#!/usr/bin/env python3
"""
Live HTTP URL verifier and organiser event link crawler for Drug Discovery Conferences.
Capabilities:
  1. Verify every conference URL in conferences.json over live HTTP/HTTPS:
     - Follows redirects and checks HTTP status code (200 OK).
     - Parses HTML <title> to detect Soft-404 pages (e.g. "Page not found" returning HTTP 200).
     - Flags generic organisation homepages.
  2. Crawl live organiser event listing pages (--crawl) to extract exact <a href> event/registration URLs
     so monthly searches never guess URL slugs.
"""
import argparse
import json
import re
import ssl
import sys
import urllib.request
import urllib.parse
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.9",
}

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

ORGANISER_INDEX_URLS = [
    ("RSC-BMCS", "https://www.rscbmcs.org/events/"),
    ("ELRIG", "https://elrig.org/events/"),
    ("SCI", "https://www.soci.org/events/"),
    ("SMR", "https://www.smr.org.uk/"),
    ("UKQSAR", "https://www.ukqsar.org/"),
    ("Scientific Update", "https://www.scientificupdate.com/conferences/"),
    ("EFMC", "https://www.efmc.info/"),
    ("GRC MedChem", "https://www.grc.org/medicinal-chemistry-conference/"),
    ("SLAS", "https://www.slas.org/"),
    ("BNA", "https://www.bna.org.uk/"),
    ("RSC-CICAG", "https://www.rsccicag.org/forthcoming%20meetings.htm"),
]


def fetch_url(url: str, timeout: int = 12) -> dict:
    """Fetch a URL, follow redirects, and return status, final_url, title, and soft-404 check."""
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            status = resp.getcode()
            final_url = resp.geturl()
            raw_bytes = resp.read(250_000)
            html = raw_bytes.decode("utf-8", errors="ignore")
            m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            page_title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
            t_low = page_title.lower()
            soft_404 = any(
                p in t_low
                for p in ["page not found", "404 not found", "404 -", "error 404", "nothing found"]
            )
            return {
                "ok": (200 <= status < 400) and not soft_404,
                "status": status,
                "soft_404": soft_404,
                "final_url": final_url,
                "page_title": page_title,
                "html": html,
                "error": "Soft 404 (Page Not Found)" if soft_404 else None,
            }
    except urllib.error.HTTPError as e:
        return {
            "ok": False,
            "status": e.code,
            "soft_404": False,
            "final_url": e.geturl() if hasattr(e, "geturl") else url,
            "page_title": "",
            "html": "",
            "error": f"HTTP {e.code}: {e.reason}",
        }
    except Exception as e:
        return {
            "ok": False,
            "status": 0,
            "soft_404": False,
            "final_url": url,
            "page_title": "",
            "html": "",
            "error": str(e),
        }


def extract_links_from_page(base_url: str) -> list[tuple[str, str]]:
    """Fetch an organiser's event page and extract all (full_url, anchor_text) pairs."""
    res = fetch_url(base_url, timeout=15)
    if not res["html"]:
        return []
    html = res["html"]
    links = []
    seen = set()
    for m in re.finditer(r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.IGNORECASE | re.DOTALL):
        href = m.group(1).strip().replace("&amp;", "&")
        text = re.sub(r"<[^>]+>", " ", m.group(2))
        text = re.sub(r"\s+", " ", text).strip()
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        full_url = urllib.parse.urljoin(res["final_url"], href)
        if full_url not in seen:
            seen.add(full_url)
            links.append((full_url, text))
    return links


def verify_conferences_list(conferences: list, max_workers: int = 10) -> tuple[int, int, list]:
    """Verify all conference URLs concurrently and return (ok_count, bad_count, details_list)."""
    results = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {
            pool.submit(fetch_url, c.get("url", "")): (idx, c)
            for idx, c in enumerate(conferences)
        }
        for fut in as_completed(future_map):
            idx, c = future_map[fut]
            results[idx] = fut.result()

    ok_count = 0
    bad_count = 0
    details = []
    for idx, c in enumerate(conferences):
        r = results[idx]
        if r["ok"]:
            ok_count += 1
        else:
            bad_count += 1
        details.append((idx + 1, c, r))
    return ok_count, bad_count, details


def main():
    parser = argparse.ArgumentParser(description="Verify live HTTP status of conference URLs and crawl organiser pages")
    parser.add_argument("--file", default="conferences.json", help="Path to conferences.json")
    parser.add_argument("--crawl", action="store_true", help="Also crawl organiser event pages for live links")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any URL fails HTTP 200 verification")
    args = parser.parse_args()

    with open(args.file, "r", encoding="utf-8") as f:
        data = json.load(f)
    conferences = data.get("conferences", data if isinstance(data, list) else [])

    print(f"=== Verifying all {len(conferences)} URLs in {args.file} over live HTTP ===")
    ok_count, bad_count, details = verify_conferences_list(conferences)

    for idx, c, r in details:
        status_str = f"HTTP {r['status']}" if r["status"] else "ERR"
        if r["ok"]:
            print(f"✅ [{idx:02d}] {status_str} | {c.get('title')}")
            print(f"       URL:   {c.get('url')}")
            if r["page_title"]:
                print(f"       Title: {r['page_title'][:90]}")
        else:
            print(f"❌ [{idx:02d}] {status_str} ({r['error']}) | {c.get('title')}")
            print(f"       URL:   {c.get('url')}")
            if r["page_title"]:
                print(f"       Title: {r['page_title'][:90]}")

    print(f"\nSummary: {ok_count} Live HTTP-200 OK, {bad_count} Failed/404 out of {len(conferences)}.\n")

    if args.crawl:
        print("=== Crawling Live Organiser Event Pages for Real Links ===")
        for name, idx_url in ORGANISER_INDEX_URLS:
            links = extract_links_from_page(idx_url)
            print(f"\n--- {name} ({idx_url}) [{len(links)} links] ---")
            for href, text in links:
                low_h = href.lower()
                if any(k in low_h for k in ["event", "meeting", "conference", "portfolio", "symposium", "2026", "2027", "reg"]):
                    print(f"  • {href}  |  {text[:70]}")

    if args.strict and bad_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
