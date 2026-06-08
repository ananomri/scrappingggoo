"""
extractor/parser.py — Extraction strategies.

Strategies (in priority order):
  1. html_table        — <table> elements
  2. product_listing   — price + name patterns
  3. article_listing   — headline + date + excerpt patterns
  4. job_listing       — job title + company + location patterns
  5. card_block        — generic Bootstrap/Tailwind card-style elements
  6. list_block        — <ul>/<ol> with structured items
  7. repeating_block   — any repeating CSS class or tag pattern
  8. ai_assisted       — structural analysis + schema inference

Each strategy returns a list[dict] or empty list.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup, Tag
from loguru import logger

import config
from extractor.utils import clean_text, normalize_column_name, resolve_url


# ── Type alias ────────────────────────────────────────────────────────────────
Record = dict[str, Any]


# ─────────────────── 1. HTML TABLE ───────────────────────────────────────────

def _extract_html_tables(soup: BeautifulSoup, base_url: str) -> list[pd.DataFrame]:
    """Extract all <table> elements and return as DataFrames."""
    from io import StringIO
    tables = pd.read_html(StringIO(str(soup)), flavor="lxml")
    result = []
    for df in tables:
        if df.shape[0] >= 1 and df.shape[1] >= 2:
            result.append(df)
    return result


# ─────────────────── helpers: text extraction ────────────────────────────────

def _tag_text(tag: Tag) -> str:
    return clean_text(tag.get_text(separator=" "))


def _first_text(tag: Tag, selectors: list[str]) -> str:
    for sel in selectors:
        el = tag.select_one(sel)
        if el:
            return _tag_text(el)
    return ""


def _first_href(tag: Tag, selectors: list[str], base: str) -> str:
    for sel in selectors:
        el = tag.select_one(sel)
        if el and el.get("href"):
            return resolve_url(base, el["href"])
    return ""


def _first_src(tag: Tag, selectors: list[str]) -> str:
    for sel in selectors:
        el = tag.select_one(sel)
        if el and el.get("src"):
            return el["src"]
    return ""


# ─────────────────── 2. PRODUCT LISTING ──────────────────────────────────────

_PRODUCT_PRICE_RE = re.compile(r"[\$£€¥₹]\s*[\d,]+\.?\d*|[\d,]+\.?\d*\s*[\$£€¥₹]")
_PRODUCT_RATING_RE = re.compile(r"\b[1-5](\.\d)?\s*(stars?|out of|/5|/10)?\b", re.I)


def _extract_products(soup: BeautifulSoup, base_url: str) -> list[Record]:
    records: list[Record] = []

    # Common product container selectors
    candidates = soup.select(
        "[class*='product'], [class*='item'], [class*='card'], "
        "[class*='listing'], [data-product-id], [data-item-id]"
    )

    for el in candidates:
        text = _tag_text(el)
        price_m = _PRODUCT_PRICE_RE.search(text)
        rating_m = _PRODUCT_RATING_RE.search(text)

        if not price_m:
            continue  # must have a price to be a product

        record: Record = {
            "name": _first_text(el, [
                "h1", "h2", "h3", "h4",
                "[class*='name']", "[class*='title']", "[itemprop='name']",
            ]),
            "price": price_m.group().strip(),
            "rating": rating_m.group().strip() if rating_m else "",
            "description": _first_text(el, [
                "[class*='desc']", "[class*='summary']", "p", "[itemprop='description']"
            ]),
            "link": _first_href(el, ["a"], base_url),
            "image": _first_src(el, ["img"]),
        }

        if record["name"]:  # skip if no identifiable name
            records.append(record)

    return _deduplicate_records(records)


# ─────────────────── 3. ARTICLE LISTING ──────────────────────────────────────

_DATE_RE = re.compile(
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}"
    r"|\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}",
    re.I,
)


def _extract_articles(soup: BeautifulSoup, base_url: str) -> list[Record]:
    records: list[Record] = []

    # Semantic article containers
    containers = soup.find_all("article") or soup.find_all(
        True, class_=re.compile(r"article|post|blog|story|news", re.I)
    )

    for el in containers:
        text = _tag_text(el)
        date_m = _DATE_RE.search(text)

        headline = _first_text(el, [
            "h1", "h2", "h3", "[class*='title']", "[class*='headline']",
            "[itemprop='headline']",
        ])
        if not headline:
            continue

        records.append({
            "headline": headline,
            "date": date_m.group().strip() if date_m else "",
            "excerpt": _first_text(el, [
                "p", "[class*='excerpt']", "[class*='summary']",
                "[class*='desc']",
            ]),
            "author": _first_text(el, [
                "[class*='author']", "[rel='author']", "[itemprop='author']",
                ".byline",
            ]),
            "link": _first_href(el, ["a", "h2 a", "h3 a"], base_url),
            "image": _first_src(el, ["img"]),
        })

    return _deduplicate_records(records)


# ─────────────────── 4. JOB LISTING ──────────────────────────────────────────

def _extract_jobs(soup: BeautifulSoup, base_url: str) -> list[Record]:
    records: list[Record] = []

    containers = soup.find_all(
        True, class_=re.compile(r"job|position|vacancy|opening|career", re.I)
    ) or soup.select("[data-job-id], [data-position-id]")

    for el in containers:
        title = _first_text(el, [
            "h1", "h2", "h3", "[class*='title']", "[class*='position']",
            "[class*='job-name']",
        ])
        if not title:
            continue

        records.append({
            "title": title,
            "company": _first_text(el, [
                "[class*='company']", "[class*='employer']", "[class*='org']",
            ]),
            "location": _first_text(el, [
                "[class*='location']", "[class*='city']", "[class*='place']",
            ]),
            "salary": _first_text(el, [
                "[class*='salary']", "[class*='pay']", "[class*='compensation']",
            ]),
            "type": _first_text(el, [
                "[class*='type']", "[class*='employment']", "[class*='schedule']",
            ]),
            "link": _first_href(el, ["a"], base_url),
            "description": _first_text(el, ["p", "[class*='desc']"]),
        })

    return _deduplicate_records(records)


# ─────────────────── 5. CARD BLOCK ───────────────────────────────────────────

def _extract_cards(soup: BeautifulSoup, base_url: str) -> list[Record]:
    records: list[Record] = []

    cards = soup.select(
        ".card, [class*='card'], [class*='tile'], [class*='panel'], "
        "[class*='widget'], [class*='box']"
    )

    for el in cards:
        title = _first_text(el, ["h1","h2","h3","h4","h5","[class*='title']"])
        if not title:
            continue

        records.append({
            "title": title,
            "body": _first_text(el, ["p", "[class*='body']", "[class*='content']", "[class*='text']"]),
            "link": _first_href(el, ["a"], base_url),
            "image": _first_src(el, ["img"]),
            "badge": _first_text(el, ["[class*='badge']", "[class*='tag']", "[class*='label']"]),
        })

    return _deduplicate_records(records)


# ─────────────────── 6. LIST BLOCK ───────────────────────────────────────────

def _extract_lists(soup: BeautifulSoup, base_url: str) -> list[Record]:
    records: list[Record] = []
    best_list: Tag | None = None
    best_count = 0

    for ul in soup.find_all(["ul", "ol"]):
        items = ul.find_all("li", recursive=False)
        # Only structured lists (not nav menus etc.)
        if len(items) > best_count and len(items) >= config.MIN_REPEATING_BLOCK_COUNT:
            best_count = len(items)
            best_list = ul

    if not best_list:
        return records

    for li in best_list.find_all("li", recursive=False):
        text = _tag_text(li)
        if not text:
            continue
        records.append({
            "text": text,
            "link": _first_href(li, ["a"], base_url),
        })

    return records


# ─────────────────── 7. REPEATING BLOCK ──────────────────────────────────────

def _extract_repeating_blocks(soup: BeautifulSoup, base_url: str) -> list[Record]:
    """
    Find the most frequently repeated CSS class + tag combination and
    extract records from those blocks.
    """
    # Count (tag, class) occurrences
    counter: Counter[tuple[str, str]] = Counter()
    for tag in soup.find_all(True):
        classes = tag.get("class", [])
        for cls in classes:
            counter[(tag.name, cls)] += 1

    # Filter to pairs with sufficient repetition
    candidates = [
        (tag_name, cls, count)
        for (tag_name, cls), count in counter.items()
        if count >= config.MIN_REPEATING_BLOCK_COUNT
        and tag_name not in ("html", "body", "head", "script", "style", "span", "a", "li", "p")
    ]

    if not candidates:
        return []

    # Pick most frequent
    candidates.sort(key=lambda x: -x[2])
    tag_name, cls, _ = candidates[0]
    blocks = soup.find_all(tag_name, class_=cls)
    logger.info(f"Repeating block: <{tag_name} class='{cls}'> × {len(blocks)}")

    records: list[Record] = []
    for block in blocks:
        texts = [clean_text(t) for t in block.stripped_strings if clean_text(t)]
        links = [resolve_url(base_url, a["href"]) for a in block.find_all("a", href=True)]
        images = [img["src"] for img in block.find_all("img", src=True)]

        if not texts:
            continue

        record: Record = {f"field_{i+1}": t for i, t in enumerate(texts[:10])}
        if links:
            record["link"] = links[0]
        if images:
            record["image"] = images[0]
        records.append(record)

    return _deduplicate_records(records)


# ─────────────────── 8. AI-ASSISTED ──────────────────────────────────────────

def _extract_ai_assisted(soup: BeautifulSoup, base_url: str) -> list[Record]:
    """
    Rule-based 'AI-assisted' schema inference.

    Steps:
      1. Strip noise tags (nav, footer, header, aside, script, style)
      2. Find the densest repeating structural pattern
      3. For each block, map child tags to semantic field names
      4. Return as records with inferred column names
    """
    # 1. Clean soup clone
    for noise in soup.find_all(["nav", "footer", "header", "aside", "script",
                                "style", "noscript", "iframe"]):
        noise.decompose()

    html_fragment = str(soup)[:config.AI_MAX_HTML_CHARS]
    clean_soup = BeautifulSoup(html_fragment, "lxml")

    # 2. Structural density analysis
    # Find tag+class combos whose children share a consistent schema
    counter: Counter[str] = Counter()
    for tag in clean_soup.find_all(True):
        cls = " ".join(tag.get("class", []))
        key = f"{tag.name}.{cls}" if cls else tag.name
        counter[key] += 1

    best_key, best_count = None, 0
    for key, count in counter.items():
        if count >= config.MIN_REPEATING_BLOCK_COUNT and count > best_count:
            tag_part = key.split(".")[0]
            if tag_part not in ("html", "body", "head", "div", "span", "p", "a",
                                 "ul", "ol", "li", "script", "style"):
                best_key, best_count = key, count

    # Fall back to plain <div> density
    if not best_key:
        best_key = "div"

    tag_name = best_key.split(".")[0]
    cls_part = best_key[len(tag_name) + 1:] if "." in best_key else None

    if cls_part:
        blocks = clean_soup.find_all(tag_name, class_=cls_part.split())
    else:
        blocks = clean_soup.find_all(tag_name)

    blocks = [b for b in blocks if len(list(b.stripped_strings)) >= 2][:50]

    if not blocks:
        logger.warning("AI-assisted extraction found no usable blocks")
        return []

    # 3. Per-block schema inference
    SEMANTIC_HINTS: list[tuple[str, list[str]]] = [
        ("name",        ["name", "title", "heading", "product", "brand"]),
        ("price",       ["price", "cost", "amount", "rate"]),
        ("rating",      ["rating", "stars", "score", "review"]),
        ("date",        ["date", "time", "posted", "published", "updated"]),
        ("location",    ["location", "city", "address", "place", "region"]),
        ("description", ["desc", "summary", "about", "body", "detail"]),
        ("author",      ["author", "by", "writer", "reporter"]),
        ("category",    ["category", "tag", "label", "type", "genre"]),
    ]

    def _infer_field_name(tag: Tag, text: str) -> str:
        combined = (
            " ".join(tag.get("class", []))
            + " "
            + tag.get("id", "")
            + " "
            + tag.get("itemprop", "")
        ).lower()

        for field, hints in SEMANTIC_HINTS:
            if any(h in combined for h in hints):
                return field

        # Fallback: use tag role
        if tag.name in ("h1", "h2", "h3", "h4"):
            return "title"
        if tag.name == "img":
            return "image"
        if tag.name == "a":
            return "link"
        if tag.name == "time":
            return "date"

        return normalize_column_name(text[:30]) or "field"

    records: list[Record] = []
    for block in blocks:
        record: Record = {}
        child_counts: Counter[str] = Counter()

        for child in block.find_all(True, recursive=True):
            if child.name in ("script", "style", "noscript"):
                continue

            if child.name == "img":
                field = "image"
                value = child.get("src", "")
            elif child.name == "a" and child.get("href"):
                field = "link"
                value = resolve_url(base_url, child["href"])
            else:
                value = clean_text(child.get_text(separator=" "))
                if not value or len(value) < 2:
                    continue
                field = _infer_field_name(child, value)

            # Avoid overwriting — append counter suffix on collision
            child_counts[field] += 1
            final_field = field if child_counts[field] == 1 else f"{field}_{child_counts[field]}"
            record[final_field] = value

        if len(record) >= 2:
            records.append(record)

    logger.info(f"AI-assisted extraction produced {len(records)} records with inferred schema")
    return _deduplicate_records(records)


# ─────────────────── Dedup helper ────────────────────────────────────────────

def _deduplicate_records(records: list[Record]) -> list[Record]:
    seen: set[str] = set()
    result: list[Record] = []
    for r in records:
        key = str(sorted(r.items()))
        if key not in seen:
            seen.add(key)
            result.append(r)
    return result


# ─────────────────── Main Parser ─────────────────────────────────────────────

class ExtractionResult:
    __slots__ = ("strategy", "dataframe", "raw_records")

    def __init__(self, strategy: str, dataframe: pd.DataFrame, raw_records: list[Record]):
        self.strategy = strategy
        self.dataframe = dataframe
        self.raw_records = raw_records


def parse(soup: BeautifulSoup, base_url: str) -> ExtractionResult:
    """
    Try each extraction strategy in priority order and return the first
    one that produces meaningful results.
    """
    for strategy in config.STRATEGY_PRIORITY:
        logger.info(f"Trying strategy: {strategy}")

        try:
            if strategy == "html_table":
                dfs = _extract_html_tables(soup, base_url)
                if dfs:
                    combined = pd.concat(dfs, ignore_index=True)
                    logger.success(f"Strategy '{strategy}' → {combined.shape[0]} rows")
                    return ExtractionResult(strategy, combined, combined.to_dict("records"))

            elif strategy == "product_listing":
                records = _extract_products(soup, base_url)
                if len(records) >= config.MIN_REPEATING_BLOCK_COUNT:
                    df = pd.DataFrame(records)
                    logger.success(f"Strategy '{strategy}' → {len(records)} records")
                    return ExtractionResult(strategy, df, records)

            elif strategy == "article_listing":
                records = _extract_articles(soup, base_url)
                if len(records) >= config.MIN_REPEATING_BLOCK_COUNT:
                    df = pd.DataFrame(records)
                    logger.success(f"Strategy '{strategy}' → {len(records)} records")
                    return ExtractionResult(strategy, df, records)

            elif strategy == "job_listing":
                records = _extract_jobs(soup, base_url)
                if len(records) >= config.MIN_REPEATING_BLOCK_COUNT:
                    df = pd.DataFrame(records)
                    logger.success(f"Strategy '{strategy}' → {len(records)} records")
                    return ExtractionResult(strategy, df, records)

            elif strategy == "card_block":
                records = _extract_cards(soup, base_url)
                if len(records) >= config.MIN_REPEATING_BLOCK_COUNT:
                    df = pd.DataFrame(records)
                    logger.success(f"Strategy '{strategy}' → {len(records)} records")
                    return ExtractionResult(strategy, df, records)

            elif strategy == "list_block":
                records = _extract_lists(soup, base_url)
                if len(records) >= config.MIN_REPEATING_BLOCK_COUNT:
                    df = pd.DataFrame(records)
                    logger.success(f"Strategy '{strategy}' → {len(records)} records")
                    return ExtractionResult(strategy, df, records)

            elif strategy == "repeating_block":
                records = _extract_repeating_blocks(soup, base_url)
                if len(records) >= config.MIN_REPEATING_BLOCK_COUNT:
                    df = pd.DataFrame(records)
                    logger.success(f"Strategy '{strategy}' → {len(records)} records")
                    return ExtractionResult(strategy, df, records)

            elif strategy == "ai_assisted":
                records = _extract_ai_assisted(soup, base_url)
                if records:
                    df = pd.DataFrame(records)
                    logger.success(f"Strategy '{strategy}' → {len(records)} records")
                    return ExtractionResult(strategy, df, records)

        except Exception as exc:
            logger.warning(f"Strategy '{strategy}' raised: {exc}")
            continue

    # Absolute fallback — dump visible text
    logger.warning("All strategies failed — falling back to plain text dump")
    texts = [clean_text(t) for t in soup.stripped_strings if clean_text(t)]
    df = pd.DataFrame({"text": texts})
    return ExtractionResult("fallback_text", df, df.to_dict("records"))
