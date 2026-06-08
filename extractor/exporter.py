"""
extractor/exporter.py — Export DataFrames to CSV and JSON.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from loguru import logger

import config
from extractor.utils import domain_slug, timestamp_str


def _stem(url: str, strategy: str) -> str:
    """Build a descriptive filename stem."""
    return f"{domain_slug(url)}__{strategy}__{timestamp_str()}"


def export_csv(df: pd.DataFrame, url: str, strategy: str) -> Path:
    """Export DataFrame to CSV and return the output path."""
    stem = _stem(url, strategy)
    path = config.CSV_DIR / f"{stem}.csv"
    df.to_csv(path, index=False, encoding="utf-8-sig")
    logger.success(f"CSV exported → {path}")
    return path


def export_json(df: pd.DataFrame, url: str, strategy: str) -> Path:
    """Export DataFrame to JSON (records orientation) and return path."""
    stem = _stem(url, strategy)
    path = config.JSON_DIR / f"{stem}.json"
    df.to_json(path, orient="records", indent=2, force_ascii=False)
    logger.success(f"JSON exported → {path}")
    return path


def export_all(
    df: pd.DataFrame,
    url: str,
    strategy: str,
) -> dict[str, Path]:
    """Export to all formats and return a mapping of format → Path."""
    return {
        "csv": export_csv(df, url, strategy),
        "json": export_json(df, url, strategy),
    }
