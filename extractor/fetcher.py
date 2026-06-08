"""
extractor/fetcher.py — HTTP fetching layer.

Two strategies:
  1. RequestsFetcher  — fast, lightweight (Requests + BeautifulSoup)
  2. SeleniumFetcher  — for JS-heavy sites

Auto-detection logic determines which to use.
Includes: retry, user-agent rotation, pagination, custom headers.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Iterator
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from loguru import logger
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import config
from extractor.utils import clean_text, resolve_url


# ── Dataclass returned by both fetchers ───────────────────────────────────────

@dataclass
class FetchResult:
    url: str
    html: str
    soup: BeautifulSoup
    used_selenium: bool
    status_code: int | None = None
    error: str | None = None
    pages_fetched: int = 1
    all_htmls: list[str] = field(default_factory=list)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _random_user_agent() -> str:
    return random.choice(config.USER_AGENTS)


def _build_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {**config.DEFAULT_HEADERS, "User-Agent": _random_user_agent()}
    if extra:
        headers.update(extra)
    return headers


def _build_session(headers: dict[str, str]) -> requests.Session:
    session = requests.Session()
    session.headers.update(headers)

    retry_strategy = Retry(
        total=config.MAX_RETRIES,
        backoff_factor=config.RETRY_BACKOFF_FACTOR,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


# ── JS Detection ──────────────────────────────────────────────────────────────

def requires_javascript(html: str) -> bool:
    """
    Heuristically decide whether a page requires JavaScript rendering.
    Returns True when the page appears to be a client-side SPA or uses
    JS-based data injection patterns.
    """
    soup = BeautifulSoup(html, "lxml")

    # 1. Check for known JS framework fingerprints
    for keyword in config.JS_DETECTION_KEYWORDS:
        if keyword in html:
            logger.debug(f"JS indicator found: {keyword!r}")
            return True

    # 2. Count inline <script> blocks
    scripts = soup.find_all("script", src=False)
    if len(scripts) > config.JS_SCRIPT_THRESHOLD:
        logger.debug(f"Found {len(scripts)} inline scripts → JS site suspected")
        return True

    # 3. Very thin body (nearly empty without JS)
    body = soup.body
    if body:
        visible_text = clean_text(body.get_text())
        if len(visible_text) < 100:
            logger.debug("Body text very thin → JS site suspected")
            return True

    return False


# ── Pagination helpers ────────────────────────────────────────────────────────

def _find_next_page_url(soup: BeautifulSoup, current_url: str) -> str | None:
    """
    Attempt to find a 'next page' link from common pagination patterns.
    Returns an absolute URL or None.
    """
    # 1. <link rel="next"> in <head>
    link_tag = soup.find("link", rel="next")
    if link_tag and link_tag.get("href"):
        return resolve_url(current_url, link_tag["href"])

    # 2. Scan all <a> tags for pagination signals
    NEXT_TEXTS = {"next", "›", "»", "next »", "next page", ">"}
    for a in soup.find_all("a", href=True):
        # Check aria-label
        aria = (a.get("aria-label") or "").lower()
        if "next" in aria:
            return resolve_url(current_url, a["href"])

        # Check class names
        classes = " ".join(a.get("class", [])).lower()
        if "next" in classes:
            return resolve_url(current_url, a["href"])

        # Check visible text
        text = clean_text(a.get_text()).lower()
        if text in NEXT_TEXTS:
            return resolve_url(current_url, a["href"])

    return None


# ── Requests-based Fetcher ────────────────────────────────────────────────────

class RequestsFetcher:
    """Lightweight HTTP fetcher using the Requests library."""

    def __init__(self, extra_headers: dict[str, str] | None = None):
        self._headers = _build_headers(extra_headers)
        self._session = _build_session(self._headers)

    def fetch(self, url: str, follow_pagination: bool = False) -> FetchResult:
        all_htmls: list[str] = []
        combined_soup_parts: list[str] = []
        pages = 0
        current_url: str | None = url

        while current_url and pages < config.MAX_PAGES:
            try:
                logger.info(f"[Requests] GET {current_url}")
                # Rotate User-Agent per request
                self._session.headers["User-Agent"] = _random_user_agent()
                resp = self._session.get(current_url, timeout=config.REQUEST_TIMEOUT)
                resp.raise_for_status()
            except requests.RequestException as exc:
                logger.error(f"Request failed: {exc}")
                if pages == 0:
                    return FetchResult(
                        url=url,
                        html="",
                        soup=BeautifulSoup("", "lxml"),
                        used_selenium=False,
                        error=str(exc),
                    )
                break

            encoding = resp.headers.get("Content-Encoding", "plain")
            ctype = resp.headers.get("Content-Type", "")
            logger.debug(f"Response status: {resp.status_code}, Encoding: {encoding}, Type: {ctype}")

            html = resp.text

            # Safety check: if text looks like binary (lots of control chars), log warning
            if self._is_likely_binary(html):
                logger.warning(
                    f"Decoded text contains binary-like sequences. "
                    f"Possible missing decoder for encoding: {encoding}. "
                    "Ensure 'brotli' or appropriate library is installed."
                )

            all_htmls.append(html)
            combined_soup_parts.append(html)
            pages += 1

            if not follow_pagination:
                break

            soup_page = BeautifulSoup(html, "lxml")
            next_url = _find_next_page_url(soup_page, current_url)
            if not next_url or next_url == current_url:
                break

            # Polite delay between pages
            time.sleep(random.uniform(1.0, 2.5))
            current_url = next_url

        merged_html = "\n".join(combined_soup_parts)
        soup = BeautifulSoup(merged_html, "lxml")

        return FetchResult(
            url=url,
            html=merged_html,
            soup=soup,
            used_selenium=False,
            status_code=resp.status_code if pages > 0 else None,
            all_htmls=all_htmls,
            pages_fetched=pages,
        )

    def _is_likely_binary(self, text: str) -> bool:
        """Heuristic to detect if decoded string is actually binary/corrupted."""
        if not text:
            return False
        # Check ratio of control/non-printable characters in first 500 chars
        sample = text[:500]
        control_chars = sum(1 for c in sample if ord(c) < 32 and c not in "\n\r\t")
        if len(sample) > 0 and (control_chars / len(sample)) > 0.1:
            return True
        return False


# ── Selenium-based Fetcher ────────────────────────────────────────────────────

class SeleniumFetcher:
    """JS-capable fetcher using Selenium + Chrome."""

    def __init__(self, headless: bool = config.SELENIUM_HEADLESS):
        self._headless = headless
        self._driver = None

    def _get_driver(self):
        if self._driver:
            return self._driver

        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager

        opts = Options()
        if self._headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--window-size=1920,1080")
        opts.add_argument(f"--user-agent={_random_user_agent()}")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)

        service = Service(ChromeDriverManager().install())
        self._driver = webdriver.Chrome(service=service, options=opts)
        self._driver.set_page_load_timeout(config.SELENIUM_PAGE_LOAD_TIMEOUT)
        self._driver.implicitly_wait(config.SELENIUM_IMPLICIT_WAIT)
        return self._driver

    def fetch(self, url: str, follow_pagination: bool = False) -> FetchResult:
        from selenium.common.exceptions import WebDriverException
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        all_htmls: list[str] = []
        pages = 0
        current_url: str | None = url

        try:
            driver = self._get_driver()
        except Exception as exc:
            logger.error(f"Selenium driver init failed: {exc}")
            return FetchResult(
                url=url,
                html="",
                soup=BeautifulSoup("", "lxml"),
                used_selenium=True,
                error=str(exc),
            )

        while current_url and pages < config.MAX_PAGES:
            try:
                logger.info(f"[Selenium] GET {current_url}")
                driver.get(current_url)

                # Wait for body to be present
                WebDriverWait(driver, config.SELENIUM_PAGE_LOAD_TIMEOUT).until(
                    EC.presence_of_element_located(("tag name", "body"))
                )
                # Additional wait for dynamic content
                time.sleep(2)

                html = driver.page_source
                all_htmls.append(html)
                pages += 1

                if not follow_pagination:
                    break

                soup_page = BeautifulSoup(html, "lxml")
                next_url = _find_next_page_url(soup_page, current_url)
                if not next_url or next_url == current_url:
                    break

                current_url = next_url
                time.sleep(random.uniform(1.5, 3.0))

            except WebDriverException as exc:
                logger.error(f"Selenium error on {current_url}: {exc}")
                break

        merged_html = "\n".join(all_htmls)
        soup = BeautifulSoup(merged_html, "lxml")

        return FetchResult(
            url=url,
            html=merged_html,
            soup=soup,
            used_selenium=True,
            all_htmls=all_htmls,
            pages_fetched=pages,
        )

    def quit(self) -> None:
        if self._driver:
            self._driver.quit()
            self._driver = None
        

# ── Public API ────────────────────────────────────────────────────────────────

def smart_fetch(
    url: str,
    force_selenium: bool = False,
    force_requests: bool = False,
    follow_pagination: bool = False,
    extra_headers: dict[str, str] | None = None,
) -> FetchResult:
    """
    Auto-detects whether JS rendering is needed and delegates to the
    appropriate fetcher. Falls back to Selenium if Requests content looks thin.
    """
    if force_selenium:
        logger.info("Selenium forced by user")
        fetcher = SeleniumFetcher()
        return fetcher.fetch(url, follow_pagination=follow_pagination)

    if force_requests:
        logger.info("Requests forced by user")
        fetcher = RequestsFetcher(extra_headers)
        return fetcher.fetch(url, follow_pagination=follow_pagination)

    # Try Requests first (fast path)
    logger.info("Auto-detecting fetch strategy …")
    rf = RequestsFetcher(extra_headers)
    result = rf.fetch(url, follow_pagination=False)  # single page for detection

    if result.error:
        logger.warning("Requests failed, falling back to Selenium")
        sf = SeleniumFetcher()
        return sf.fetch(url, follow_pagination=follow_pagination)

    if requires_javascript(result.html):
        logger.info("JS-heavy site detected → switching to Selenium")
        sf = SeleniumFetcher()
        return sf.fetch(url, follow_pagination=follow_pagination)

    # Looks static — re-fetch with pagination if needed
    if follow_pagination:
        return rf.fetch(url, follow_pagination=True)

    return result
