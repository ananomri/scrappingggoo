"""
extractor/cleaner.py — Data cleaning and normalization pipeline.

Steps applied:
  1. Normalize column names (snake_case)
  2. Trim whitespace from string columns
  3. Replace empty strings with NaN
  4. Drop fully empty columns
  5. Drop duplicate rows
  6. Handle missing values (fill or drop depending on threshold)
  7. Infer and cast column dtypes
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from loguru import logger

import config
from extractor.utils import normalize_column_name


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename all columns to snake_case, resolving collisions."""
    new_cols: list[str] = []
    seen: dict[str, int] = {}
    for col in df.columns:
        new_name = normalize_column_name(str(col))
        if new_name in seen:
            seen[new_name] += 1
            new_name = f"{new_name}_{seen[new_name]}"
        else:
            seen[new_name] = 0
        new_cols.append(new_name)

    df.columns = new_cols
    return df


def trim_strings(df: pd.DataFrame) -> pd.DataFrame:
    """Strip leading/trailing whitespace from all string-like cells."""
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(
        lambda col: col.map(lambda v: v.strip() if isinstance(v, str) else v)
    )
    return df


def collapse_whitespace(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse runs of internal whitespace to a single space."""
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(
        lambda col: col.map(
            lambda v: re.sub(r"\s+", " ", v) if isinstance(v, str) else v
        )
    )
    return df


def empty_strings_to_nan(df: pd.DataFrame) -> pd.DataFrame:
    """Replace empty / whitespace-only strings with NaN."""
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(
        lambda col: col.map(lambda v: np.nan if isinstance(v, str) and v.strip() == "" else v)
    )
    return df


def drop_empty_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Remove columns that are entirely NaN."""
    before = df.shape[1]
    df = df.dropna(axis=1, how="all")
    after = df.shape[1]
    if before != after:
        logger.debug(f"Dropped {before - after} fully-empty column(s)")
    return df


def drop_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicate rows."""
    before = len(df)
    df = df.drop_duplicates()
    after = len(df)
    if before != after:
        logger.debug(f"Removed {before - after} duplicate row(s)")
    return df.reset_index(drop=True)


def handle_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """
    For columns with missing ratio > threshold → drop the column.
    For columns below threshold → fill with appropriate defaults.
    """
    to_drop: list[str] = []
    for col in df.columns:
        ratio = df[col].isna().mean()
        if ratio > config.MISSING_VALUE_THRESHOLD:
            to_drop.append(col)
            logger.debug(f"Column '{col}' has {ratio:.0%} missing → dropping")

    if to_drop:
        df = df.drop(columns=to_drop)

    # Fill remaining
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].fillna("")
        elif pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].fillna(df[col].median())

    return df


def infer_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Try to coerce object columns to numeric or datetime where appropriate.
    """
    for col in df.select_dtypes(include="object").columns:
        # Try numeric
        numeric_attempt = pd.to_numeric(df[col], errors="coerce")
        if numeric_attempt.notna().mean() > 0.7:
            df[col] = numeric_attempt
            logger.debug(f"Column '{col}' cast to numeric")
            continue

        # Try datetime
        try:
            dt_attempt = pd.to_datetime(df[col], errors="coerce")
            if dt_attempt.notna().mean() > 0.5:
                df[col] = dt_attempt
                logger.debug(f"Column '{col}' cast to datetime")
        except Exception:
            pass

    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Run the full cleaning pipeline on a DataFrame."""
    logger.info(f"Cleaning DataFrame: {df.shape[0]} rows × {df.shape[1]} cols")

    df = normalize_columns(df)
    df = trim_strings(df)
    df = collapse_whitespace(df)
    df = empty_strings_to_nan(df)
    df = drop_empty_columns(df)
    df = drop_duplicates(df)
    df = handle_missing_values(df)
    df = infer_dtypes(df)

    logger.info(f"After cleaning: {df.shape[0]} rows × {df.shape[1]} cols")
    return df
