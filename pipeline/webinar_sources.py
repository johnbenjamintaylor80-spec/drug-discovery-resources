"""
Living source registry and auto-promotion engine for Medicinal Chemistry & Drug Discovery Webinars.

Combines the curated Pass A / Pass B / Pass C source registry (pipeline/webinar_sources.json)
with dynamic extraction from live/local webinars.json so any new organiser or non-generic website
that yields an uploaded webinar is automatically promoted into Pass A on future weekly sweeps.
"""
import json
import os
import re
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

DEFAULT_SOURCES_FILE = os.path.join(os.path.dirname(__file__), "webinar_sources.json")

# Domains that are redirectors/shorteners rather than canonical event pages
REDIRECT_OR_SHORTENER_HOSTS = {
    "hubspotlinks.com",
    "lnkd.in",
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "ow.ly",
    "buff.ly",
    "rb.gy",
}


def extract_domain(url: str) -> str:
    """Return normalized lowercase hostname without leading 'www.'."""
    if not url:
        return ""
    try:
        host = urlparse(url.strip()).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def is_host_in_set(host: str, host_set: set) -> bool:
    """Return True if host matches an entry in host_set or is a subdomain of one."""
    if not host:
        return False
    h = host.lower().lstrip(".")
    for entry in host_set:
        e = entry.lower().lstrip(".")
        if h == e or h.endswith("." + e):
            return True
    return False


def is_redirect_or_shortener_url(url: str) -> bool:
    """Check if URL points to a known redirect/shortener host (e.g. HubSpot click link, lnkd.in)."""
    dom = extract_domain(url)
    return is_host_in_set(dom, REDIRECT_OR_SHORTENER_HOSTS)


def load_sources_registry(path: str = DEFAULT_SOURCES_FILE) -> Dict[str, Any]:
    """Load the curated Pass A / Pass B / Pass C registry JSON."""
    if not os.path.exists(path):
        return {
            "ignored_generic_hosts": list(REDIRECT_OR_SHORTENER_HOSTS),
            "pass_a": [],
            "pass_b": [],
            "pass_c": [],
        }
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_sources_registry(registry: Dict[str, Any], path: str = DEFAULT_SOURCES_FILE) -> None:
    """Persist an updated sources registry JSON cleanly."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _primary_organiser_name(raw_organiser: str) -> str:
    """Strip parenthetical sponsor clauses or secondary partners to identify the primary organiser."""
    name = (raw_organiser or "").strip()
    # Remove trailing parenthetical sponsor info e.g. "Scientific Update (sponsored by Lonza)"
    name = re.sub(r"\s*\((?:sponsored|hosted|supported|partner|with|fireside|in partnership)[^)]*\)", "", name, flags=re.IGNORECASE)
    # Remove comma-prefixed sponsor clauses e.g. "Drug Discovery World (DDW), supported by Bio-Techne"
    name = re.sub(r",\s*(?:sponsored|supported|lead sponsor|in partnership|co-produced|with)\b.*$", "", name, flags=re.IGNORECASE)
    return name.strip(" -–—/,")


def _matches_curated_entry(organiser: str, domain: str, entry: Dict[str, Any]) -> bool:
    """Return True if a webinar's organiser or domain already maps to a curated Pass A entry."""
    entry_domains = set(d.lower() for d in entry.get("domains", []))
    if domain and is_host_in_set(domain, entry_domains):
        return True

    org_lower = (organiser or "").lower()
    for alias in entry.get("aliases", []):
        a = alias.lower().strip()
        if not a:
            continue
        # Use word-boundary matching for short acronyms (<=4 chars) to avoid false hits like 'sci' in 'science'
        if len(a) <= 4:
            if re.search(rf"\b{re.escape(a)}\b", org_lower):
                return True
        else:
            if a in org_lower:
                return True
    return False


def build_effective_pass_a(
    webinars: List[Dict[str, Any]],
    registry: Optional[Dict[str, Any]] = None,
    registry_path: str = DEFAULT_SOURCES_FILE,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Combine curated Pass A entries with live counts from `webinars` and automatically promote
    any newly uploaded organiser or non-generic domain found in `webinars` that is not yet in Pass A.

    Returns:
        (curated_with_stats, auto_promoted_entries)
    """
    if registry is None:
        registry = load_sources_registry(registry_path)

    ignored_hosts = set(h.lower() for h in registry.get("ignored_generic_hosts", []))
    pass_b_lower = [b.lower() for b in registry.get("pass_b", [])]
    curated_entries = registry.get("pass_a", [])

    curated_counts = Counter()
    curated_observed_domains = defaultdict(set)
    unmatched_by_key: Dict[str, Dict[str, Any]] = {}

    for w in webinars:
        raw_org = (w.get("organiser") or "").strip()
        url = (w.get("url") or "").strip()
        dom = extract_domain(url)
        is_generic_dom = is_host_in_set(dom, ignored_hosts) if dom else True

        matched_idx = None
        for idx, entry in enumerate(curated_entries):
            if _matches_curated_entry(raw_org, "" if is_generic_dom else dom, entry):
                matched_idx = idx
                break

        if matched_idx is not None:
            curated_counts[matched_idx] += 1
            if dom and not is_generic_dom:
                curated_observed_domains[matched_idx].add(dom)
            continue

        # Also check if a webinar's domain is an aggregator host already covered in Pass A (e.g. xtalks.com)
        if dom and not is_generic_dom:
            for idx, entry in enumerate(curated_entries):
                entry_domains = set(d.lower() for d in entry.get("domains", []))
                if is_host_in_set(dom, entry_domains):
                    matched_idx = idx
                    break
            if matched_idx is not None:
                curated_counts[matched_idx] += 1
                continue

        # Unmatched new source from webinars.json -> auto-promote to Pass A!
        primary_org = _primary_organiser_name(raw_org) or dom or "Unknown"
        # Skip pure Pass B co-sponsors when they only appeared on a generic redirect/Zoom link without their own domain
        key = dom if (dom and not is_generic_dom) else primary_org.lower()
        if not key or key == "unknown":
            continue

        if key not in unmatched_by_key:
            unmatched_by_key[key] = {
                "name": primary_org,
                "category": "auto_promoted",
                "domains": [] if is_generic_dom else [dom],
                "aliases": [primary_org.lower()],
                "urls": [f"https://{dom}"] if (dom and not is_generic_dom) else [],
                "sample_event_urls": [url] if url else [],
                "historical_count": 0,
                "promoted_from_pass_b": any(primary_org.lower() in pb or pb in primary_org.lower() for pb in pass_b_lower),
                "notes": "Auto-promoted from webinars.json because this source previously yielded an uploaded webinar.",
            }
        rec = unmatched_by_key[key]
        rec["historical_count"] += 1
        if dom and not is_generic_dom and dom not in rec["domains"]:
            rec["domains"].append(dom)
            root_url = f"https://{dom}"
            if root_url not in rec["urls"]:
                rec["urls"].append(root_url)
        if url and len(rec["sample_event_urls"]) < 2 and url not in rec["sample_event_urls"]:
            rec["sample_event_urls"].append(url)

    curated_with_stats = []
    for idx, entry in enumerate(curated_entries):
        enriched = dict(entry)
        enriched["historical_count"] = curated_counts.get(idx, 0)
        extra_doms = sorted(d for d in curated_observed_domains.get(idx, set()) if d not in entry.get("domains", []))
        if extra_doms:
            enriched["observed_extra_domains"] = extra_doms
        curated_with_stats.append(enriched)

    auto_promoted = sorted(
        unmatched_by_key.values(),
        key=lambda x: (-x["historical_count"], x["name"].lower()),
    )
    return curated_with_stats, auto_promoted


def sync_new_sources_to_registry(
    webinars: List[Dict[str, Any]],
    registry_path: str = DEFAULT_SOURCES_FILE,
) -> List[Dict[str, Any]]:
    """
    Persist any auto-promoted sources from `webinars` into `pipeline/webinar_sources.json`
    so they become permanent curated Pass A entries. Returns the list of newly added entries.
    """
    registry = load_sources_registry(registry_path)
    _, auto_promoted = build_effective_pass_a(webinars, registry=registry)
    if not auto_promoted:
        return []

    added = []
    for item in auto_promoted:
        new_entry = {
            "name": item["name"],
            "category": "auto_promoted",
            "domains": item["domains"],
            "aliases": item["aliases"],
            "urls": item["urls"],
            "notes": item["notes"],
        }
        registry.setdefault("pass_a", []).append(new_entry)
        added.append(new_entry)

    save_sources_registry(registry, registry_path)
    return added
