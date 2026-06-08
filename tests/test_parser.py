"""
tests/test_parser.py — Tests for the extraction strategies.
"""

import pytest
import pandas as pd
from bs4 import BeautifulSoup

from extractor.parser import (
    _extract_html_tables,
    _extract_articles,
    _extract_repeating_blocks,
    _extract_ai_assisted,
    parse,
)
from conftest import SAMPLE_TABLE_HTML, SAMPLE_ARTICLE_HTML, SAMPLE_PRODUCT_HTML_RENDERED


class TestHTMLTableExtraction:
    def test_extracts_table(self):
        soup = BeautifulSoup(SAMPLE_TABLE_HTML, "lxml")
        dfs = _extract_html_tables(soup, "https://example.com")
        assert len(dfs) >= 1
        assert dfs[0].shape == (3, 3)

    def test_table_columns(self):
        soup = BeautifulSoup(SAMPLE_TABLE_HTML, "lxml")
        dfs = _extract_html_tables(soup, "https://example.com")
        cols = list(dfs[0].columns)
        assert "Name" in cols
        assert "Price" in cols


class TestArticleExtraction:
    def test_extracts_articles(self):
        soup = BeautifulSoup(SAMPLE_ARTICLE_HTML, "lxml")
        records = _extract_articles(soup, "https://news.example.com")
        assert len(records) == 3

    def test_article_has_headline(self):
        soup = BeautifulSoup(SAMPLE_ARTICLE_HTML, "lxml")
        records = _extract_articles(soup, "https://news.example.com")
        for r in records:
            assert "headline" in r
            assert r["headline"]

    def test_article_has_date(self):
        soup = BeautifulSoup(SAMPLE_ARTICLE_HTML, "lxml")
        records = _extract_articles(soup, "https://news.example.com")
        # At least some articles should have dates
        dates = [r.get("date") for r in records if r.get("date")]
        assert len(dates) > 0


class TestRepeatingBlockExtraction:
    def test_finds_product_cards(self):
        soup = BeautifulSoup(SAMPLE_PRODUCT_HTML_RENDERED, "lxml")
        records = _extract_repeating_blocks(soup, "https://shop.example.com")
        assert len(records) >= 3

    def test_records_have_fields(self):
        soup = BeautifulSoup(SAMPLE_PRODUCT_HTML_RENDERED, "lxml")
        records = _extract_repeating_blocks(soup, "https://shop.example.com")
        assert any("field_1" in r or "link" in r for r in records)


class TestAIAssistedExtraction:
    def test_returns_records(self):
        soup = BeautifulSoup(SAMPLE_PRODUCT_HTML_RENDERED, "lxml")
        records = _extract_ai_assisted(soup, "https://shop.example.com")
        # Should find some structure
        assert isinstance(records, list)

    def test_product_fields_inferred(self):
        soup = BeautifulSoup(SAMPLE_PRODUCT_HTML_RENDERED, "lxml")
        records = _extract_ai_assisted(soup, "https://shop.example.com")
        if records:
            # Should have at least a price or name
            all_fields = set()
            for r in records:
                all_fields.update(r.keys())
            assert any(f in all_fields for f in ("name", "price", "field_1", "title"))


class TestParseOrchestrator:
    def test_parse_table_html(self):
        soup = BeautifulSoup(SAMPLE_TABLE_HTML, "lxml")
        result = parse(soup, "https://example.com")
        assert result.strategy == "html_table"
        assert result.dataframe.shape[0] == 3

    def test_parse_article_html(self):
        soup = BeautifulSoup(SAMPLE_ARTICLE_HTML, "lxml")
        result = parse(soup, "https://news.example.com")
        assert result.strategy in ("article_listing", "repeating_block", "ai_assisted", "html_table")
        assert result.dataframe.shape[0] >= 1

    def test_parse_returns_dataframe(self):
        soup = BeautifulSoup(SAMPLE_TABLE_HTML, "lxml")
        result = parse(soup, "https://example.com")
        assert isinstance(result.dataframe, pd.DataFrame)
        assert not result.dataframe.empty
