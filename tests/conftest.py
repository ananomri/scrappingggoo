"""
tests/conftest.py — Shared fixtures for the test suite.
"""

import pytest
from bs4 import BeautifulSoup


SAMPLE_TABLE_HTML = """
<html><body>
<table>
  <thead><tr><th>Name</th><th>Price</th><th>Stock</th></tr></thead>
  <tbody>
    <tr><td>Widget A</td><td>$9.99</td><td>100</td></tr>
    <tr><td>Widget B</td><td>$19.99</td><td>50</td></tr>
    <tr><td>Widget C</td><td>$4.99</td><td>200</td></tr>
  </tbody>
</table>
</body></html>
"""

SAMPLE_PRODUCT_HTML = """
<html><body>
{% for i in range(5) %}
<div class="product-card">
  <h3 class="product-name">Product {{ i }}</h3>
  <span class="price">${{ i * 10 + 9 }}.99</span>
  <span class="rating">4.{{ i }} stars</span>
  <p class="description">Description for product {{ i }}</p>
  <a href="/product/{{ i }}">View</a>
</div>
{% endfor %}
</body></html>
"""

SAMPLE_PRODUCT_HTML_RENDERED = """
<html><body>
<div class="product-card">
  <h3 class="product-name">Product 0</h3>
  <span class="price">$9.99</span>
  <span class="rating">4.0 stars</span>
  <p class="description">Description for product 0</p>
  <a href="/product/0">View</a>
</div>
<div class="product-card">
  <h3 class="product-name">Product 1</h3>
  <span class="price">$19.99</span>
  <span class="rating">4.1 stars</span>
  <p class="description">Description for product 1</p>
  <a href="/product/1">View</a>
</div>
<div class="product-card">
  <h3 class="product-name">Product 2</h3>
  <span class="price">$29.99</span>
  <span class="rating">4.2 stars</span>
  <p class="description">Description for product 2</p>
  <a href="/product/2">View</a>
</div>
</body></html>
"""

SAMPLE_ARTICLE_HTML = """
<html><body>
<article>
  <h2 class="title">Article One</h2>
  <time>2024-01-15</time>
  <p class="excerpt">First excerpt here.</p>
  <a href="/article/1">Read more</a>
</article>
<article>
  <h2 class="title">Article Two</h2>
  <time>2024-02-20</time>
  <p class="excerpt">Second excerpt here.</p>
  <a href="/article/2">Read more</a>
</article>
<article>
  <h2 class="title">Article Three</h2>
  <time>2024-03-25</time>
  <p class="excerpt">Third excerpt here.</p>
  <a href="/article/3">Read more</a>
</article>
</body></html>
"""

JS_HEAVY_HTML = """
<html>
<head><script>window.__NEXT_DATA__ = {"props": {}};</script></head>
<body>
<script>const app = {};</script>
<script>const config = {};</script>
<script>const state = {};</script>
<script>const store = {};</script>
<script>const router = {};</script>
<div id="__next"></div>
</body></html>
"""

STATIC_HTML = """
<html>
<head><title>Static Page</title></head>
<body>
<h1>Hello World</h1>
<p>This is a static page with enough content to not trigger JS detection.</p>
<p>It has multiple paragraphs and no framework indicators.</p>
<p>Completely server-rendered, old-school HTML.</p>
</body></html>
"""


@pytest.fixture
def table_soup():
    return BeautifulSoup(SAMPLE_TABLE_HTML, "lxml")


@pytest.fixture
def product_soup():
    return BeautifulSoup(SAMPLE_PRODUCT_HTML_RENDERED, "lxml")


@pytest.fixture
def article_soup():
    return BeautifulSoup(SAMPLE_ARTICLE_HTML, "lxml")


@pytest.fixture
def js_soup():
    return BeautifulSoup(JS_HEAVY_HTML, "lxml")


@pytest.fixture
def static_soup():
    return BeautifulSoup(STATIC_HTML, "lxml")
