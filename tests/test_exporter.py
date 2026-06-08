"""
tests/test_exporter.py — Tests for CSV and JSON export.
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from extractor import exporter


@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "name": ["Product A", "Product B", "Product C"],
        "price": [9.99, 19.99, 4.99],
        "rating": [4.5, 3.8, 4.9],
    })


class TestExportCSV:
    def test_creates_csv_file(self, sample_df, tmp_path):
        with patch("config.CSV_DIR", tmp_path):
            path = exporter.export_csv(sample_df, "https://example.com", "product_listing")
            assert path.exists()
            assert path.suffix == ".csv"

    def test_csv_content(self, sample_df, tmp_path):
        with patch("config.CSV_DIR", tmp_path):
            path = exporter.export_csv(sample_df, "https://example.com", "product_listing")
            loaded = pd.read_csv(path)
            assert list(loaded.columns) == list(sample_df.columns)
            assert len(loaded) == 3

    def test_filename_contains_domain(self, sample_df, tmp_path):
        with patch("config.CSV_DIR", tmp_path):
            path = exporter.export_csv(sample_df, "https://mystore.com/products", "html_table")
            assert "mystore" in path.stem


class TestExportJSON:
    def test_creates_json_file(self, sample_df, tmp_path):
        with patch("config.JSON_DIR", tmp_path):
            path = exporter.export_json(sample_df, "https://example.com", "html_table")
            assert path.exists()
            assert path.suffix == ".json"

    def test_json_content_is_valid(self, sample_df, tmp_path):
        with patch("config.JSON_DIR", tmp_path):
            path = exporter.export_json(sample_df, "https://example.com", "html_table")
            data = json.loads(path.read_text())
            assert isinstance(data, list)
            assert len(data) == 3
            assert "name" in data[0]


class TestExportAll:
    def test_exports_both_formats(self, sample_df, tmp_path):
        with (
            patch("config.CSV_DIR", tmp_path),
            patch("config.JSON_DIR", tmp_path),
        ):
            result = exporter.export_all(sample_df, "https://example.com", "html_table")
            assert "csv" in result
            assert "json" in result
            assert result["csv"].exists()
            assert result["json"].exists()
