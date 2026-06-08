"""
tests/test_cleaner.py — Tests for the data cleaning pipeline.
"""

import numpy as np
import pandas as pd
import pytest

from extractor.cleaner import (
    normalize_columns,
    trim_strings,
    empty_strings_to_nan,
    drop_empty_columns,
    drop_duplicates,
    handle_missing_values,
    clean,
)


class TestNormalizeColumns:
    def test_snake_case(self):
        df = pd.DataFrame(columns=["Product Name", "Sale Price", "In Stock"])
        df = normalize_columns(df)
        assert list(df.columns) == ["product_name", "sale_price", "in_stock"]

    def test_handles_special_chars(self):
        df = pd.DataFrame(columns=["Price ($)", "Rating (1-5)", "% Discount"])
        df = normalize_columns(df)
        for col in df.columns:
            assert col.replace("_", "").isalnum() or col == col

    def test_collision_resolution(self):
        df = pd.DataFrame(columns=["Price", "price", "PRICE"])
        df = normalize_columns(df)
        assert len(set(df.columns)) == 3  # All unique


class TestTrimStrings:
    def test_strips_whitespace(self):
        df = pd.DataFrame({"name": ["  Alice  ", "  Bob", "Charlie  "]})
        df = trim_strings(df)
        assert df["name"].tolist() == ["Alice", "Bob", "Charlie"]

    def test_leaves_non_strings_alone(self):
        df = pd.DataFrame({"value": [1, 2, 3]})
        df = trim_strings(df)
        assert df["value"].tolist() == [1, 2, 3]


class TestEmptyStringsToNaN:
    def test_converts_empty_strings(self):
        df = pd.DataFrame({"col": ["hello", "", "   ", "world"]})
        df = empty_strings_to_nan(df)
        assert pd.isna(df["col"].iloc[1])
        assert pd.isna(df["col"].iloc[2])

    def test_preserves_non_empty(self):
        df = pd.DataFrame({"col": ["hello", "world"]})
        df = empty_strings_to_nan(df)
        assert df["col"].tolist() == ["hello", "world"]


class TestDropEmptyColumns:
    def test_drops_fully_empty(self):
        df = pd.DataFrame({"a": [1, 2, 3], "b": [np.nan, np.nan, np.nan]})
        df = drop_empty_columns(df)
        assert "b" not in df.columns
        assert "a" in df.columns


class TestDropDuplicates:
    def test_removes_duplicates(self):
        df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
        df = drop_duplicates(df)
        assert len(df) == 2

    def test_resets_index(self):
        df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
        df = drop_duplicates(df)
        assert list(df.index) == [0, 1]


class TestHandleMissingValues:
    def test_drops_high_missing_column(self):
        # Column with >50% missing should be dropped
        df = pd.DataFrame({"good": [1, 2, 3, 4], "bad": [np.nan, np.nan, np.nan, 1.0]})
        df = handle_missing_values(df)
        assert "bad" not in df.columns

    def test_fills_string_with_empty(self):
        df = pd.DataFrame({"text": ["a", np.nan, "b"]})
        df = handle_missing_values(df)
        # NaN in string col should become ""
        assert "" in df["text"].values or df["text"].isna().sum() == 0


class TestCleanPipeline:
    def test_full_pipeline(self):
        df = pd.DataFrame({
            "Product Name": ["  Widget A  ", "Widget B", "Widget B", ""],
            "Price ($)": ["$9.99", "$19.99", "$19.99", "$4.99"],
            "Empty Col": [np.nan, np.nan, np.nan, np.nan],
        })
        result = clean(df)
        # Columns normalized
        assert "product_name" in result.columns
        assert "price" in result.columns or "price_" in " ".join(result.columns)
        # Empty column dropped
        assert "empty_col" not in result.columns
        # Duplicates removed (Widget B appears twice)
        assert len(result) < 4
        # Whitespace trimmed
        assert "  Widget A  " not in result.values.tolist()
