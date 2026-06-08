# Universal Web Data Extractor 🕷️

> **Production-grade Python CLI** for extracting structured data from virtually any website — auto-detecting layout, cleaning data, and exporting to analytics-ready formats.

---

## ✨ Features

| Feature | Details |
|---|---|
| **Auto-detection** | HTML Tables, Products, Articles, Jobs, Cards, Lists, Repeating Blocks |
| **AI-Assisted Mode** | Rule-based schema inference for unknown layouts |
| **JS Detection** | Auto-switches to Selenium when needed |
| **Pagination** | Follows `Next` links automatically |
| **Data Cleaning** | Dedup, whitespace trim, column normalization, missing value handling |
| **Export Formats** | CSV, JSON |
| **Reports** | Metadata report + Data Quality report per scrape |
| **Resilience** | Retry on failure, user-agent rotation, custom headers |

---

## 🗂️ Project Structure

```
universal-web-extractor/
├── scrape.py               # CLI entry point (Typer)
├── config.py               # Central config & settings
├── requirements.txt
├── .gitignore
├── Dockerfile
├── docker-compose.yml
│
├── extractor/
│   ├── __init__.py
│   ├── fetcher.py          # HTTP + Selenium fetcher, JS detection, pagination
│   ├── parser.py           # 8 extraction strategies + AI-assisted
│   ├── cleaner.py          # Data normalization pipeline
│   ├── exporter.py         # CSV & JSON export
│   ├── quality.py          # Data quality reporting
│   └── utils.py            # Shared helpers & logger
│
├── outputs/
│   ├── csv/                # Exported CSV files
│   ├── json/               # Exported JSON files
│   └── reports/            # Metadata + quality reports + logs
│
├── tests/
│   ├── conftest.py
│   ├── test_fetcher.py
│   ├── test_parser.py
│   ├── test_cleaner.py
│   └── test_exporter.py
│
└── .github/
    └── workflows/
        └── ci.yml          # Lint + Test + Docker build
```

---

## 🚀 Installation

### Option A — Local (recommended for development)

```bash
# 1. Clone / enter the directory
cd universal-web-extractor

# 2. Create a virtual environment
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

> **Selenium note**: Chrome/Chromium must be installed. `webdriver-manager` auto-downloads the matching ChromeDriver.

### Option B — Docker

```bash
# Build the image
docker build -t universal-web-extractor .

# Run a scrape
docker run --rm -v $(pwd)/outputs:/app/outputs \
  universal-web-extractor https://books.toscrape.com --paginate
```

### Option C — Docker Compose

```bash
# Build
docker-compose build

# Scrape a URL
docker-compose run --rm scraper https://books.toscrape.com --paginate

# Run tests
docker-compose run --rm test
```

---

## 💻 Usage

### Basic

```bash
python scrape.py https://books.toscrape.com
```

### With pagination

```bash
python scrape.py https://books.toscrape.com --paginate
```

### Force Selenium (for JS-heavy sites)

```bash
python scrape.py https://spa-website.com --selenium
```

### Force a specific strategy

```bash
python scrape.py https://example.com --strategy product_listing
```

### Custom headers

```bash
python scrape.py https://example.com \
  --header "Authorization: Bearer TOKEN" \
  --header "X-Custom: value"
```

### Skip quality report

```bash
python scrape.py https://example.com --no-quality
```

### All options

```
Usage: scrape.py [OPTIONS] URL

Options:
  --selenium            Force Selenium (JS rendering)
  --requests            Force Requests (no JS)
  --paginate, -p        Follow pagination
  --strategy, -s TEXT   Force extraction strategy
  --no-csv              Skip CSV export
  --no-json             Skip JSON export
  --no-quality          Skip quality report
  --verbose, -v         Enable DEBUG logging
  --header, -H TEXT     Extra request header (repeatable)
  --help                Show this message and exit.
```

---

## 📊 Sample Output

```
╭─────────────────────────────────────────╮
│  Universal Web Data Extractor           │
│  Production-grade web scraping          │
╰─────────────────────────────────────────╯

→ Fetching https://books.toscrape.com …
  ✓ Fetched 1 page(s) via Requests

→ Detecting data structure …
  ✓ Strategy: product_listing — 20 rows extracted

→ Cleaning data …
  ✓ 20 rows × 6 columns after cleaning

→ Exporting …
  ✓ CSV exported → outputs/csv/books-toscrape-com__product_listing__20240608T120000Z.csv
  ✓ JSON exported → outputs/json/books-toscrape-com__product_listing__20240608T120000Z.json

============================================================
  DATA QUALITY REPORT
============================================================
  Rows      : 20
  Columns   : 6
  Duplicates: 0
  Strategy  : product_listing
------------------------------------------------------------
  name                           dtype=object     missing=0.0%
  price                          dtype=object     missing=0.0%
  rating                         dtype=object     missing=5.0%
  description                    dtype=object     missing=15.0%
  link                           dtype=object     missing=0.0%
  image                          dtype=object     missing=10.0%
============================================================

╭─ Extraction Metadata ─────────────────────────────╮
│ URL             https://books.toscrape.com         │
│ Date            2024-06-08T12:00:00+00:00          │
│ Strategy        product_listing                    │
│ Used Selenium   False                              │
│ Pages Fetched   1                                  │
│ Rows            20                                 │
│ Columns         6                                  │
│ Export (CSV)    outputs/csv/...csv                 │
│ Export (JSON)   outputs/json/...json               │
╰───────────────────────────────────────────────────╯

✓ Extraction complete!
```

---

## 🧪 Running Tests

```bash
# All tests
pytest tests/ -v

# With coverage
pytest tests/ -v --cov=extractor --cov-report=term-missing

# Single module
pytest tests/test_parser.py -v
```

---

## ⚙️ Configuration

All settings can be overridden via environment variables:

| Variable | Default | Description |
|---|---|---|
| `REQUEST_TIMEOUT` | `30` | HTTP request timeout (seconds) |
| `MAX_RETRIES` | `3` | Retry attempts on failure |
| `MAX_PAGES` | `10` | Maximum pagination depth |
| `SELENIUM_HEADLESS` | `true` | Run Chrome in headless mode |
| `LOG_LEVEL` | `INFO` | Logging level |

---

## 🏗️ Extraction Strategies

The parser tries strategies in priority order:

| # | Strategy | Detects |
|---|---|---|
| 1 | `html_table` | `<table>` elements |
| 2 | `product_listing` | Price + name patterns |
| 3 | `article_listing` | Headline + date + excerpt |
| 4 | `job_listing` | Job title + company + location |
| 5 | `card_block` | Bootstrap/Tailwind card patterns |
| 6 | `list_block` | Structured `<ul>/<ol>` items |
| 7 | `repeating_block` | Any repeating CSS class pattern |
| 8 | `ai_assisted` | Full structural + semantic inference |

---

## 🐳 Docker Instructions

```bash
# Build
docker build -t universal-web-extractor .

# Scrape a URL and save outputs to host
docker run --rm \
  -v $(pwd)/outputs:/app/outputs \
  -e LOG_LEVEL=DEBUG \
  universal-web-extractor \
  https://books.toscrape.com --paginate

# Run tests inside Docker
docker run --rm universal-web-extractor \
  python -m pytest tests/ -v
```

---

## 🔧 Tech Stack

- **Python 3.12** · **Pandas** · **BeautifulSoup4** · **lxml** · **Selenium**
- **Typer** (CLI) · **Pydantic** · **Loguru** · **Requests**
- **Pytest** · **Ruff** (lint + format)
- **Docker** · **GitHub Actions CI**

---

## 📁 Output Files

All outputs land in the `outputs/` directory:

```
outputs/
├── csv/      ← <domain>__<strategy>__<timestamp>.csv
├── json/     ← <domain>__<strategy>__<timestamp>.json
└── reports/
    ├── <domain>__<strategy>__<timestamp>__metadata.json
    ├── <domain>__<strategy>__<timestamp>__quality.json
    └── scraper.log
```

---

## 📄 License

MIT License — free to use, modify, and distribute.
