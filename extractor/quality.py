"""
extractor/quality.py — Data quality reporting.

Generates:
  - Missing values per column (count + percentage)
  - Duplicate row count
  - Column dtypes
  - Basic descriptive statistics
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from loguru import logger

import config
from extractor.utils import domain_slug, timestamp_str


def compute_quality_report(df: pd.DataFrame, url: str, strategy: str) -> dict[str, Any]:
    """Compute data quality metrics and return as a dict."""
    report: dict[str, Any] = {
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "url": url,
        "strategy": strategy,
        "shape": {"rows": int(df.shape[0]), "columns": int(df.shape[1])},
        "duplicate_rows": int(df.duplicated().sum()),
        "columns": {},
    }

    # Per-column stats
    for col in df.columns:
        series = df[col]
        missing_count = int(series.isna().sum())
        missing_pct = round(missing_count / max(len(series), 1) * 100, 2)

        col_stats: dict[str, Any] = {
            "dtype": str(series.dtype),
            "missing_count": missing_count,
            "missing_pct": missing_pct,
            "unique_count": int(series.nunique()),
        }

        if pd.api.types.is_numeric_dtype(series):
            desc = series.describe()
            col_stats.update({
                "min": _safe_scalar(desc.get("min")),
                "max": _safe_scalar(desc.get("max")),
                "mean": _safe_scalar(desc.get("mean")),
                "median": _safe_scalar(series.median()),
                "std": _safe_scalar(desc.get("std")),
            })
        else:
            top_values = series.dropna().value_counts().head(5)
            col_stats["top_values"] = top_values.to_dict()

        report["columns"][col] = col_stats

    # Overall summary flags
    high_missing_cols = [
        col for col, stats in report["columns"].items()
        if stats["missing_pct"] > config.MISSING_VALUE_THRESHOLD * 100
    ]
    report["warnings"] = {
        "high_missing_columns": high_missing_cols,
        "has_duplicates": report["duplicate_rows"] > 0,
    }

    return report


def _safe_scalar(val: Any) -> float | None:
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def save_quality_report(report: dict[str, Any], url: str, strategy: str) -> Path:
    """Write quality report to JSON in the reports directory."""
    stem = f"{domain_slug(url)}__{strategy}__{timestamp_str()}__quality"
    path = config.REPORTS_DIR / f"{stem}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.success(f"Quality report → {path}")
    return path


def print_quality_summary(report: dict[str, Any]) -> None:
    """Print a human-readable quality summary to the console."""
    shape = report["shape"]
    dupes = report["duplicate_rows"]

    print("\n" + "=" * 60)
    print("  DATA QUALITY REPORT")
    print("=" * 60)
    print(f"  Rows      : {shape['rows']}")
    print(f"  Columns   : {shape['columns']}")
    print(f"  Duplicates: {dupes}")
    print(f"  Strategy  : {report['strategy']}")
    print("-" * 60)

    for col, stats in report["columns"].items():
        miss = stats["missing_pct"]
        flag = "⚠ " if miss > 50 else "  "
        print(f"{flag}{col:<30} dtype={stats['dtype']:<12} missing={miss:.1f}%")

    warnings = report.get("warnings", {})
    if warnings.get("high_missing_columns"):
        print(f"\n⚠  High-missing columns: {warnings['high_missing_columns']}")
    if warnings.get("has_duplicates"):
        print(f"⚠  Dataset contains {dupes} duplicate row(s)")
    print("=" * 60 + "\n")
