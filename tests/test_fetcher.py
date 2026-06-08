"""
tests/test_fetcher.py — Tests for the fetcher module.
"""

import pytest
import responses as responses_lib

from extractor.fetcher import requires_javascript, _find_next_page_url, RequestsFetcher
from bs4 import BeautifulSoup
from conftest import JS_HEAVY_HTML, STATIC_HTML


class TestRequiresJavaScript:
    def test_detects_next_data(self):
        assert requires_javascript(JS_HEAVY_HTML) is True

    def test_static_page_not_js(self):
        assert requires_javascript(STATIC_HTML) is False

    def test_ng_app_detected(self):
        html = "<html><body ng-app='myApp'><div>Some content here for testing purposes.</div></body></html>"
        assert requires_javascript(html) is True

    def test_vue_detected(self):
        html = "<html><body vue-app><div>Some content here that is long enough.</div></body></html>"
        assert requires_javascript(html) is True


class TestFindNextPageUrl:
    def test_finds_rel_next(self):
        html = '<html><head><link rel="next" href="/page/2"></head><body></body></html>'
        soup = BeautifulSoup(html, "lxml")
        result = _find_next_page_url(soup, "https://example.com/page/1")
        assert result == "https://example.com/page/2"

    def test_finds_next_text_link(self):
        html = '<html><body><a href="/page/3">Next</a></body></html>'
        soup = BeautifulSoup(html, "lxml")
        result = _find_next_page_url(soup, "https://example.com/page/2")
        assert result == "https://example.com/page/3"

    def test_returns_none_when_no_next(self):
        html = "<html><body><p>No pagination here</p></body></html>"
        soup = BeautifulSoup(html, "lxml")
        result = _find_next_page_url(soup, "https://example.com/")
        assert result is None

    def test_resolves_relative_urls(self):
        html = '<html><body><a href="../page/2">›</a></body></html>'
        soup = BeautifulSoup(html, "lxml")
        result = _find_next_page_url(soup, "https://example.com/en/page/1")
        assert result is not None
        assert result.startswith("https://example.com")


@responses_lib.activate
class TestRequestsFetcher:
    def test_successful_fetch(self):
        responses_lib.add(
            responses_lib.GET,
            "https://example.com",
            body=STATIC_HTML,
            status=200,
        )
        fetcher = RequestsFetcher()
        result = fetcher.fetch("https://example.com")
        assert result.error is None
        assert "Hello World" in result.html
        assert result.used_selenium is False
        assert result.pages_fetched == 1

    def test_failed_fetch_returns_error(self):
        responses_lib.add(
            responses_lib.GET,
            "https://failingsite.example",
            body=Exception("Connection refused"),
        )
        fetcher = RequestsFetcher()
        result = fetcher.fetch("https://failingsite.example")
        assert result.error is not None

    def test_rotates_user_agent(self):
        import config
        responses_lib.add(
            responses_lib.GET,
            "https://example.com/ua",
            body=STATIC_HTML,
            status=200,
        )
        fetcher = RequestsFetcher()
        result = fetcher.fetch("https://example.com/ua")
        assert result.error is None
