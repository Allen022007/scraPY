"""
scraper.py — Google Maps scraper using Playwright (browser automation).

NO API KEY NEEDED. Completely free.

How it works:
  1. Opens a real Chromium browser (headless or visible)
  2. Navigates to google.com/maps
  3. Searches for e.g. "restaurants in Chennai, Tamil Nadu"
  4. Scrolls the results panel to load all listings
  5. Clicks each listing → extracts name, address, phone, rating, website
  6. Tags Website_Status as "Has Website" or "No Website"
  7. Deduplicates across city/category runs
"""

import re
import time
import logging
from typing import List, Dict, Any, Optional

from playwright.sync_api import sync_playwright, Page, TimeoutError as PlaywrightTimeout

from scraper.utils import DeduplicationTracker, random_sleep, setup_logger

logger = setup_logger()

# ---------------------------------------------------------------------------
# Business categories to search
# ---------------------------------------------------------------------------

DEFAULT_CATEGORIES: List[str] = [
    "restaurants",
    "gyms",
    "salons",
    "dentists",
    "clinics",
    "bakeries",
    "coaching centres",
    "real estate agencies",
]

# ---------------------------------------------------------------------------
# Selectors (as of early 2025 Google Maps layout)
# ---------------------------------------------------------------------------

SEL_RESULT_ITEMS  = 'a[href*="/maps/place/"]'   # links in results panel
SEL_RESULTS_PANEL = 'div[role="feed"]'           # scrollable results list
SEL_NAME          = 'h1.DUwDvf, h1[class*="fontHeadlineLarge"]'
SEL_ADDRESS       = 'button[data-item-id="address"] .Io6YTe'
SEL_PHONE         = 'button[data-item-id^="phone"] .Io6YTe'
SEL_WEBSITE       = 'a[data-item-id="authority"]'
SEL_RATING        = 'div.F7nice span[aria-hidden="true"]'
SEL_REVIEWS       = 'div.F7nice span[aria-label*="review"]'
SEL_CATEGORY      = 'button.DkEaL'


# ---------------------------------------------------------------------------
# Core Scraper
# ---------------------------------------------------------------------------

class GoogleMapsScraper:
    """
    Playwright-based Google Maps scraper.

    Args:
        max_results: Max listings to collect per (city, category) pair.
        headless:    Run browser invisibly (True) or show it (False).
    """

    def __init__(self, max_results: int = 50, headless: bool = True) -> None:
        self.max_results = max_results
        self.headless    = headless
        self.dedup       = DeduplicationTracker()

    # ------------------------------------------------------------------
    # Public: scrape all city × category combinations
    # ------------------------------------------------------------------

    def scrape(
        self,
        cities: List[str],
        categories: List[str] = DEFAULT_CATEGORIES,
        progress_callback=None,
    ) -> List[Dict[str, Any]]:
        """
        Main entry point. Opens one browser session and iterates all
        (city, category) pairs.
        """
        all_records: List[Dict[str, Any]] = []

        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=self.headless,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            context = browser.new_context(
                viewport={"width": 1280, "height": 900},
                locale="en-US",
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                ),
            )
            page = context.new_page()

            for city in cities:
                for category in categories:
                    logger.info(f"Searching: {category} in {city} …")
                    try:
                        records = self._scrape_one(page, city, category)
                    except Exception as exc:
                        logger.warning(
                            f"Failed: {category} in {city} → {exc}"
                        )
                        records = []

                    if progress_callback:
                        progress_callback(city, category, len(records))
                    all_records.extend(records)
                    random_sleep(2.0, 4.0)   # polite pause between searches

            browser.close()

        logger.info(
            f"Scrape complete. Total: {len(all_records)} records "
            f"({self.dedup.seen_count()} unique)."
        )
        return all_records

    # ------------------------------------------------------------------
    # Private: one (city, category) search
    # ------------------------------------------------------------------

    def _scrape_one(
        self, page: Page, city: str, category: str
    ) -> List[Dict[str, Any]]:
        """Search and collect listings for a single city/category pair."""
        query = f"{category} in {city}, Tamil Nadu, India"
        url   = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"

        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        random_sleep(2.0, 3.5)

        # Dismiss consent / cookie banners if present
        self._dismiss_popups(page)

        # Collect all listing URLs by scrolling the results panel
        listing_urls = self._collect_listing_urls(page)
        logger.info(f"  Found {len(listing_urls)} listings for '{category}' in {city}")

        records: List[Dict[str, Any]] = []
        for url in listing_urls[:self.max_results]:
            # Use the URL as a dedup key (contains the place name/cid)
            dedup_key = url.split("?")[0]
            if self.dedup.is_duplicate(dedup_key):
                continue

            record = self._extract_listing(page, url, category, city)
            if record:
                self.dedup.mark_seen(dedup_key)
                records.append(record)
                random_sleep(1.0, 2.5)

        return records

    # ------------------------------------------------------------------
    # Private: scroll results panel & collect listing URLs
    # ------------------------------------------------------------------

    def _collect_listing_urls(self, page: Page) -> List[str]:
        """Scroll the left panel to load all results and return their URLs."""
        urls: List[str] = []
        seen: set = set()

        try:
            panel = page.locator(SEL_RESULTS_PANEL).first
            panel.wait_for(timeout=10000)
        except PlaywrightTimeout:
            # No results panel — maybe a single result opened directly
            logger.debug("No results panel found; may be a direct place page.")
            return []

        prev_count = 0
        no_change_rounds = 0

        for _ in range(30):   # max 30 scroll attempts
            # Collect all visible listing links
            links = page.locator(SEL_RESULT_ITEMS).all()
            for link in links:
                href = link.get_attribute("href") or ""
                if "/maps/place/" in href and href not in seen:
                    seen.add(href)
                    urls.append(href)

            if len(urls) >= self.max_results:
                break

            # Check for "end of results" message
            end_text = page.locator('span.HlvSq').all()
            if end_text:
                break

            if len(urls) == prev_count:
                no_change_rounds += 1
                if no_change_rounds >= 3:
                    break   # No new results after 3 scrolls — stop
            else:
                no_change_rounds = 0

            prev_count = len(urls)

            # Scroll the panel
            try:
                panel.evaluate("el => el.scrollBy(0, 1200)")
            except Exception:
                page.mouse.wheel(0, 1200)

            random_sleep(1.5, 2.5)

        return urls[:self.max_results]

    # ------------------------------------------------------------------
    # Private: open one listing and extract its data
    # ------------------------------------------------------------------

    def _extract_listing(
        self, page: Page, url: str, category: str, city: str
    ) -> Optional[Dict[str, Any]]:
        """Navigate to a listing page and scrape its details."""
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            random_sleep(1.5, 2.5)
        except PlaywrightTimeout:
            logger.debug(f"Timeout loading {url[:80]}")
            return None

        # --- Business Name ---
        name = self._safe_text(page, SEL_NAME) or "Unknown"

        # --- Address ---
        address = self._safe_text(page, SEL_ADDRESS)

        # --- Phone ---
        phone = self._safe_text(page, SEL_PHONE)

        # --- Website ---
        website = ""
        try:
            website_el = page.locator(SEL_WEBSITE).first
            if website_el.is_visible(timeout=2000):
                website = website_el.get_attribute("href") or ""
                website = website.strip()
        except Exception:
            pass

        # --- Rating ---
        rating = ""
        try:
            rating_el = page.locator(SEL_RATING).first
            if rating_el.is_visible(timeout=2000):
                rating = rating_el.inner_text().strip()
        except Exception:
            pass

        # --- Reviews ---
        reviews = ""
        try:
            reviews_el = page.locator(SEL_REVIEWS).first
            if reviews_el.is_visible(timeout=2000):
                aria = reviews_el.get_attribute("aria-label") or ""
                # Extract number from e.g. "1,234 reviews"
                m = re.search(r"([\d,]+)", aria)
                reviews = m.group(1).replace(",", "") if m else ""
        except Exception:
            pass

        # --- Category (from page or fallback to search category) ---
        page_category = self._safe_text(page, SEL_CATEGORY) or category.title()

        # --- Google Maps URL (current page URL) ---
        gmaps_link = page.url

        return {
            "Business_Name":      name,
            "Category":           page_category,
            "Address":            address or "",
            "City":               city,
            "Phone_Number":       phone or "",
            "Rating":             rating,
            "Number_of_Reviews":  reviews,
            "Website":            website if website else "No Website",
            "Website_Status":     "Has Website" if website else "No Website",
            "Google_Maps_Link":   gmaps_link,
        }

    # ------------------------------------------------------------------
    # Private: helpers
    # ------------------------------------------------------------------

    def _safe_text(self, page: Page, selector: str) -> str:
        """Return inner text of first matching element, or '' on failure."""
        try:
            el = page.locator(selector).first
            if el.is_visible(timeout=2000):
                return el.inner_text().strip()
        except Exception:
            pass
        return ""

    def _dismiss_popups(self, page: Page) -> None:
        """Try to dismiss cookie/consent banners that block Google Maps."""
        for selector in [
            'button[aria-label="Accept all"]',
            'button[aria-label="Reject all"]',
            'form[action*="consent"] button',
        ]:
            try:
                btn = page.locator(selector).first
                if btn.is_visible(timeout=2000):
                    btn.click()
                    random_sleep(0.5, 1.0)
                    break
            except Exception:
                pass
