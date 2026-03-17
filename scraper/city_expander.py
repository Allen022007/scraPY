"""
city_expander.py — Auto-discover cities / towns in Tamil Nadu.

Two modes:
  1. Use the hardcoded curated list (default, fast, no extra API calls).
  2. Fetch additional towns from OpenStreetMap / Nominatim (free, no API key).

The Nominatim approach queries for all settlements of type city/town/village
within the bounding box of Tamil Nadu and merges them with the base list.
"""

import requests
import logging
from typing import List

logger = logging.getLogger("gmaps_scraper")

# ---------------------------------------------------------------------------
# Curated base list — proven cities that yield lots of business results
# ---------------------------------------------------------------------------

BASE_CITIES: List[str] = [
    "Chennai",
    "Coimbatore",
    "Madurai",
    "Tiruchirappalli",   # Trichy
    "Salem",
    "Tirunelveli",
    "Tiruppur",
    "Erode",
    "Vellore",
    "Thoothukudi",       # Tuticorin
    "Dindigul",
    "Thanjavur",
    "Ranipet",
    "Sivakasi",
    "Karur",
    "Udhagamandalam",    # Ooty
    "Hosur",
    "Nagercoil",
    "Kanchipuram",
    "Kumbakonam",
    "Pudukkottai",
    "Virudhunagar",
    "Namakkal",
    "Nagapattinam",
]


# ---------------------------------------------------------------------------
# Optional: Nominatim auto-discovery
# ---------------------------------------------------------------------------

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

TAMIL_NADU_BBOX = {
    "countrycodes": "in",
    "state": "Tamil Nadu",
    "format": "json",
    "limit": 50,
}

PLACE_CLASSES = ["city", "town"]  # extend with "village" for even more coverage


def fetch_nominatim_cities(place_class: str = "city") -> List[str]:
    """
    Query Nominatim for a list of cities/towns in Tamil Nadu.
    Returns a list of city name strings.
    Free to use, but rate-limited to 1 req/sec — we honour that.
    """
    params = {
        **TAMIL_NADU_BBOX,
        "featureType": place_class,
        "addressdetails": 0,
    }
    headers = {"User-Agent": "TamilNadu-Business-Scraper/1.0 (educational project)"}

    try:
        resp = requests.get(NOMINATIM_URL, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        cities = [item.get("display_name", "").split(",")[0].strip() for item in data]
        return [c for c in cities if c]
    except Exception as exc:
        logger.warning(f"Nominatim fetch failed ({place_class}): {exc}")
        return []


def get_cities(auto_expand: bool = False) -> List[str]:
    """
    Return the list of Tamil Nadu cities to scrape.

    Args:
        auto_expand: If True, fetch additional cities from Nominatim and merge.

    Returns:
        Deduplicated list of city name strings.
    """
    cities = list(BASE_CITIES)

    if auto_expand:
        logger.info("Auto-expanding city list via Nominatim …")
        import time
        for place_class in PLACE_CLASSES:
            extra = fetch_nominatim_cities(place_class)
            logger.info(f"  Found {len(extra)} '{place_class}' entries from Nominatim")
            cities.extend(extra)
            time.sleep(1.1)   # Respect Nominatim 1 req/sec policy

        # Deduplicate while preserving order
        seen: set = set()
        unique: List[str] = []
        for city in cities:
            key = city.lower().strip()
            if key not in seen:
                seen.add(key)
                unique.append(city)
        cities = unique
        logger.info(f"Total cities after expansion: {len(cities)}")

    return cities
