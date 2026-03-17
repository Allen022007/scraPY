"""
utils.py — Shared utility functions for the Google Maps scraper.

Includes:
  - Random sleep / rate limiting
  - Retry decorator with exponential backoff
  - Deduplication tracker using a set of seen place IDs
  - Centralised logging setup
"""

import time
import random
import logging
import functools
from typing import Callable, Any


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def setup_logger(name: str = "gmaps_scraper", level: int = logging.INFO) -> logging.Logger:
    """Configure and return a logger instance."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        fmt = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger


logger = setup_logger()


# ---------------------------------------------------------------------------
# Rate limiting (human-like delays)
# ---------------------------------------------------------------------------

def random_sleep(min_sec: float = 1.0, max_sec: float = 3.0) -> None:
    """
    Sleep for a random duration between min_sec and max_sec.
    Mimics human browsing behaviour and reduces the chance of being rate-limited.
    """
    delay = random.uniform(min_sec, max_sec)
    logger.debug(f"Sleeping {delay:.2f}s …")
    time.sleep(delay)


def api_sleep(min_sec: float = 0.2, max_sec: float = 0.8) -> None:
    """
    Shorter sleep for API calls (Google Places API has its own rate limits).
    Free tier: up to 10 QPS per project.  Keep well below that.
    """
    delay = random.uniform(min_sec, max_sec)
    time.sleep(delay)


# ---------------------------------------------------------------------------
# Retry decorator
# ---------------------------------------------------------------------------

def retry(
    max_attempts: int = 3,
    exceptions: tuple = (Exception,),
    backoff_base: float = 2.0,
    logger_instance: logging.Logger = logger,
) -> Callable:
    """
    Decorator that retries a function up to `max_attempts` times on failure.
    Uses exponential backoff: backoff_base ** attempt seconds between retries.

    Usage:
        @retry(max_attempts=3, exceptions=(requests.RequestException,))
        def fetch_data():
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    if attempt == max_attempts:
                        logger_instance.error(
                            f"{func.__name__} failed after {max_attempts} attempts: {exc}"
                        )
                        raise
                    wait = backoff_base ** attempt + random.uniform(0, 1)
                    logger_instance.warning(
                        f"{func.__name__} attempt {attempt} failed ({exc}). "
                        f"Retrying in {wait:.1f}s …"
                    )
                    time.sleep(wait)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

class DeduplicationTracker:
    """
    Keeps a set of seen place_ids so we never add the same business twice,
    even across different city / category combinations.
    """

    def __init__(self) -> None:
        self._seen: set[str] = set()

    def is_duplicate(self, place_id: str) -> bool:
        """Return True if place_id was already seen."""
        return place_id in self._seen

    def mark_seen(self, place_id: str) -> None:
        """Record a place_id as seen."""
        self._seen.add(place_id)

    def seen_count(self) -> int:
        return len(self._seen)
