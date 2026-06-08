"""
config.py — Central configuration for Universal Web Data Extractor.
"""

import os
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "outputs"
CSV_DIR = OUTPUT_DIR / "csv"
JSON_DIR = OUTPUT_DIR / "json"
REPORTS_DIR = OUTPUT_DIR / "reports"

# Ensure output dirs exist at import time
for _d in (CSV_DIR, JSON_DIR, REPORTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ── HTTP Settings ─────────────────────────────────────────────────────────────
REQUEST_TIMEOUT: int = int(os.getenv("REQUEST_TIMEOUT", "30"))
MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))
RETRY_BACKOFF_FACTOR: float = float(os.getenv("RETRY_BACKOFF_FACTOR", "1.5"))
MAX_PAGES: int = int(os.getenv("MAX_PAGES", "10"))

# ── Selenium ──────────────────────────────────────────────────────────────────
SELENIUM_HEADLESS: bool = os.getenv("SELENIUM_HEADLESS", "true").lower() == "true"
SELENIUM_PAGE_LOAD_TIMEOUT: int = int(os.getenv("SELENIUM_PAGE_LOAD_TIMEOUT", "30"))
SELENIUM_IMPLICIT_WAIT: int = int(os.getenv("SELENIUM_IMPLICIT_WAIT", "5"))

# ── JS Detection ──────────────────────────────────────────────────────────────
JS_DETECTION_KEYWORDS: list[str] = [
    "__NEXT_DATA__",
    "window.__INITIAL_STATE__",
    "application/json",
    "ng-app",
    "data-reactroot",
    "vue-app",
    "__nuxt",
    "gatsby",
    "_app",
]
JS_SCRIPT_THRESHOLD: int = 5          # if inline <script> blocks exceed this → JS site

# ── User-Agent Pool ───────────────────────────────────────────────────────────
USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

DEFAULT_HEADERS: dict[str, str] = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "DNT": "1",
}

# ── Extraction Strategies (priority order) ────────────────────────────────────
STRATEGY_PRIORITY: list[str] = [
    "html_table",
    "product_listing",
    "article_listing",
    "job_listing",
    "card_block",
    "list_block",
    "repeating_block",
    "ai_assisted",
]

# ── AI-Assisted Extraction ────────────────────────────────────────────────────
MIN_REPEATING_BLOCK_COUNT: int = 3   # minimum occurrences to consider a block repeating
AI_MAX_HTML_CHARS: int = 150_000     # truncate HTML before AI analysis

# ── Data Quality ──────────────────────────────────────────────────────────────
MISSING_VALUE_THRESHOLD: float = 0.5   # columns with >50% missing get flagged

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT: str = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)
