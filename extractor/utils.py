"""
extractor/utils.py — Shared helpers and logging setup.
"""

import hashlib
import re
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse

from loguru import logger

import config


def configure_logger(level: str = config.LOG_LEVEL) -> None:
    """Configure loguru for the application."""
    import sys

    logger.remove()
    logger.add(
        sys.stderr,
        level=level,
        format=config.LOG_FORMAT,
        colorize=True,
    )
    logger.add(
        config.REPORTS_DIR / "scraper.log",
        level="DEBUG",
        rotation="10 MB",
        retention="7 days",
        compression="zip",
    )


def normalize_column_name(name: str) -> str:
    """Convert any string to a clean snake_case column name."""
    # Normalize unicode
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")
    # Lower + replace non-alphanum with underscore
    name = re.sub(r"[^a-z0-9]+", "_", name.lower().strip())
    # Collapse multiple underscores and strip leading/trailing
    name = re.sub(r"_+", "_", name).strip("_")
    return name or "column"


def slugify(text: str) -> str:
    """Create a URL/filesystem-safe slug from arbitrary text."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[-\s]+", "-", text).strip("-")


def domain_slug(url: str) -> str:
    """Extract the domain and return a filesystem-safe slug."""
    host = urlparse(url).netloc.lstrip("www.")
    return slugify(host)


def timestamp_str() -> str:
    """ISO-8601 UTC timestamp safe for filenames."""
    return datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def content_hash(text: str) -> str:
    """MD5 hash of text content — used for dedup checks."""
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def resolve_url(base: str, href: str) -> str:
    """Resolve a potentially relative URL against a base URL."""
    if not href:
        return ""
    return urljoin(base, href)


def clean_text(text: str) -> str:
    """Strip surrounding whitespace and collapse inner whitespace."""
    return re.sub(r"\s+", " ", text).strip()


def is_valid_url(url: str) -> bool:
    """Basic URL validation."""
    try:
        result = urlparse(url)
        return all([result.scheme in ("http", "https"), result.netloc])
    except ValueError:
        return False
