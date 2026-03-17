"""
email_scraper.py — Optional module: harvest contact emails from business websites.

Given a list of business records (each with a Website field),
this module visits each website, parses the HTML, and extracts
email addresses found in:
  - mailto: links
  - plain text patterns (regex)
  - the /contact page if no emails found on the homepage

Usage:
    from scraper.email_scraper import enrich_with_emails
    records = enrich_with_emails(records, timeout=8, max_workers=5)
"""

import re
import logging
import requests
from typing import List, Dict, Any, Set
from urllib.parse import urljoin, urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

from scraper.utils import setup_logger

logger = setup_logger()

# Regex for matching email addresses
EMAIL_REGEX = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
    re.IGNORECASE,
)

# Common "contact" page URL suffixes to try as a fallback
CONTACT_PATHS = ["/contact", "/contact-us", "/contactus", "/about"]

# User-Agent to use for website requests
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _fetch_html(url: str, timeout: int = 8) -> str:
    """Fetch raw HTML from a URL. Returns empty string on failure."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        resp.raise_for_status()
        return resp.text
    except Exception as exc:
        logger.debug(f"Could not fetch {url}: {exc}")
        return ""


def _extract_emails_from_html(html: str) -> Set[str]:
    """Extract unique email addresses from an HTML string."""
    emails = set(EMAIL_REGEX.findall(html))
    # Filter out obviously invalid/image/asset emails
    filtered = {
        e for e in emails
        if not any(e.endswith(ext) for ext in [".png", ".jpg", ".gif", ".svg"])
        and "example" not in e
        and "youremail" not in e
    }
    return filtered


def _scrape_emails_from_website(website: str, timeout: int = 8) -> str:
    """
    Visit a business website and attempt to collect email addresses.

    Steps:
      1. Fetch homepage HTML → extract emails
      2. If none found, try common /contact paths
      3. Return comma-separated emails, or "" if none found
    """
    if not website or website in ("No Website", ""):
        return ""

    # Normalise URL
    if not website.startswith(("http://", "https://")):
        website = "https://" + website

    homepage_html = _fetch_html(website, timeout)
    emails = _extract_emails_from_html(homepage_html)

    if not emails:
        # Try contact sub-pages
        base = urlparse(website)
        for path in CONTACT_PATHS:
            contact_url = f"{base.scheme}://{base.netloc}{path}"
            html = _fetch_html(contact_url, timeout)
            emails = _extract_emails_from_html(html)
            if emails:
                break

    return ", ".join(sorted(emails)) if emails else ""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def enrich_with_emails(
    records: List[Dict[str, Any]],
    timeout: int = 8,
    max_workers: int = 5,
) -> List[Dict[str, Any]]:
    """
    Enrich a list of business records with email addresses scraped from websites.

    Only processes records where Website_Status == "Has Website".
    Adds an "Email" field to each record.

    Args:
        records:     List of business record dicts.
        timeout:     HTTP request timeout in seconds.
        max_workers: Number of parallel threads for fetching websites.

    Returns:
        Updated list of records with "Email" field added.
    """
    # Separate records with and without websites
    to_fetch = [
        (i, r) for i, r in enumerate(records)
        if r.get("Website_Status") == "Has Website"
        and r.get("Website") not in ("", "No Website")
    ]

    if not to_fetch:
        logger.info("No records with websites to enrich.")
        for r in records:
            r.setdefault("Email", "")
        return records

    logger.info(
        f"Scraping emails from {len(to_fetch)} websites "
        f"(using {max_workers} parallel workers) …"
    )

    # Initialize all records with empty Email field
    for r in records:
        r["Email"] = ""

    def _fetch(idx_record):
        idx, record = idx_record
        website = record.get("Website", "")
        email = _scrape_emails_from_website(website, timeout)
        return idx, email

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_fetch, item): item for item in to_fetch}
        done = 0
        for future in as_completed(futures):
            idx, email = future.result()
            records[idx]["Email"] = email
            done += 1
            if done % 10 == 0:
                logger.info(f"  Email progress: {done}/{len(to_fetch)}")

    found = sum(1 for r in records if r.get("Email"))
    logger.info(f"Email enrichment done. Found emails for {found}/{len(to_fetch)} sites.")

    return records
