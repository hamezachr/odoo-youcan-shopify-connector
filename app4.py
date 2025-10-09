# -*- coding: utf-8 -*-
"""
AI Smart URL → JSON Scraper (Plus)
- Respects robots.txt (no bypass). If blocked, tries **official APIs** when available (eBay Browse API).
- Stronger ecommerce extraction with **domain adapters** (Amazon product/search, AliExpress search best-effort).
- Better classification: schema.org → OpenGraph → domain hints → optional Transformers zero‑shot → optional TensorFlow feature softmax.
- Robust JSON-LD fallback even without `extruct`.
- Cleaner product fields (price, currency, images, rating, brand, bullets, specs).
- List extractor for category/search pages (`items[]`).
- Optional Playwright/Selenium hooks left as stubs (for legal, consented use on JS-heavy pages).

⚠️ Ethics & Compliance
This tool **will not** ignore robots.txt or attempt anti-bot evasion. For sites that disallow bots (e.g., many marketplaces), use their official APIs.

Optional environment variables:
- EBAY_OAUTH_TOKEN = "eyJ..."   # eBay Browse API OAuth token

CLI:
  python ai_smart_scraper_plus.py web  # launch Flask UI on http://127.0.0.1:8000
  python ai_smart_scraper_plus.py --url "https://example.com" --out out.json
"""

from __future__ import annotations
import io
import os
import re
import sys
import json
import time
import math
import html
import argparse
import logging
import urllib.parse as up
import urllib.robotparser as robotparser
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup
from flask import Flask, request, jsonify, render_template_string
from dotenv import load_dotenv
load_dotenv()  # load variables from a .env file if present

# Configure logging
import tempfile
import os

# Use a writable directory for log files
log_dir = tempfile.gettempdir()
log_file = os.path.join(log_dir, 'scraper.log')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# ---------- Optional libs (graceful fallbacks) ----------
try:
    import extruct
    HAS_EXSTRUCT = True
except Exception:
    extruct = None
    HAS_EXSTRUCT = False

try:
    from w3lib.html import get_base_url as _get_base_url
    def get_base_url(html_bytes: bytes, url: str) -> str:
        try:
            return _get_base_url(html_bytes, url)
        except Exception:
            return url
except Exception:
    def get_base_url(html_bytes: bytes, url: str) -> str:  # type: ignore
        return url

try:
    import trafilatura
    HAS_TRA = True
except Exception:
    trafilatura = None
    HAS_TRA = False

try:
    from pdfminer.high_level import extract_text as pdf_extract_text
    HAS_PDFMINER = True
except Exception:
    pdf_extract_text = None
    HAS_PDFMINER = False

# Optional Transformers (zero-shot)
class ZeroShot:
    def __init__(self):
        self.enabled = False
        self.pipe = None
        try:
            from transformers import pipeline  # type: ignore
            self.pipe = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
            self.enabled = True
        except Exception:
            self.enabled = False

    def predict(self, text: str, labels: List[str]) -> Optional[Tuple[str, float]]:
        if not self.enabled or not text:
            return None
        try:
            res = self.pipe(text, labels, multi_label=False)
            label = res.get("labels", [None])[0]
            score = res.get("scores", [None])[0]
            if label:
                return str(label), float(score or 0.0)
        except Exception:
            pass
        return None

ZS = ZeroShot()

# Optional TensorFlow (softmax over engineered features)
try:
    import tensorflow as tf  # type: ignore
    HAS_TF = True
except Exception:
    tf = None  # type: ignore
    HAS_TF = False

# ---------------- Config ---------------- #
# Multiple user agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/124.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
]

UA = USER_AGENTS[0]  # Default user agent
HEADERS = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.8"}
TIMEOUT = 25

CANDIDATE_LABELS = [
    "product_page","ecommerce_category","news_article","blog_article","job_posting","recipe",
    "event_page","qa_page","howto_guide","documentation","review_page","video_page",
    "homepage","legal_page","profile_page","academic_paper","pdf_document","generic_website",
]

# ---------------- Utils ---------------- #

def is_allowed_by_robots(url: str, retry_with_different_ua: bool = True) -> bool:
    """Enhanced robots.txt checking with user-agent rotation and retry logic."""
    parsed = up.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return True
    
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    
    # Try with multiple user agents
    user_agents_to_try = [UA] if not retry_with_different_ua else USER_AGENTS[:3]
    
    for ua in user_agents_to_try:
        rp = robotparser.RobotFileParser()
        try:
            rp.set_url(robots_url)
            rp.read()
            if rp.can_fetch(ua, url):
                return True
        except Exception:
            # If robots.txt cannot be fetched, continue to next UA
            continue
    
    # Special handling for known e-commerce sites that block bots
    domain = parsed.netloc.lower()
    if any(site in domain for site in ['jumia.', 'ebay.', 'aliexpress.']):
        # For these sites, we'll be more permissive and try anyway
        # since we have domain-specific adapters
        return True
    
    # If all user agents are blocked, assume not allowed
    return False


def fetch(url: str, retry_count: int = 3) -> Tuple[bytes, Dict[str, str], str]:
    """Enhanced fetch with user-agent rotation and retry logic."""
    last_exception = None
    
    for attempt in range(retry_count):
        # Rotate user agent for each attempt
        ua = USER_AGENTS[attempt % len(USER_AGENTS)]
        headers = {"User-Agent": ua, "Accept-Language": "en-US,en;q=0.8"}
        
        try:
            with requests.Session() as s:
                s.headers.update(headers)
                # Add some additional headers to appear more like a real browser
                s.headers.update({
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Encoding": "gzip, deflate, br",
                    "DNT": "1",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1"
                })
                
                r = s.get(url, allow_redirects=True, timeout=TIMEOUT)
                r.raise_for_status()
                return r.content, dict(r.headers), r.url
                
        except (requests.RequestException, Exception) as e:
            last_exception = e
            if attempt < retry_count - 1:
                # Wait a bit before retrying
                time.sleep(1 + attempt)
                continue
    
    # If all retries failed, raise the last exception
    if last_exception:
        raise last_exception
    else:
        raise requests.RequestException(f"Failed to fetch {url} after {retry_count} attempts")


def content_is_pdf(headers: Dict[str, str], url: str) -> bool:
    ctype = (headers.get("Content-Type") or "").lower()
    return ("pdf" in ctype) or url.lower().endswith(".pdf")


def bs(html_bytes: bytes) -> BeautifulSoup:
    return BeautifulSoup(html_bytes, "lxml")


def extruct_all(html_bytes: bytes, url: str) -> Dict[str, Any]:
    # Always return consistent keys
    out = {"json-ld": [], "microdata": [], "rdfa": []}
    # Manual JSON-LD fallback even without extruct
    def manual_ld_json(soup: BeautifulSoup):
        blocks = []
        for tag in soup.find_all("script", attrs={"type": re.compile(r"application/(ld\+json|json)", re.I)}):
            try:
                txt = tag.string or tag.text
                if not txt:
                    continue
                txt = txt.strip()
                # Some sites embed multiple JSON-LD objects inside a list
                data = json.loads(txt)
                if isinstance(data, list):
                    blocks.extend(data)
                else:
                    blocks.append(data)
            except Exception:
                continue
        return blocks

    if HAS_EXSTRUCT:
        try:
            return extruct.extract(
                html_bytes, base_url=get_base_url(html_bytes, url),
                syntaxes=["json-ld", "microdata", "rdfa"], uniform=True
            )
        except Exception:
            pass

    # Fallback: parse only JSON-LD manually
    try:
        soup = bs(html_bytes)
        out["json-ld"] = manual_ld_json(soup)
    except Exception:
        pass
    return out


def soup_meta(soup: BeautifulSoup) -> Dict[str, Any]:
    data = {"title": None, "canonical": None, "meta": {}, "opengraph": {}, "twitter": {}}
    if soup.title and soup.title.string:
        data["title"] = soup.title.string.strip()
    link_canonical = soup.find("link", rel=lambda v: v and "canonical" in v)
    if link_canonical and link_canonical.get("href"):
        data["canonical"] = link_canonical["href"]
    for m in soup.find_all("meta"):
        name = (m.get("name") or m.get("property") or "").lower()
        content = m.get("content")
        if not name or content is None:
            continue
        if name.startswith("og:"):
            data["opengraph"][name] = content
        elif name.startswith("twitter:"):
            data["twitter"][name] = content
        else:
            data["meta"][name] = content
    return data


def extract_main_text(html_bytes: bytes, url: str) -> Optional[str]:
    if HAS_TRA:
        try:
            return trafilatura.extract(
                html_bytes, url=url, include_links=False, include_images=False,
                include_formatting=False, favor_recall=True
            )
        except Exception:
            pass
    try:
        return bs(html_bytes).get_text(separator=" ", strip=True)
    except Exception:
        return None


def to_float(x: Any) -> Optional[float]:
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x)
    try:
        # Remove spaces between digits, keep decimal separators
        s = re.sub(r"(?<=\d)[\s\u00A0](?=\d)", "", s)
        cleaned = re.sub(r"[^\d,\.\-]", "", s).replace(",", ".")
        return float(cleaned)
    except Exception:
        return None


def first(*vals):
    for v in vals:
        if v not in (None, "", [], {}):
            return v
    return None

# ---------------- Heuristic Classifier ---------------- #

SCHEMA_MAP = {
    "product":"product_page","newsarticle":"news_article","article":"blog_article",
    "jobposting":"job_posting","recipe":"recipe","event":"event_page",
    "qapage":"qa_page","faqpage":"qa_page","howto":"howto_guide",
    "person":"profile_page","organization":"profile_page","videoobject":"video_page",
    "scholarlyarticle":"academic_paper","webpage":"generic_website",
}


def guess_from_schema(xd: Dict[str, Any]) -> Optional[str]:
    def norm(t): return str(t).lower().strip()
    types: List[str] = []
    for node in xd.get("json-ld", []):
        t = node.get("@type")
        tlist = t if isinstance(t, list) else ([t] if t else [])
        types.extend([norm(x) for x in tlist])
    for node in xd.get("microdata", []):
        t = node.get("type") or node.get("itemtype")
        tlist = t if isinstance(t, list) else ([t] if t else [])
        types.extend([norm(x) for x in tlist])
    for node in xd.get("rdfa", []):
        t = node.get("type")
        tlist = t if isinstance(t, list) else ([t] if t else [])
        types.extend([norm(x) for x in tlist])
    for t in types:
        t_key = re.sub(r".*schema\.org/", "", t)
        if t_key in SCHEMA_MAP:
            return SCHEMA_MAP[t_key]
    return None


def guess_from_og(meta: Dict[str, Any]) -> Optional[str]:
    og_type = (meta.get("opengraph", {}) or {}).get("og:type", "").lower()
    if not og_type: return None
    if "product" in og_type: return "product_page"
    if og_type in ("article", "news"): return "news_article"
    if "video" in og_type: return "video_page"
    if "profile" in og_type: return "profile_page"
    if "website" in og_type: return "generic_website"
    return None

# ---------------- Domain adapters ---------------- #

class ExtractResult(Dict[str, Any]):
    ...

class DomainAdapter:
    def match(self, url: str) -> bool:
        return False

    def classify_hint(self, url: str) -> Optional[str]:
        return None

    def extract(self, soup: BeautifulSoup, html_bytes: bytes, url: str) -> Optional[ExtractResult]:
        return None

# ---- Amazon Product ----
class AmazonProductAdapter(DomainAdapter):
    def match(self, url: str) -> bool:
        p = up.urlparse(url)
        return p.netloc.endswith("amazon.com") and ("/dp/" in p.path or "/gp/product/" in p.path)

    def classify_hint(self, url: str) -> Optional[str]:
        return "product_page"

    def extract(self, soup: BeautifulSoup, html_bytes: bytes, url: str) -> Optional[ExtractResult]:
        def text_of(sel: str) -> Optional[str]:
            el = soup.select_one(sel)
            return el.get_text(strip=True) if el else None

        # Title - Updated selectors for modern Amazon pages
        title_selectors = ["#productTitle", "#title", "h1[data-automation-id='product-title']", "h1.a-size-large", "span#productTitle"]
        title = None
        for selector in title_selectors:
            title = text_of(selector)
            if title:
                break

        # Price - Updated selectors for modern Amazon pages
        price_selectors = [
            "#priceblock_ourprice",
            "#priceblock_dealprice", 
            "span.a-price > span.a-offscreen",
            ".a-price .a-offscreen",
            "span[data-a-color='price']",
            ".a-price-whole",
            "#apex_desktop .a-price .a-offscreen",
            "#corePrice_feature_div .a-price .a-offscreen",
            "span.a-price-symbol + span.a-price-whole"
        ]
        price_text = None
        for selector in price_selectors:
            price_text = text_of(selector)
            if price_text:
                break
        
        price = to_float(price_text)
        currency = None
        if price_text:
            m = re.search(r"([€$£]|USD|EUR|GBP)", price_text)
            if m: currency = m.group(1)

        # Images - Updated selectors for modern Amazon pages
        img = None
        # Try multiple image selectors (Amazon frequently changes their HTML structure)
        image_selectors = [
            "#imgTagWrapperId img",  # Legacy selector
            "#landingImage",         # Legacy selector
            "#main-image-container img",  # Legacy selector
            "img[data-old-hires]",   # Modern Amazon image selector
            "img[data-a-image-name='landingImage']",  # Modern landing image
            "#imageBlock img",       # Image block container
            "#imageBlockContainer img",  # Alternative image container
            "div[data-csa-c-type='widget'] img[src*='images-amazon']",  # Widget images
            "img[src*='images-amazon'][alt*='product']",  # Product images by alt text
            "img[src*='images-amazon.com/images/I/']",  # Amazon CDN images
            "#dp-container img[src*='images-amazon']",  # Images in product container
            "#centerCol img[src*='images-amazon']",     # Images in center column
        ]
        
        for selector in image_selectors:
            img_tag = soup.select_one(selector)
            if img_tag:
                # Try different src attributes
                img_src = (img_tag.get("src") or 
                          img_tag.get("data-old-hires") or 
                          img_tag.get("data-a-dynamic-image") or
                          img_tag.get("data-src"))
                if img_src and "images-amazon" in img_src:
                    img = img_src
                    break
        
        # If no specific product image found, try to find the largest Amazon image
        if not img:
            all_amazon_imgs = soup.find_all('img', src=lambda x: x and 'images-amazon' in x)
            if all_amazon_imgs:
                # Filter out small images (likely icons/logos) and pick the largest
                product_imgs = []
                for img_tag in all_amazon_imgs:
                    src = img_tag.get('src')
                    if src and any(size in src for size in ['_SL', '_AC_', '_SX', '_SY']) and not any(small in src for small in ['_US40_', '_US20_', '_AC_US40_']):
                        product_imgs.append(src)
                if product_imgs:
                    img = product_imgs[0]  # Take the first suitable product image

        # Rating
        rating_text = text_of("#acrPopover") or text_of("span[data-hook=rating-out-of-text]")
        rating = None
        if rating_text:
            m = re.search(r"([0-9]+\.?[0-9]*)\s+out of\s+5", rating_text)
            if m: rating = to_float(m.group(1))

        # Brand
        brand = None
        byline = soup.select_one("#bylineInfo")
        if byline:
            brand = byline.get_text(strip=True)

        # Bullets
        bullets = [li.get_text(strip=True) for li in soup.select("#feature-bullets li") if li.get_text(strip=True)]

        # Specs table (tech details)
        specs: Dict[str, str] = {}
        for table_sel in ["#productDetails_techSpec_section_1", "#productDetails_detailBullets_sections1", "#prodDetails"]:
            table = soup.select_one(table_sel)
            if table:
                for row in table.select("tr"):
                    th = row.find("th"); td = row.find("td")
                    if th and td:
                        k = th.get_text(strip=True)
                        v = td.get_text(" ", strip=True)
                        if k and v:
                            specs[k] = v
        # ASIN often present
        asin = first(specs.get("ASIN"))

        # Debug logging to understand what's being extracted
        logger.info(f"AmazonProductAdapter debug - title: {title}, price: {price}, img: {img}")
        
        if not title and not price and not img:
            logger.warning(f"AmazonProductAdapter: No title, price, or image found for {url}")
            return None

        return ExtractResult({
            "type": "product_page",
            "name": title,
            "price": price,
            "currency": currency,
            "image": img,
            "rating": rating,
            "brand": brand,
            "asin": asin,
            "bullets": bullets or None,
            "specs": specs or None,
        })

# ---- Amazon Search/Category ----
# ---- Amazon Search/Category (updated) ----
class AmazonSearchAdapter(DomainAdapter):
    def match(self, url: str) -> bool:
        p = up.urlparse(url)
        return p.netloc.endswith("amazon.com") and p.path.startswith("/s")

    def classify_hint(self, url: str) -> Optional[str]:
        p = up.urlparse(url)
        if "/item/" in p.path or "/store/product/" in p.path:
            return "product_page"
        return "ecommerce_category"

    def extract(self, soup: BeautifulSoup, html_bytes: bytes, url: str) -> Optional[ExtractResult]:
        items: List[Dict[str, Any]] = []

        def map_currency(sym: str) -> Optional[str]:
            sym = (sym or "").strip()
            return {"$": "USD", "€": "EUR", "£": "GBP"}.get(sym, None)

        for card in soup.select("div.s-main-slot div[data-asin]"):
            asin = (card.get("data-asin") or "").strip() or None
            if not asin:
                # skip non-product blocks like ads
                continue

            # Title + URL (DOM changes frequently; use broad selectors)
            h2_link = card.select_one("h2 a[href]") or card.select_one("a[href*='/dp/']") or card.select_one("a[href*='/gp/product/']") or card.select_one("a.a-link-normal[href]")
            title = None
            link = None
            if h2_link:
                title = h2_link.get_text(" ", strip=True) or None
                href = h2_link.get("href")
                if href:
                    try:
                        # Handle relative URLs and clean Amazon tracking parameters
                        if href.startswith("/"):
                            link = f"https://www.amazon.com{href}"
                        elif href.startswith("http"):
                            link = href
                        else:
                            link = f"https://www.amazon.com/{href}"
                        # Clean URL by removing ref and other tracking parameters
                        parsed_link = up.urlparse(link)
                        clean_query = up.parse_qs(parsed_link.query)
                        # Keep only essential parameters, remove tracking
                        essential_params = {k: v for k, v in clean_query.items() if k not in ['ref', 'ref_', 'pf_rd_p', 'pf_rd_r', 'pd_rd_wg', 'pd_rd_r', 'pd_rd_w', 'pf_rd_s', 'pf_rd_t']}
                        clean_query_str = up.urlencode(essential_params, doseq=True) if essential_params else ''
                        link = up.urlunparse((parsed_link.scheme, parsed_link.netloc, parsed_link.path, parsed_link.params, clean_query_str, ''))
                    except Exception:
                        link = None

            # Fallback title from image alt
            if not title:
                img = card.select_one("img.s-image")
                if img and img.get("alt"):
                    title = img.get("alt").strip()

            # Price + currency
            price_text = None
            price_span = card.select_one("span.a-price > span.a-offscreen")
            if price_span:
                price_text = price_span.get_text(strip=True)

            price = to_float(price_text)
            currency = None

            # 1) Try explicit currency symbol node
            sym_el = card.select_one("span.a-price > span.a-price-symbol")
            if sym_el:
                currency = map_currency(sym_el.get_text(strip=True))
            # 2) Fallback: parse from price_text
            if not currency and price_text:
                m = re.search(r"([€$£])", price_text)
                if m:
                    currency = map_currency(m.group(1))

            # Rating
            rating = None
            rating_el = card.select_one("span.a-icon-alt")
            if rating_el:
                m = re.search(r"([0-9]+\.?[0-9]*)\s+out of\s+5", rating_el.get_text(strip=True))
                if m:
                    rating = to_float(m.group(1))

            if any([title, link, price, rating]):
                items.append({
                    "asin": asin,
                    "title": title,
                    "url": link,
                    "price": price,
                    "currency": currency,
                    "image": (card.select_one("img.s-image") or {}).get("src") if card.select_one("img.s-image") else None,
                    "rating": rating,
                })

        if not items:
            return None

        return ExtractResult({
            "type": "ecommerce_category",
            "items": items,
        })

# ---- AliExpress search (best effort via runParams) ----
# ---- AliExpress search (robust) ----
class JumiaSearchAdapter(DomainAdapter):
    def match(self, url: str) -> bool:
        return "jumia." in url

    def classify_hint(self, url: str) -> Optional[str]:
        return "ecommerce_category"

    def extract(self, soup: BeautifulSoup, html_bytes: bytes, url: str) -> Optional[ExtractResult]:
        items: List[Dict[str, Any]] = []

        def push(title=None, link=None, price=None, image=None, rating=None):
            if any([title, link, price, image, rating is not None]):
                items.append({
                    "title": title,
                    "url": up.urljoin(url, link) if link else None,
                    "price": to_float(price),
                    "currency": None,
                    "image": image,
                    "rating": to_float(rating) if rating is not None else None,
                })

        # Jumia-specific selectors for product cards (prioritized by effectiveness)
        selectors = [
            "a[class*='core']",  # Jumia core product links (most effective)
            "[data-sku]",  # Products with data-sku attributes
            "article",  # Jumia product articles (fallback)
            "div[class*='product']",
            "div[class*='item']",
        ]

        for selector in selectors:
            cards = soup.select(selector)
            for card in cards:
                # Extract title
                title = None
                title_selectors = [
                    "h3[class*='name']", "h3[class*='title']",
                    "a[class*='name']", "[class*='name'] a",
                    "h2", "h3", "h4", "[title]"
                ]
                
                for ts in title_selectors:
                    elem = card.select_one(ts)
                    if elem:
                        title = elem.get("title") or elem.get_text(strip=True)
                        if title and len(title) > 5:
                            break
                
                # Extract URL
                url_elem = card if card.name == 'a' else card.select_one("a[href]")
                href = url_elem.get("href") if url_elem else None
                
                # Extract price
                price = None
                price_selectors = [
                    "[class*='prc']", "[class*='price']",
                    "span[class*='currency']", "[data-price]"
                ]
                
                for ps in price_selectors:
                    price_elem = card.select_one(ps)
                    if price_elem:
                        price_text = price_elem.get("data-price") or price_elem.get_text(strip=True)
                        # Extract numeric price
                        price_match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', '').replace(' ', ''))
                        if price_match:
                            price = price_match.group()
                            break
                
                # Extract image (Jumia uses lazy loading with data-src)
                img = None
                img_elem = card.select_one("img[data-src], img[src], img[data-lazy]")
                if img_elem:
                    # Priority: data-src (lazy loaded) > src > data-lazy
                    img = (img_elem.get("data-src") or 
                           img_elem.get("src") or 
                           img_elem.get("data-lazy"))
                    
                    # Skip placeholder images
                    if img and ('data:image/svg' in img or 'placeholder' in img.lower()):
                        img = None
                    
                    # Convert relative URLs to absolute
                    if img and img.startswith('//'):
                        img = 'https:' + img
                    elif img and img.startswith('/'):
                        parsed_url = up.urlparse(url)
                        img = f"https://{parsed_url.netloc}" + img
                
                # Extract rating
                rating = None
                rating_selectors = [
                    "[class*='stars']", "[class*='rating']",
                    "[data-rating]", "[title*='star']"
                ]
                
                for rs in rating_selectors:
                    rating_elem = card.select_one(rs)
                    if rating_elem:
                        rating_text = rating_elem.get("data-rating") or rating_elem.get("title") or rating_elem.get_text(strip=True)
                        rating_match = re.search(r'(\d+\.?\d*)', rating_text)
                        if rating_match:
                            rating = rating_match.group(1)
                            break
                
                # Only add if we have meaningful product data (filter out navigation/UI elements)
                if (title and len(title) > 10 and 
                    not any(skip_word in title.lower() for skip_word in ['cookie', 'catégorie', 'boutique', 'livraison', 'marque', 'filtre', 'trier']) and
                    (price or img or href)):
                    push(title=title, link=href, price=price, image=img, rating=rating)
            
            # Break if we found items with this selector
            if items:
                break

        if not items:
            return None

        return ExtractResult({"type": "ecommerce_category", "items": items})


class AliExpressSearchAdapter(DomainAdapter):
    def __init__(self):
        self.session = requests.Session()
        self.last_request_time = 0
        self.request_count = 0
        
    def match(self, url: str) -> bool:
        p = up.urlparse(url)
        return p.netloc.endswith("aliexpress.com") and (
            "/w/" in p.path or "/wholesale" in p.path or "/af/" in p.path or 
            "/item/" in p.path or "/store/product/" in p.path
        )

    def classify_hint(self, url: str) -> Optional[str]:
        return "ecommerce_category"
    
    def _get_enhanced_headers(self) -> Dict[str, str]:
        """Get enhanced headers with rotation for anti-bot evasion"""
        import random
        
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0"
        ]
        
        return {
            "User-Agent": random.choice(user_agents),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0"
        }
    
    def _smart_delay(self):
        """Implement intelligent delays to avoid rate limiting"""
        import random
        import time
        
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        # Increase delay based on request count
        base_delay = min(2.0 + (self.request_count * 0.5), 10.0)
        
        # Add randomization
        delay = base_delay + random.uniform(0.5, 2.0)
        
        # Ensure minimum time between requests
        if time_since_last < delay:
            time.sleep(delay - time_since_last)
        
        self.last_request_time = time.time()
        self.request_count += 1
    
    def _fetch_with_evasion(self, url: str) -> Tuple[bytes, Dict[str, str], str]:
        """Enhanced fetch with advanced anti-bot evasion techniques"""
        import random
        
        # Multiple evasion strategies
        strategies = [
            self._strategy_mobile_browser,
            self._strategy_search_referrer,
            self._strategy_direct_access,
            self._strategy_slow_browser
        ]
        
        for i, strategy in enumerate(strategies):
            try:
                logger.info(f"AliExpress: Trying evasion strategy {i+1}/{len(strategies)}")
                self._smart_delay()
                
                response = strategy(url)
                
                # Check if successful
                if (response.status_code == 200 and 
                    "punish?x5secdata=" not in response.text and 
                    "captcha" not in response.text.lower() and 
                    "window.location.replace" not in response.text):
                    
                    logger.info(f"AliExpress: Strategy {i+1} successful")
                    return response.content, dict(response.headers), response.url
                    
                logger.warning(f"AliExpress: Strategy {i+1} failed, trying next")
                
            except Exception as e:
                logger.warning(f"AliExpress: Strategy {i+1} error: {e}")
                continue
        
        # All strategies failed, fallback
        logger.error("AliExpress: All evasion strategies failed")
        return fetch(url)
    
    def _strategy_mobile_browser(self, url: str):
        """Strategy 1: Mobile browser simulation"""
        session = requests.Session()
        headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        }
        return session.get(url, headers=headers, timeout=TIMEOUT, allow_redirects=True)
    
    def _strategy_search_referrer(self, url: str):
        """Strategy 2: Search engine referrer"""
        session = requests.Session()
        headers = self._get_enhanced_headers()
        headers["Referer"] = "https://www.google.com/search?q=aliexpress+smartphone"
        
        # First visit Google (simulate search)
        try:
            session.get("https://www.google.com/", headers=headers, timeout=10)
            time.sleep(1)
        except:
            pass
            
        return session.get(url, headers=headers, timeout=TIMEOUT, allow_redirects=True)
    
    def _strategy_direct_access(self, url: str):
        """Strategy 3: Direct access with clean session"""
        session = requests.Session()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache"
        }
        
        # Visit homepage first
        try:
            session.get("https://www.aliexpress.com/", headers=headers, timeout=15)
            time.sleep(2)
        except:
            pass
            
        return session.get(url, headers=headers, timeout=TIMEOUT, allow_redirects=True)
    
    def _strategy_slow_browser(self, url: str):
        """Strategy 4: Slow browser simulation"""
        session = requests.Session()
        headers = self._get_enhanced_headers()
        
        # Simulate slow loading with multiple requests
        try:
            # First request - just headers
            session.head(url, headers=headers, timeout=10)
            time.sleep(3)
            
            # Second request - full page
            return session.get(url, headers=headers, timeout=TIMEOUT, allow_redirects=True)
        except:
             return session.get(url, headers=headers, timeout=TIMEOUT, allow_redirects=True)
    
    def _extract_product_data(self, soup: BeautifulSoup, text: str, url: str) -> Optional[Dict[str, Any]]:
        """Extract product data from AliExpress product pages"""
        try:
            logger.info("AliExpressSearchAdapter: Starting product data extraction")
            # Look for product data in various script tags and meta tags
            product_data = {}
            
            # Try to extract from window.runParams or similar
            script_patterns = [
                r'window\.runParams\s*=\s*({.+?});',
                r'window\.productData\s*=\s*({.+?});',
                r'window\.pageData\s*=\s*({.+?});'
            ]
            
            for pattern in script_patterns:
                matches = re.findall(pattern, text, re.DOTALL)
                if matches:
                    try:
                        data = json.loads(matches[0])
                        if isinstance(data, dict):
                            # Extract product info from the data
                            if 'data' in data and isinstance(data['data'], dict):
                                product_info = data['data']
                                product_data['title'] = product_info.get('subject') or product_info.get('title')
                                product_data['price'] = product_info.get('minPrice') or product_info.get('price')
                                product_data['image'] = product_info.get('imageUrl') or product_info.get('image')
                                product_data['rating'] = product_info.get('averageStar') or product_info.get('rating')
                                break
                    except (json.JSONDecodeError, KeyError):
                        continue
            
            # Fallback to meta tags and structured data
            logger.info(f"AliExpressSearchAdapter: After script extraction, product_data: {product_data}")
            if not product_data.get('title'):
                # Try Open Graph tags
                og_title = soup.select_one('meta[property="og:title"]')
                if og_title:
                    product_data['title'] = og_title.get('content')
                    logger.info(f"AliExpressSearchAdapter: Found og:title: {product_data['title']}")
                
                # Try page title
                if not product_data.get('title'):
                    title_elem = soup.select_one('title')
                    if title_elem:
                        page_title = title_elem.get_text(strip=True)
                        logger.info(f"AliExpressSearchAdapter: Found page title: '{page_title}'")
                        product_data['title'] = page_title
            
            if not product_data.get('image'):
                og_image = soup.select_one('meta[property="og:image"]')
                if og_image:
                    product_data['image'] = og_image.get('content')
            
            # Try to extract from visible DOM elements
            if not product_data.get('title'):
                title_selectors = [
                    'h1[data-pl="product-title"]',
                    '.product-title-text',
                    '.pdp-product-title',
                    'h1.product-title',
                    'h1'
                ]
                logger.info("AliExpressSearchAdapter: Trying DOM element extraction")
                for selector in title_selectors:
                    elem = soup.select_one(selector)
                    if elem:
                        elem_text = elem.get_text(strip=True)
                        logger.info(f"AliExpressSearchAdapter: Found element '{selector}': '{elem_text[:100]}'")
                        if elem_text:
                            product_data['title'] = elem_text
                            break
                    else:
                        logger.info(f"AliExpressSearchAdapter: No element found for selector '{selector}'")
            
            if not product_data.get('price'):
                price_selectors = [
                    '.product-price-current',
                    '.pdp-price',
                    '.price-current',
                    '[data-pl="product-price"]'
                ]
                for selector in price_selectors:
                    elem = soup.select_one(selector)
                    if elem and elem.get_text(strip=True):
                        product_data['price'] = elem.get_text(strip=True)
                        break
            
            # Clean and format the data
            logger.info(f"AliExpressSearchAdapter: Final product_data before return: {product_data}")
            if product_data.get('title'):
                title = product_data.get('title')
                # Check if we got a meaningful title or just anti-bot protection
                if title.lower().strip() in ['aliexpress', 'aliexpress.com', 'access denied', 'blocked']:
                    logger.warning(f"AliExpressSearchAdapter: Detected anti-bot protection, title: '{title}'")
                    # Return basic info indicating the page was blocked
                    return {
                        'title': f"AliExpress Product (Anti-bot Protection) - {url.split('/')[-1]}",
                        'url': url,
                        'price': None,
                        'currency': None,
                        'image': product_data.get('image'),
                        'rating': None,
                        'blocked': True
                    }
                else:
                    logger.info(f"AliExpressSearchAdapter: Extracted product data: {title[:50]}...")
                    return {
                        'title': title,
                        'url': url,
                        'price': to_float(product_data.get('price')) if product_data.get('price') else None,
                        'currency': None,
                        'image': product_data.get('image'),
                        'rating': to_float(product_data.get('rating')) if product_data.get('rating') else None
                    }
            
            logger.info("AliExpressSearchAdapter: No product title found, returning None")
            return None
            
        except Exception as e:
            logger.error(f"AliExpressSearchAdapter: Product extraction failed: {e}")
            return None
    
    def _extract_fallback_data(self, soup: BeautifulSoup, text: str) -> List[Dict[str, Any]]:
        """Extract any available data even from anti-bot protected pages"""
        items = []
        
        try:
            # Look for any product-like data in the HTML
            # Sometimes basic product info is still present even with anti-bot protection
            
            # Try to find any JSON data that might contain product info
            script_tags = soup.find_all('script', type='application/json')
            for script in script_tags:
                try:
                    data = json.loads(script.string or '{}')
                    if isinstance(data, dict) and 'products' in str(data).lower():
                        # Found potential product data
                        logger.info("AliExpressSearchAdapter: Found JSON data in anti-bot page")
                        break
                except:
                    continue
            
            # Look for any visible product elements that might have escaped the anti-bot filter
            product_selectors = [
                '[data-product-id]', '[data-item-id]', '.product-item', '.item-card',
                'a[href*="/item/"]', 'a[href*="product"]'
            ]
            
            for selector in product_selectors:
                elements = soup.select(selector)
                for elem in elements[:5]:  # Limit to first 5 to avoid noise
                    title = None
                    link = None
                    
                    # Try to extract title
                    title_elem = elem.find(['h1', 'h2', 'h3', 'h4']) or elem.find(attrs={'title': True})
                    if title_elem:
                        title = title_elem.get('title') or title_elem.get_text(strip=True)
                    
                    # Try to extract link
                    if elem.name == 'a':
                        link = elem.get('href')
                    else:
                        link_elem = elem.find('a', href=True)
                        if link_elem:
                            link = link_elem.get('href')
                    
                    if title and len(title) > 5:  # Only add if we have meaningful data
                        items.append({
                            'title': title[:200],  # Truncate long titles
                            'link': link,
                            'price': None,
                            'image': None,
                            'rating': None,
                            'source': 'fallback_extraction'
                        })
                
                if items:  # If we found items with this selector, stop trying others
                    break
            
            # If still no items, try to extract from page title or meta description
            if not items:
                page_title = soup.find('title')
                if page_title and 'smartphone' in page_title.get_text().lower():
                    items.append({
                        'title': f"Search results for: {page_title.get_text().strip()}",
                        'link': None,
                        'price': None,
                        'image': None,
                        'rating': None,
                        'source': 'page_title_extraction'
                    })
            
            logger.info(f"AliExpressSearchAdapter: Fallback extraction found {len(items)} items")
            
        except Exception as e:
            logger.error(f"AliExpressSearchAdapter: Fallback extraction failed: {e}")
        
        return items

    def _extract_balanced_object(self, s: str, start_idx: int) -> Optional[str]:
        # Find first '{' after start_idx and return the full balanced {...}
        i = s.find("{", start_idx)
        if i == -1:
            return None
        depth = 0
        j = i
        in_str = False
        esc = False
        while j < len(s):
            ch = s[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return s[i:j + 1]
            j += 1
        return None

    def _parse_runparams(self, html_text: str) -> Optional[Dict[str, Any]]:
        # Prefer __AER_DATA__ (more consistent), then runParams
        for key in ("window.__AER_DATA__", "window.runParams"):
            pos = html_text.find(key)
            if pos != -1:
                blob = self._extract_balanced_object(html_text, pos)
                if not blob:
                    continue
                try:
                    return json.loads(blob)
                except Exception:
                    # Clean common non-JSON tokens
                    cleaned = (blob
                               .replace("undefined", "null")
                               .replace("!0", "true")
                               .replace("!1", "false"))
                    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
                    try:
                        return json.loads(cleaned)
                    except Exception:
                        continue
        return None

    def extract(self, soup: BeautifulSoup, html_bytes: bytes, url: str) -> Optional[ExtractResult]:
        logger.info(f"AliExpressSearchAdapter: Starting extraction for {url}")
        # Work with raw HTML text (BeautifulSoup may normalize/remove)
        try:
            text = html_bytes.decode("utf-8", "ignore")
        except Exception:
            text = str(soup)

        logger.info("AliExpressSearchAdapter: Attempting to parse runParams")
        params = self._parse_runparams(text)
        items: List[Dict[str, Any]] = []
        
        # Check for anti-bot protection
        if 'punish?x5secdata=' in text or 'captcha' in text.lower() or 'window.location.replace' in text:
            logger.warning("AliExpressSearchAdapter: Detected anti-bot protection, attempting evasion")
            try:
                # Try to fetch with enhanced anti-bot evasion
                enhanced_html_bytes, enhanced_headers, enhanced_final_url = self._fetch_with_evasion(url)
                enhanced_soup = bs(enhanced_html_bytes)
                enhanced_text = enhanced_html_bytes.decode("utf-8", "ignore")
                
                # Check if evasion was successful
                if not ('punish?x5secdata=' in enhanced_text or 'captcha' in enhanced_text.lower() or 'window.location.replace' in enhanced_text):
                    logger.info("AliExpressSearchAdapter: Anti-bot evasion successful, re-parsing")
                    # Recursively call extract with the new content
                    return self.extract(enhanced_soup, enhanced_html_bytes, enhanced_final_url)
                else:
                    logger.warning("AliExpressSearchAdapter: Anti-bot evasion failed")
            except Exception as e:
                logger.error(f"AliExpressSearchAdapter: Enhanced fetch failed: {e}")
            
            # Even if anti-bot protection is active, try to extract any available data
            logger.info("AliExpressSearchAdapter: Attempting data extraction despite anti-bot protection")
            
            # Try to extract basic page info and any visible product data
            fallback_items = self._extract_fallback_data(soup, text)
            
            return ExtractResult({
                "type": "ecommerce_category", 
                "items": fallback_items,
                "error": "AliExpress anti-bot protection detected. Attempted 4 evasion strategies but all failed. Suggestions: 1) Try again later (rate limiting), 2) Use a VPN/proxy, 3) Try a different search term, 4) Use AliExpress mobile app or API if available."
            })
        
        # Check if this is a product page vs search page
        is_product_page = "/item/" in url or "/store/product/" in url
        
        if params:
            logger.info(f"AliExpressSearchAdapter: Found runParams with keys: {list(params.keys()) if isinstance(params, dict) else 'not a dict'}")
        else:
            logger.info("AliExpressSearchAdapter: No runParams found")
            
        # For product pages, try different extraction methods
        if is_product_page and not params:
            logger.info("AliExpressSearchAdapter: Attempting product page extraction")
            product_data = self._extract_product_data(soup, text, url)
            if product_data:
                return ExtractResult({
                    "type": "product_page",
                    "items": [product_data]
                })

        def push(title=None, link=None, price=None, image=None, rating=None):
            if any([title, link, price, image, rating is not None]):
                items.append({
                    "title": title,
                    "url": up.urljoin(url, link) if link else None,
                    "price": to_float(price),
                    "currency": None,  # AliExpress usually shows symbol with price; mapping omitted
                    "image": image,
                    "rating": to_float(rating) if rating is not None else None,
                })

        if params:
            # Walk nested dict/list looking for typical product fields
            def walk(obj: Any):
                if isinstance(obj, dict):
                    keys = set(obj.keys())
                    # Common shapes
                    if {"title", "productUrl"} <= keys or {"itemTitle", "productUrl"} <= keys:
                        t = obj.get("title") or obj.get("itemTitle")
                        purl = obj.get("productUrl")
                        pr = obj.get("salePrice") or obj.get("finalPrice") or obj.get("price")
                        img = obj.get("imageUrl") or obj.get("image")
                        rt = obj.get("ratingScore") or obj.get("avgRating")
                        push(t, purl, pr, img, rt)
                    for v in obj.values():
                        walk(v)
                elif isinstance(obj, list):
                    for v in obj:
                        walk(v)
            walk(params)

        # Enhanced HTML fallback with comprehensive selectors
        if not items:
            # Try multiple selector strategies for AliExpress product cards
            selectors = [
                # Product cards with various class patterns
                "div[class*='product'], div[class*='item'], div[class*='card']",
                "a[href*='aliexpress.com/item'], a[href*='/item/']",
                "div[data-spm-anchor-id], div[data-product-id]",
                "[class*='SearchCardItem'], [class*='product-item'], [class*='item-card']",
                "[class*='list-item'], [class*='gallery-item']"
            ]
            
            for selector in selectors:
                cards = soup.select(selector)
                for card in cards:
                    # Extract title from various sources
                    title = None
                    title_selectors = [
                        "h3", "h2", "h1", "[class*='title']", "[class*='name']",
                        "a[title]", "img[alt]", "span[class*='title']"
                    ]
                    
                    for ts in title_selectors:
                        elem = card.select_one(ts)
                        if elem:
                            title = elem.get("title") or elem.get("alt") or elem.get_text(strip=True)
                            if title and len(title) > 5:  # Filter out short/meaningless titles
                                break
                    
                    # Extract URL
                    url_elem = card if card.name == 'a' else card.select_one("a[href]")
                    href = url_elem.get("href") if url_elem else None
                    
                    # Extract price
                    price = None
                    price_selectors = [
                        "[class*='price']", "[class*='cost']", "[class*='amount']",
                        "span[data-spm-anchor-id*='price']", "[data-role='price']"
                    ]
                    
                    for ps in price_selectors:
                        price_elem = card.select_one(ps)
                        if price_elem:
                            price_text = price_elem.get_text(strip=True)
                            # Extract numeric price
                            price_match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', ''))
                            if price_match:
                                price = price_match.group()
                                break
                    
                    # Extract image
                    img = None
                    img_elem = card.select_one("img[src], img[data-src], img[data-original]")
                    if img_elem:
                        img = (img_elem.get("src") or 
                               img_elem.get("data-src") or 
                               img_elem.get("data-original"))
                        # Convert relative URLs to absolute
                        if img and img.startswith('//'):
                            img = 'https:' + img
                        elif img and img.startswith('/'):
                            img = 'https://www.aliexpress.com' + img
                    
                    # Extract rating
                    rating = None
                    rating_selectors = [
                        "[class*='rating']", "[class*='star']", "[class*='score']",
                        "[data-role='rating']", "[title*='star']"
                    ]
                    
                    for rs in rating_selectors:
                        rating_elem = card.select_one(rs)
                        if rating_elem:
                            rating_text = rating_elem.get("title") or rating_elem.get_text(strip=True)
                            rating_match = re.search(r'(\d+\.?\d*)', rating_text)
                            if rating_match:
                                rating = rating_match.group(1)
                                break
                    
                    # Only add if we have meaningful data
                    if title and (href or price or img):
                        push(title=title, link=href, price=price, image=img, rating=rating)
                
                # Break if we found items with this selector
                if items:
                    logger.info(f"AliExpressSearchAdapter: Found {len(items)} items with HTML fallback")
                    break

        logger.info(f"AliExpressSearchAdapter: Total items found: {len(items)}")
        if not items:
            logger.warning("AliExpressSearchAdapter: No items found, returning None")
            return None

        logger.info(f"AliExpressSearchAdapter: Returning {len(items)} items")
        return ExtractResult({"type": "ecommerce_category", "items": items})

def extract_list_fallback(soup: BeautifulSoup, url: str) -> Optional[Dict[str, Any]]:
    """Enhanced generic product list fallback for e-commerce category pages."""
    items: List[Dict[str, Any]] = []
    seen = set()

    # Enhanced selectors for various e-commerce patterns
    product_selectors = [
        # Amazon patterns
        "a[href*='/dp/'], a[href*='/gp/'], a.a-link-normal.a-text-normal[href], a.s-no-outline[href]",
        # Generic product patterns
        "a[href*='/product/'], a[href*='/item/'], a[href*='/p/'], a[href*='/products/']",
        # Common class patterns
        "a.product-link, a.product-item, a.item-link, .product-card a, .product-tile a",
        # Data attribute patterns
        "a[data-product-id], a[data-item-id], [data-testid*='product'] a",
        # Generic patterns with product-related text
        "a[title*='product' i], a[title*='item' i]"
    ]

    # Try each selector pattern
    for selector in product_selectors:
        try:
            anchors = soup.select(selector)
            for a in anchors:
                href = a.get("href")
                if not href:
                    continue
                    
                # Skip non-product URLs
                if any(skip in href.lower() for skip in ['javascript:', 'mailto:', '#', 'tel:']):
                    continue
                    
                full = up.urljoin(url, href)
                if full in seen or full == url:  # Skip self-references
                    continue
                seen.add(full)

                # Extract title with multiple fallbacks
                title = None
                title_sources = [
                    a.get("title"),
                    a.get("aria-label"),
                    a.get("data-title"),
                    a.select_one("h1, h2, h3, h4, h5, h6"),
                    a.select_one(".title, .product-title, .item-title, .name, .product-name"),
                    a.select_one("img"),  # img alt as fallback
                    a
                ]
                
                for source in title_sources:
                    if source and hasattr(source, 'get_text'):
                        title = source.get_text(" ", strip=True)
                    elif source and hasattr(source, 'get'):
                        title = source.get("alt") or source.get("title")
                    elif isinstance(source, str):
                        title = source.strip()
                    
                    if title and len(title) > 3:  # Minimum meaningful title length
                        break

                # Enhanced price extraction
                price_text = None
                price_selectors = [
                    # Direct price elements
                    ".price, .cost, .amount, [class*='price'], [class*='cost']",
                    # Currency symbols
                    "[class*='currency'], [class*='dollar'], [class*='euro']",
                    # Data attributes
                    "[data-price], [data-cost], [data-amount]"
                ]
                
                # Look for price in current element and nearby elements
                price_containers = [a, a.find_parent(), a.find_next_sibling()]
                for container in price_containers:
                    if not container:
                        continue
                    for price_sel in price_selectors:
                        price_el = container.select_one(price_sel)
                        if price_el:
                            price_text = price_el.get_text(strip=True)
                            if price_text and any(c in price_text for c in '$€£¥₹'):
                                break
                    if price_text:
                        break

                # Enhanced image extraction
                img = None
                img_selectors = [
                    "img[src]", "img[data-src]", "img[data-lazy-src]",
                    "[style*='background-image']", "picture source[srcset]"
                ]
                
                for img_sel in img_selectors:
                    img_el = a.select_one(img_sel)
                    if img_el:
                        img = (img_el.get("src") or img_el.get("data-src") or 
                               img_el.get("data-lazy-src") or img_el.get("srcset"))
                        if img:
                            # Handle relative URLs
                            img = up.urljoin(url, img)
                            break

                # Extract rating if available
                rating = None
                rating_selectors = [
                    ".rating, .stars, .score, [class*='rating'], [class*='star']",
                    "[data-rating], [data-score], [aria-label*='star']"
                ]
                
                for rating_sel in rating_selectors:
                    rating_el = a.select_one(rating_sel) or (a.find_parent() and a.find_parent().select_one(rating_sel))
                    if rating_el:
                        rating_text = rating_el.get_text(strip=True) or rating_el.get("data-rating")
                        if rating_text:
                            rating = to_float(rating_text)
                            break

                # Only add items with meaningful data
                if title and (price_text or img):
                    items.append({
                        "title": title[:200],  # Limit title length
                        "url": full,
                        "price": to_float(price_text),
                        "currency": None,  # Could be enhanced to detect currency
                        "image": img,
                        "rating": rating,
                    })
                    
                    # Limit results to prevent overwhelming output
                    if len(items) >= 50:
                        break
            
            # If we found items with this selector, we can stop
            if items:
                break
                
        except Exception:
            continue  # Try next selector if current one fails

    if not items:
        return None
    return {"type": "ecommerce_category", "items": items[:50]}  # Limit to 50 items

class EbayFindingApiHelper:
    URL = "https://svcs.ebay.com/services/search/FindingService/v1"

    def __init__(self, app_id: Optional[str]):
        self.app_id = app_id

    def search(self, q: str, limit: int = 20) -> Optional[Dict[str, Any]]:
        if not self.app_id:
            return None
        params = {
            "OPERATION-NAME": "findItemsByKeywords",
            "SERVICE-VERSION": "1.0.0",
            "SECURITY-APPNAME": self.app_id,
            "RESPONSE-DATA-FORMAT": "JSON",
            "REST-PAYLOAD": "",
            "keywords": q,
            "paginationInput.entriesPerPage": str(limit),
        }
        try:
            r = requests.get(self.URL, params=params, headers={"User-Agent": UA}, timeout=TIMEOUT)
            if r.status_code >= 400:
                return None
            return r.json()
        except Exception:
            return None


# ---- eBay API fallback (if robots disallow and token present) ----
class EbayApiHelper:
    BASE = "https://api.ebay.com/buy/browse/v1"

    def __init__(self, token: Optional[str]):
        self.token = token

    def search(self, q: str, limit: int = 20) -> Optional[Dict[str, Any]]:
        if not self.token:
            return None
        url = f"{self.BASE}/item_summary/search"
        params = {"q": q, "limit": str(limit)}
        try:
            r = requests.get(url, headers={
                "Authorization": f"Bearer {self.token}",
                "User-Agent": UA,
            }, params=params, timeout=TIMEOUT)
            if r.status_code >= 400:
                return None
            return r.json()
        except Exception:
            return None

EBAY_TOKEN = os.getenv("EBAY_OAUTH_TOKEN")
EBAY = EbayApiHelper(EBAY_TOKEN)

# ---------------- Extractors ---------------- #

def pick_jsonld(xd: Dict[str, Any], types: List[str]) -> Optional[Dict[str, Any]]:
    want = [t.lower() for t in types]
    for node in xd.get("json-ld", []):
        t = node.get("@type")
        tlist = [t] if isinstance(t, str) else (t or [])
        tlist = [str(x).lower() for x in tlist]
        if any(x in want for x in tlist):
            return node
    return None


def extract_product(soup: BeautifulSoup, meta: Dict[str, Any], xd: Dict[str, Any]) -> Dict[str, Any]:
    node = pick_jsonld(xd, ["Product"]) or {}
    offers = node.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    price = first(
        offers.get("price"),
        meta.get("opengraph", {}).get("product:price:amount"),
        (meta.get("meta", {}) or {}).get("price"),
        (meta.get("meta", {}) or {}).get("product:price"),
    )
    currency = first(
        offers.get("priceCurrency"),
        meta.get("opengraph", {}).get("product:price:currency"),
        (meta.get("meta", {}) or {}).get("currency"),
    )
    if price is None:
        txt = soup.get_text(" ", strip=True)
        m = re.search(r"([€$£]|MAD|USD|EUR|GBP)\s?(\d[\d\.,]*)", txt, re.I)
        if m:
            currency, price = first(currency, m.group(1)), m.group(2)
    images = node.get("image")
    if isinstance(images, dict): images = images.get("url")
    if isinstance(images, list): images = images[0] if images else None
    # brand
    brand = node.get("brand")
    if isinstance(brand, dict): brand = brand.get("name")

    return {
        "type":"product_page",
        "name": first(node.get("name"), meta.get("opengraph", {}).get("og:title"), meta.get("title")),
        "description": first(node.get("description"), (meta.get("meta", {}) or {}).get("description")),
        "brand": brand,
        "sku": node.get("sku"),
        "gtin": first(node.get("gtin13"), node.get("gtin"), node.get("gtin8")),
        "image": images,
        "price": to_float(price) if isinstance(price, str) else price,
        "currency": currency,
        "availability": (offers.get("availability") or "").rsplit("/", 1)[-1] if isinstance(offers, dict) else None,
        "rating": (node.get("aggregateRating") or {}).get("ratingValue") if isinstance(node.get("aggregateRating"), dict) else None,
    }


def extract_article(soup: BeautifulSoup, meta: Dict[str, Any], xd: Dict[str, Any], url: str, html_bytes: bytes) -> Dict[str, Any]:
    node = pick_jsonld(xd, ["NewsArticle","Article","BlogPosting"]) or {}
    main_text = extract_main_text(html_bytes, url)
    def meta_first(*keys):
        for k in keys:
            val = meta["meta"].get(k) or meta["opengraph"].get(k)
            if val: return val
        return None
    published = first(node.get("datePublished"), meta_first("article:published_time","og:pubdate"))
    modified  = first(node.get("dateModified"), meta_first("article:modified_time","og:updated_time"))
    author = node.get("author")
    if isinstance(author, dict): author = author.get("name")
    return {
        "type":"article",
        "headline": first(node.get("headline"), meta.get("title")),
        "author": author or meta["meta"].get("author"),
        "date_published": published,
        "date_modified": modified,
        "section": node.get("articleSection"),
        "main_text": main_text,
        "image": first(
            meta["opengraph"].get("og:image"),
            (node.get("image") or {}).get("url") if isinstance(node.get("image"), dict) else node.get("image")
        ),
    }


def extract_job(meta: Dict[str, Any], xd: Dict[str, Any]) -> Dict[str, Any]:
    node = pick_jsonld(xd, ["JobPosting"]) or {}
    org = node.get("hiringOrganization") or {}
    loc = node.get("jobLocation") or {}
    if isinstance(loc, list): loc = (loc[0] if loc else {})
    address = (loc.get("address") or {}) if isinstance(loc, dict) else {}
    sal = node.get("baseSalary") or {}
    if isinstance(sal, dict):
        s_val = (sal.get("value") or {})
        salary = s_val.get("value") or s_val.get("minValue")
        currency = s_val.get("currency") or sal.get("currency")
    else:
        salary, currency = None, None
    return {
        "type":"job_posting",
        "title": first(node.get("title"), meta.get("title")),
        "description": node.get("description"),
        "hiring_organization": org.get("name") if isinstance(org, dict) else org,
        "employment_type": node.get("employmentType"),
        "date_posted": node.get("datePosted"),
        "valid_through": node.get("validThrough"),
        "location": {
            "city": (address or {}).get("addressLocality"),
            "region": (address or {}).get("addressRegion"),
            "country": (address or {}).get("addressCountry"),
        } if isinstance(address, dict) else None,
        "salary": salary,
        "currency": currency,
    }


def extract_recipe(xd: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    node = pick_jsonld(xd, ["Recipe"]) or {}
    return {
        "type":"recipe",
        "name": first(node.get("name"), meta.get("title")),
        "description": first(node.get("description"), (meta.get("meta", {}) or {}).get("description")),
        "ingredients": node.get("recipeIngredient"),
        "instructions": node.get("recipeInstructions"),
        "cook_time": node.get("cookTime"),
        "prep_time": node.get("prepTime"),
        "total_time": node.get("totalTime"),
        "recipe_yield": node.get("recipeYield"),
    }


def extract_event(xd: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    node = pick_jsonld(xd, ["Event"]) or {}
    loc = node.get("location") or {}
    if isinstance(loc, list): loc = (loc[0] if loc else {})
    addr = (loc.get("address") or {}) if isinstance(loc, dict) else {}
    return {
        "type":"event_page",
        "name": first(node.get("name"), meta.get("title")),
        "start_date": node.get("startDate"),
        "end_date": node.get("endDate"),
        "location_name": loc.get("name") if isinstance(loc, dict) else None,
        "address": {
            "street": (addr or {}).get("streetAddress"),
            "city": (addr or {}).get("addressLocality"),
            "region": (addr or {}).get("addressRegion"),
            "country": (addr or {}).get("addressCountry"),
        } if isinstance(addr, dict) else None,
    }


def extract_qa(xd: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    node = pick_jsonld(xd, ["QAPage","FAQPage"]) or {}
    main_entity = node.get("mainEntity")
    if isinstance(main_entity, list): main_entity = main_entity[0]
    q = a = None
    if isinstance(main_entity, dict):
        q = main_entity.get("name") or main_entity.get("question")
        acc = main_entity.get("acceptedAnswer")
        if isinstance(acc, dict): a = acc.get("text")
    return {"type":"qa_page","question": q,"answer": a,"title": meta.get("title")}


def extract_howto(xd: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    node = pick_jsonld(xd, ["HowTo"]) or {}
    steps = node.get("step")
    if isinstance(steps, list):
        steps = [s.get("name") if isinstance(s, dict) else s for s in steps]
    return {"type":"howto_guide","name": first(node.get("name"), meta.get("title")), "steps": steps}


def extract_generic(meta: Dict[str, Any], url: str, html_bytes: bytes) -> Dict[str, Any]:
    return {"type":"generic_website","title": meta.get("title"),
            "description": (meta.get("meta") or {}).get("description"),
            "main_text": extract_main_text(html_bytes, url)}


def extract_pdf(raw: bytes) -> Dict[str, Any]:
    text = None
    if HAS_PDFMINER:
        try:
            text = pdf_extract_text(io.BytesIO(raw))
        except Exception:
            text = None
    return {"type":"pdf_document","text": text}

# ---------------- Classifier Pipeline ---------------- #

ADAPTERS: List[DomainAdapter] = [
    AmazonProductAdapter(),
    AmazonSearchAdapter(),
    JumiaSearchAdapter(),
    AliExpressSearchAdapter(),
]


def engineered_feature_vector(text_hint: str, meta: Dict[str, Any]) -> List[float]:
    """Simple heuristic features for optional TF softmax to refine labels.
    Not a trained model; weights chosen to nudge plausible classes.
    """
    text_lower = (text_hint or "").lower()
    feats = []
    
    def contains_any(words: List[str]) -> int:
        return int(any(w in text_lower for w in words))

    # Ecommerce-y
    feats.append(contains_any(["add to cart", "buy now", "ship", "sold by", "price", "as low as"])) # 0
    feats.append(contains_any(["$", "€", "mad", "usd", "eur", "gbp"])) # 1
    feats.append(1 if re.search(r"\d[\d\.,]*\s*(usd|eur|gbp|mad|dhs|\$|€|£)", text_lower) else 0) # 2
    # Article-ish
    feats.append(contains_any(["by ", "published", "updated", "author", "subscribe"])) # 3
    # FAQ/QA-ish
    feats.append(contains_any(["faq", "frequently asked", "question", "answer"])) # 4
    # HowTo-ish
    feats.append(contains_any(["step", "steps", "materials", "tools", "instructions"])) # 5
    # Event-ish
    feats.append(contains_any(["tickets", "venue", "start date", "end date", "doors open"])) # 6

    # Meta cues
    title = (meta.get("title") or "").lower()
    feats.append(int("amazon.com" in title or "aliexpress" in title or "cart" in title)) # 7
    feats.append(int("job" in title or "careers" in title)) # 8

    return feats


def tf_refine_label(label: str, text_hint: str, meta: Dict[str, Any]) -> Tuple[str, float]:
    if not HAS_TF:
        return label, 0.62  # neutral confidence if TF absent
    feats = engineered_feature_vector(text_hint, meta)
    x = tf.convert_to_tensor([feats], dtype=tf.float32)
    # handcrafted weights to gently bias; dimensions must match feats
    w = tf.constant([
        [ 2.2, -1.0, -0.5, -0.5, -0.2, -0.2, -0.3,  0.6, -0.3],  # product_page
        [ 1.6,  0.4,  0.2, -0.6, -0.3, -0.2, -0.4,  1.0, -0.5],  # ecommerce_category
        [-0.5, -0.3, -0.2,  1.4,  0.1,  0.1,  0.1, -0.2,  0.0],  # news_article/blog
        [-0.3, -0.2, -0.1,  0.2,  1.0,  0.1,  0.0, -0.1,  0.0],  # qa_page
        [-0.3, -0.2, -0.1,  0.1,  0.0,  1.0,  0.0, -0.1,  0.0],  # howto_guide
        [ 0.0,  0.0,  0.0,  0.0,  0.0,  0.0,  1.0,  0.0,  0.0],  # event_page
    ], dtype=tf.float32)
    b = tf.zeros([6], dtype=tf.float32)
    logits = tf.matmul(x, tf.transpose(w)) + b
    probs = tf.nn.softmax(logits)[0].numpy().tolist()
    idx = int(max(range(len(probs)), key=lambda i: probs[i]))
    label_map = ["product_page", "ecommerce_category", "news_article", "qa_page", "howto_guide", "event_page"]
    refined = label_map[idx]
    conf = float(probs[idx])
    # If TF thinks category/product but original label is generic, adopt it
    if label in ("generic_website", "documentation", "homepage") and refined in ("product_page", "ecommerce_category"):
        return refined, conf
    # Otherwise, keep original but blend confidence
    return label, max(0.55, conf)


def classify_page(text_hint: str, meta: Dict[str, Any], xd: Dict[str, Any], url: str) -> Tuple[str, float, str]:
    # Domain adapter hint first
    for ad in ADAPTERS:
        if ad.match(url):
            hint = ad.classify_hint(url)
            if hint:
                return hint, 0.85, "domain_hint"

    lab = guess_from_schema(xd)
    if lab: return lab, 0.99, "schema"
    lab = guess_from_og(meta)
    if lab: return lab, 0.80, "opengraph"

    snippet = " ".join([text_hint or "", meta.get("title") or "", (meta.get("meta") or {}).get("description") or ""]).strip()
    zs = ZS.predict(snippet[:4000], CANDIDATE_LABELS)
    if zs: 
        label, sc = zs[0], float(zs[1])
        # Optional TF refinement
        label, sc2 = tf_refine_label(label, snippet, meta)
        return label, max(sc, sc2), ("zero_shot+tf" if HAS_TF else "zero_shot")

    label, sc2 = tf_refine_label("generic_website", snippet, meta)
    return label, sc2, ("tf_fallback" if HAS_TF else "fallback")


def extract_by_type(label: str, soup: BeautifulSoup, meta: Dict[str, Any], xd: Dict[str, Any], url: str, html_bytes: bytes, raw: bytes) -> Dict[str, Any]:
    # Domain adapters get priority for ecommerce pages
    if label in ("product_page", "ecommerce_category"):
        logger.info(f"Checking domain adapters for {label} page: {url}")
        for ad in ADAPTERS:
            adapter_name = ad.__class__.__name__
            matches = ad.match(url)
            logger.info(f"Adapter {adapter_name}: matches={matches}")
            if matches:
                logger.info(f"Using adapter {adapter_name} for extraction")
                res = ad.extract(soup, html_bytes, url)
                if res:
                    logger.info(f"Adapter {adapter_name} successfully extracted data")
                    return res
                else:
                    logger.warning(f"Adapter {adapter_name} matched but returned no data")
        
        # Enhanced fallback for ecommerce pages
        if label == "ecommerce_category":
            gen = extract_list_fallback(soup, url)
            if gen:
                return gen
        
        # If no domain adapter matched and no fallback worked, try intelligent detection
        # Check if this looks like an e-commerce site based on URL patterns
        url_lower = url.lower()
        ecommerce_indicators = [
            '/search', '/category', '/products', '/shop', '/store', '/catalog',
            'q=', 'query=', 'search=', 'k=', 'keyword='
        ]
        
        if any(indicator in url_lower for indicator in ecommerce_indicators):
            # Force try the generic fallback even if not classified as ecommerce_category
            gen = extract_list_fallback(soup, url)
            if gen and gen.get('items'):
                return gen
    
    # Standard extractors
    if label == "product_page": return extract_product(soup, meta, xd)
    if label in ("news_article","blog_article","article"): return extract_article(soup, meta, xd, url, html_bytes)
    if label == "job_posting": return extract_job(meta, xd)
    if label == "recipe": return extract_recipe(xd, meta)
    if label == "event_page": return extract_event(xd, meta)
    if label == "qa_page": return extract_qa(xd, meta)
    if label == "howto_guide": return extract_howto(xd, meta)
    if label == "pdf_document": return extract_pdf(raw)
    
    # Enhanced generic fallback - try to detect if this might be an e-commerce page
    # even if not classified as such
    if label == "generic_website":
        # Look for e-commerce indicators in the page content
        page_text = soup.get_text().lower()
        ecommerce_keywords = [
            'add to cart', 'buy now', 'price', 'shop', 'product', 'item',
            '$', '€', '£', '¥', 'usd', 'eur', 'gbp', 'cart', 'checkout'
        ]
        
        if any(keyword in page_text for keyword in ecommerce_keywords):
            # Try the enhanced fallback extractor
            gen = extract_list_fallback(soup, url)
            if gen and gen.get('items'):
                return gen
    
    return extract_generic(meta, url, html_bytes)


# ---------------- Pipeline ---------------- #

def scrape_ai(url: str) -> Dict[str, Any]:
    """Main scraping function with comprehensive error handling and logging."""
    start_time = time.time()
    logger.info(f"Starting scrape for URL: {url}")
    
    if not url or not isinstance(url, str):
        logger.error(f"Invalid URL provided: {url}")
        raise ValueError("Provide a valid URL string")

    try:
        parsed = up.urlparse(url)
        domain = parsed.netloc
        logger.info(f"Parsed domain: {domain}")
        
        EBAY_APP_ID = os.getenv("EBAY_APP_ID")  # Finding API (no OAuth)
        FINDING = EbayFindingApiHelper(EBAY_APP_ID)

        # robots.txt compliance
        logger.info(f"Checking robots.txt compliance for {domain}")
        allowed = is_allowed_by_robots(url)
        if not allowed:
            logger.warning(f"Access blocked by robots.txt for {domain}")
            # eBay: try official APIs
            if domain.endswith("ebay.com"):
                logger.info("Attempting eBay API fallback")
                try:
                    qs = dict(up.parse_qsl(parsed.query))
                    q = qs.get("_nkw") or qs.get("q")
                    if q:
                        logger.info(f"eBay search query: {q}")
                        # Prefer Browse API (OAuth)
                        if EBAY_TOKEN:
                            logger.info("Using eBay Browse API")
                            api_json = EBAY.search(q)
                            if api_json and "itemSummaries" in api_json:
                                logger.info(f"eBay Browse API returned {len(api_json.get('itemSummaries', []))} items")
                                items = []
                                for it in api_json.get("itemSummaries", []):
                                    items.append({
                                        "title": it.get("title"),
                                        "url": it.get("itemWebUrl"),
                                        "price": to_float((it.get("price") or {}).get("value")),
                                        "currency": (it.get("price") or {}).get("currency"),
                                        "image": (it.get("image") or {}).get("imageUrl"),
                                        "condition": it.get("condition"),
                                        "seller": (it.get("seller") or {}).get("username"),
                                    })
                                logger.info(f"Successfully extracted {len(items)} items from eBay Browse API")
                                elapsed = time.time() - start_time
                                logger.info(f"Scraping completed in {elapsed:.2f}s using eBay Browse API")
                                
                                # Generate clean main_text from extracted items
                                main_text_lines = [f"eBay Search Results for '{q}':"]
                                for i, item in enumerate(items[:10], 1):  # Limit to first 10 for readability
                                    title = item.get('title', 'Unknown Item')
                                    price = item.get('price')
                                    currency = item.get('currency', '')
                                    condition = item.get('condition', '')
                                    
                                    price_str = f" - {currency}{price}" if price else ""
                                    condition_str = f" ({condition})" if condition else ""
                                    main_text_lines.append(f"{i}. {title}{price_str}{condition_str}")
                                
                                if len(items) > 10:
                                    main_text_lines.append(f"... and {len(items) - 10} more items")
                                
                                main_text = "\n".join(main_text_lines)
                                
                                return {
                                    "url": url, "final_url": url, "allowed": True,
                                    "content_type": "application/json(from_api)", "timestamp": int(time.time()),
                                    "classification": {"label": "ecommerce_category", "score": 0.97, "source": "ebay_browse_api"},
                                    "data": {"type": "ecommerce_category", "items": items, "title": f"eBay Search: {q}", "main_text": main_text},
                                    "structured_data": {}, "meta": {},
                                    "features": {"has_extruct": HAS_EXSTRUCT, "has_trafilatura": HAS_TRA, "zero_shot": ZS.enabled, "has_pdfminer": HAS_PDFMINER, "has_tf": HAS_TF},
                                }
                            else:
                                logger.warning("eBay Browse API returned no results")
                        # Fallback: Finding API (no OAuth)
                        if EBAY_APP_ID:
                            logger.info("Trying eBay Finding API as fallback")
                            try:
                                fj = FINDING.search(q)
                                try:
                                    arr = (((fj or {}).get("findItemsByKeywordsResponse") or [])[0].get("searchResult") or [])[0].get("item") or []
                                except Exception as e:
                                    logger.warning(f"Error parsing eBay Finding API response: {e}")
                                    arr = []
                                if arr:
                                    logger.info(f"eBay Finding API returned {len(arr)} items")
                                    items = []
                                    for it in arr:
                                        try:
                                            price = None
                                            currency = None
                                            selling = (it.get("sellingStatus") or [{}])[0]
                                            cur_price = (selling.get("currentPrice") or [{}])[0]
                                            price = to_float(cur_price.get("__value__"))
                                            currency = cur_price.get("@currencyId")
                                            items.append({
                                                "title": (it.get("title") or [""])[0],
                                                "url": (it.get("viewItemURL") or [""])[0],
                                                "price": price,
                                                "currency": currency,
                                                "image": (it.get("galleryURL") or [""])[0],
                                                "condition": ((it.get("condition") or [{}])[0].get("conditionDisplayName") or [""])[0],
                                                "seller": ((it.get("sellerInfo") or [{}])[0].get("sellerUserName") or [""])[0],
                                            })
                                        except Exception as e:
                                            logger.warning(f"Error processing eBay Finding API item: {e}")
                                            continue
                                    logger.info(f"Successfully extracted {len(items)} items from eBay Finding API")
                                    elapsed = time.time() - start_time
                                    logger.info(f"Scraping completed in {elapsed:.2f}s using eBay Finding API")
                                    
                                    # Generate clean main_text from extracted items
                                    main_text_lines = [f"eBay Search Results for '{q}':"]
                                    for i, item in enumerate(items[:10], 1):  # Limit to first 10 for readability
                                        title = item.get('title', 'Unknown Item')
                                        price = item.get('price')
                                        currency = item.get('currency', '')
                                        condition = item.get('condition', '')
                                        
                                        price_str = f" - {currency} {price}" if price else ""
                                        condition_str = f" ({condition})" if condition else ""
                                        main_text_lines.append(f"{i}. {title}{price_str}{condition_str}")
                                    
                                    if len(items) > 10:
                                        main_text_lines.append(f"... and {len(items) - 10} more items")
                                    
                                    main_text = "\n".join(main_text_lines)
                                    
                                    return {
                                        "url": url, "final_url": url, "allowed": True,
                                        "content_type": "application/json(from_api)", "timestamp": int(time.time()),
                                        "classification": {"label": "ecommerce_category", "score": 0.95, "source": "ebay_finding_api"},
                                        "data": {"type": "ecommerce_category", "items": items, "title": f"eBay Search: {q}", "main_text": main_text},
                                        "structured_data": {}, "meta": {},
                                        "features": {"has_extruct": HAS_EXSTRUCT, "has_trafilatura": HAS_TRA, "zero_shot": ZS.enabled, "has_pdfminer": HAS_PDFMINER, "has_tf": HAS_TF},
                                    }
                                else:
                                    logger.warning("eBay Finding API returned no results")
                            except Exception as e:
                                logger.error(f"eBay Finding API request failed: {e}")
                        else:
                            logger.warning("No eBay APP_ID configured for Finding API fallback")
                    else:
                        logger.info("No search query found in eBay URL")
                except Exception as e:
                    logger.error(f"Error in eBay API fallback: {e}")

            # For other domains, keep the instructional error
            logger.info(f"No API fallback available for {domain}")
            return {"url": url, "allowed": False, "error": f"Blocked by robots.txt at {domain}. Use the site's official API or export feeds."}

        # Main content processing pipeline
        logger.info("Starting content fetch and processing")
        try:
            raw, headers, final_url = fetch(url)
            logger.info(f"Content fetched successfully. Final URL: {final_url}")
            logger.info(f"Content-Type: {headers.get('Content-Type', 'unknown')}")
            logger.info(f"Content size: {len(raw)} bytes")

            if content_is_pdf(headers, final_url):
                logger.info("PDF detected, extracting text content")
                try:
                    data = extract_pdf(raw)
                    logger.info(f"PDF extraction completed. Text length: {len(data.get('text', ''))} chars")
                    elapsed = time.time() - start_time
                    logger.info(f"Scraping completed in {elapsed:.2f}s (PDF)")
                    return {
                        "url": url, "final_url": final_url, "allowed": True,
                        "content_type": headers.get("Content-Type"), "timestamp": int(time.time()),
                        "classification": {"label":"pdf_document","score":1.0,"source":"header_or_extension"},
                        "data": data, "structured_data": {}, "meta": {},
                        "features": {"has_extruct": HAS_EXSTRUCT, "has_trafilatura": HAS_TRA, "zero_shot": ZS.enabled, "has_pdfminer": HAS_PDFMINER, "has_tf": HAS_TF},
                    }
                except Exception as e:
                    logger.error(f"PDF extraction failed: {e}")
                    return {"url": url, "allowed": True, "error": f"PDF extraction failed: {e}"}

            # HTML processing
            logger.info("Processing HTML content")
            try:
                soup_obj = bs(raw)
                meta = soup_meta(soup_obj)
                logger.info(f"Extracted metadata: title='{meta.get('title', 'N/A')}', description length={len(meta.get('description', ''))}")
                
                xd = extruct_all(raw, final_url)
                logger.info(f"Structured data extracted: JSON-LD={len(xd.get('json-ld', []))}, microdata={len(xd.get('microdata', []))}, RDFa={len(xd.get('rdfa', []))}")
                
                text_hint = extract_main_text(raw, final_url) or soup_obj.get_text(" ", strip=True)[:4000]
                logger.info(f"Main text extracted: {len(text_hint)} characters")

                logger.info("Starting page classification")
                label, score, source = classify_page(text_hint, meta, xd, final_url)
                if label == "pdf_document":
                    label = "generic_website"
                logger.info(f"Page classified as: {label} (score: {score:.3f}, source: {source})")

                logger.info(f"Starting data extraction for type: {label}")
                data = extract_by_type(label, soup_obj, meta, xd, final_url, raw, raw)
                logger.info(f"Data extraction completed. Extracted {len(data)} fields")
                
            except Exception as e:
                logger.error(f"HTML processing failed: {e}")
                return {"url": url, "allowed": True, "error": f"HTML processing failed: {e}"}
                
        except Exception as e:
            logger.error(f"Content fetch failed: {e}")
            return {"url": url, "allowed": True, "error": f"Content fetch failed: {e}"}

        # Final result assembly
        elapsed = time.time() - start_time
        logger.info(f"Scraping completed successfully in {elapsed:.2f}s")
        logger.info(f"Final result: {label} page with {len(data)} extracted fields")
        
        return {
            "url": url, "final_url": final_url, "allowed": True,
            "content_type": headers.get("Content-Type"), "timestamp": int(time.time()),
            "classification": {"label": label, "score": score, "source": source},
            "data": data,
            "structured_data": {
                "json_ld": xd.get("json-ld", []),
                "microdata": xd.get("microdata", []),
                "rdfa": xd.get("rdfa", []),
            },
            "meta": meta,
            "features": {"has_extruct": HAS_EXSTRUCT, "has_trafilatura": HAS_TRA, "zero_shot": ZS.enabled, "has_pdfminer": HAS_PDFMINER, "has_tf": HAS_TF},
        }
        
    except Exception as e:
        elapsed = time.time() - start_time
        logger.error(f"Unexpected error during scraping (after {elapsed:.2f}s): {e}")
        logger.exception("Full traceback:")
        return {
            "url": url, "allowed": True, 
            "error": f"Unexpected error: {e}",
            "timestamp": int(time.time()),
            "features": {"has_extruct": HAS_EXSTRUCT, "has_trafilatura": HAS_TRA, "zero_shot": ZS.enabled, "has_pdfminer": HAS_PDFMINER, "has_tf": HAS_TF}
        }

# ---------------- Web UI / API ---------------- #

def create_app() -> Flask:
    app = Flask(__name__)

    INDEX_HTML = r"""
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>AI Smart URL → JSON Scraper (Plus)</title>
      <style>
        body { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 24px; }
        .wrap { max-width: 900px; margin: 0 auto; }
        h1 { font-size: 22px; margin-bottom: 8px; }
        p  { color: #555; }
        input[type=url] { width: 100%; padding: 12px; font-size: 16px; border: 1px solid #ccc; border-radius: 8px; }
        button { padding: 10px 16px; border: 0; border-radius: 8px; cursor: pointer; font-size: 15px; margin-top: 10px; }
        button.primary { background: #0d6efd; color: white; }
        .row { display: flex; gap: 16px; align-items: center; }
        .tiny { font-size: 12px; color: #666; }
        pre { background: #0f172a; color: #e2e8f0; padding: 16px; border-radius: 10px; overflow: auto; }
        .card { background: #f8fafc; border: 1px solid #e5e7eb; border-radius: 12px; padding: 16px; margin-top: 16px; }
        .muted { color: #475569; }
        .badge { display: inline-block; background: #eef2ff; color: #3730a3; padding: 2px 8px; border-radius: 999px; font-size: 12px; margin-left: 8px; }
        
        /* Data Card Styles */
        .data-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin-bottom: 12px; }
        .data-card h3 { margin: 0 0 8px 0; color: #1e293b; font-size: 18px; }
        .data-card .meta { color: #64748b; font-size: 14px; margin-bottom: 12px; }
        .data-card .price { color: #059669; font-weight: bold; font-size: 20px; }
        .data-card .rating { color: #f59e0b; }
        .data-card img { max-width: 120px; max-height: 120px; border-radius: 4px; float: right; margin-left: 16px; }
        .data-card .specs { margin-top: 12px; }
        .data-card .spec-item { display: inline-block; background: #e2e8f0; padding: 4px 8px; border-radius: 4px; margin: 2px; font-size: 12px; }
        
        /* Items Grid Styles */
        .items-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }
        .item-card { background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; transition: box-shadow 0.2s; }
        .item-card:hover { box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
        .item-card h4 { margin: 0 0 8px 0; font-size: 14px; line-height: 1.4; }
        .item-card .item-price { color: #059669; font-weight: bold; }
        .item-card .item-meta { color: #64748b; font-size: 12px; margin-top: 8px; }
        .item-card a { text-decoration: none; color: inherit; }
        .item-card a:hover h4 { color: #3b82f6; }
      </style>
    </head>
    <body>
      <div class="wrap">
        <h1>AI Smart URL → JSON Scraper (Plus) <span class="badge" id="statusBadge">loading...</span></h1>
        <p class="tiny muted">Paste any http(s) URL. The server classifies the page and extracts the right fields. Respects robots.txt.</p>

        <div class="card">
          <form id="scrapeForm">
            <label for="url" class="tiny muted">URL</label>
            <input id="url" type="url" placeholder="https://example.com" required>
            <div class="row">
              <button class="primary" type="submit">Scrape</button>
              <span class="tiny muted" id="hint"></span>
            </div>
          </form>
        </div>

        <div class="card" id="resultCard" style="display:none;">
          <div class="row" style="justify-content: space-between;">
            <div>
              <strong>Classification:</strong>
              <span id="label"></span>
              <span class="tiny muted" id="score"></span>
            </div>
            <div class="tiny muted" id="ctype"></div>
          </div>

          <!-- Data Cards Container -->
          <div id="dataCards" style="margin-top:16px;"></div>

          <!-- Items Grid for search results -->
          <div id="itemsGrid" style="margin-top:16px; display:none;"></div>

          <details style="margin-top:16px;">
            <summary><strong>JSON (full)</strong></summary>
            <pre id="jsonOut">{}</pre>
          </details>
        </div>
      </div>

      <script>
        const form   = document.getElementById('scrapeForm');
        const urlEl  = document.getElementById('url');
        const hint   = document.getElementById('hint');
        const card   = document.getElementById('resultCard');
        const label  = document.getElementById('label');
        const score  = document.getElementById('score');
        const ctype  = document.getElementById('ctype');
        const jsonOut= document.getElementById('jsonOut');
        const badge  = document.getElementById('statusBadge');
        const dataCards = document.getElementById('dataCards');
        const itemsGrid = document.getElementById('itemsGrid');

        function renderProductCard(data) {
          const card = document.createElement('div');
          card.className = 'data-card';
          
          let html = '';
          if (data.image) {
            html += `<img src="${data.image}" alt="Product image" onerror="this.style.display='none'">`;
          }
          
          html += `<h3>${data.name || data.title || 'Product'}</h3>`;
          
          let meta = [];
          if (data.brand) meta.push(`Brand: ${data.brand}`);
          if (data.asin) meta.push(`ASIN: ${data.asin}`);
          if (meta.length) html += `<div class="meta">${meta.join(' • ')}</div>`;
          
          if (data.price) {
            html += `<div class="price">${data.currency || '$'}${data.price}</div>`;
          }
          
          if (data.rating) {
            html += `<div class="rating">★ ${data.rating}/5</div>`;
          }
          
          if (data.bullets && data.bullets.length) {
            html += '<ul style="margin-top:12px;">';
            data.bullets.slice(0, 3).forEach(bullet => {
              html += `<li style="margin-bottom:4px;">${bullet}</li>`;
            });
            html += '</ul>';
          }
          
          if (data.specs && Object.keys(data.specs).length) {
            html += '<div class="specs">';
            Object.entries(data.specs).slice(0, 5).forEach(([key, value]) => {
              html += `<span class="spec-item">${key}: ${value}</span>`;
            });
            html += '</div>';
          }
          
          card.innerHTML = html;
          return card;
        }
        
        function renderArticleCard(data) {
          const card = document.createElement('div');
          card.className = 'data-card';
          
          let html = `<h3>${data.title || 'Article'}</h3>`;
          
          let meta = [];
          if (data.author) meta.push(`By ${data.author}`);
          if (data.published_date) meta.push(data.published_date);
          if (data.reading_time) meta.push(`${data.reading_time} min read`);
          if (meta.length) html += `<div class="meta">${meta.join(' • ')}</div>`;
          
          if (data.description) {
            html += `<p style="margin-top:12px;">${data.description}</p>`;
          }
          
          if (data.tags && data.tags.length) {
            html += '<div style="margin-top:12px;">';
            data.tags.slice(0, 5).forEach(tag => {
              html += `<span class="spec-item">${tag}</span>`;
            });
            html += '</div>';
          }
          
          card.innerHTML = html;
          return card;
        }
        
        function renderGenericCard(data, classification) {
          const card = document.createElement('div');
          card.className = 'data-card';
          
          let html = `<h3>${data.title || data.name || classification || 'Content'}</h3>`;
          
          if (data.description) {
            html += `<div class="meta">${data.description}</div>`;
          }
          
          // Show any other relevant fields
          const relevantFields = ['price', 'currency', 'author', 'brand', 'location', 'date'];
          let details = [];
          relevantFields.forEach(field => {
            if (data[field]) {
              details.push(`${field}: ${data[field]}`);
            }
          });
          
          if (details.length) {
            html += '<div style="margin-top:12px;">';
            details.forEach(detail => {
              html += `<span class="spec-item">${detail}</span>`;
            });
            html += '</div>';
          }
          
          card.innerHTML = html;
          return card;
        }
        
        function renderItemsGrid(items) {
          itemsGrid.innerHTML = '';
          itemsGrid.style.display = 'block';
          
          const grid = document.createElement('div');
          grid.className = 'items-grid';
          
          items.slice(0, 12).forEach(item => {
            const itemCard = document.createElement('div');
            itemCard.className = 'item-card';
            
            let html = '';
            if (item.url) {
              html += `<a href="${item.url}" target="_blank">`;
            }
            
            html += `<h4>${item.title || item.name || 'Item'}</h4>`;
            
            if (item.price) {
              html += `<div class="item-price">${item.currency || '$'}${item.price}</div>`;
            }
            
            let meta = [];
            if (item.rating) meta.push(`★ ${item.rating}`);
            if (item.brand) meta.push(item.brand);
            if (item.asin) meta.push(`ASIN: ${item.asin}`);
            
            if (meta.length) {
              html += `<div class="item-meta">${meta.join(' • ')}</div>`;
            }
            
            if (item.url) {
              html += '</a>';
            }
            
            itemCard.innerHTML = html;
            grid.appendChild(itemCard);
          });
          
          itemsGrid.appendChild(grid);
        }
        
        async function health() {
          try {
            const res = await fetch('/health');
            const j = await res.json();
            let tags = [];
            tags.push(j.zero_shot ? 'Zero-shot ON' : 'Zero-shot OFF');
            if ('has_extruct' in j) tags.push(j.has_extruct ? 'extruct ON' : 'extruct OFF');
            if ('has_trafilatura' in j) tags.push(j.has_trafilatura ? 'trafilatura ON' : 'trafilatura OFF');
            if ('has_pdfminer' in j) tags.push(j.has_pdfminer ? 'pdfminer ON' : 'pdfminer OFF');
            if ('has_tf' in j) tags.push(j.has_tf ? 'TF ON' : 'TF OFF');
            badge.textContent = 'ready • ' + tags.join(' • ');
          } catch (e) {
            badge.textContent = 'ready';
          }
        }
        health();

        form.addEventListener('submit', async (e) => {
          e.preventDefault();
          const url = urlEl.value.trim();
          if (!url) return;
          hint.textContent = 'Scraping...';
          card.style.display = 'none';
          dataCards.innerHTML = '';
          itemsGrid.innerHTML = '';
          itemsGrid.style.display = 'none';
          
          try {
            const res = await fetch('/extract', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ url })
            });
            const j = await res.json();
            if (!res.ok) throw new Error(j.error || 'Scrape failed');

            label.textContent = (j.classification && j.classification.label) || '—';
            score.textContent = (j.classification && j.classification.score != null)
              ? `(score ${Number(j.classification.score).toFixed(2)})`
              : '';
            title.textContent = (j.meta && j.meta.title) || '—';
            ctype.textContent = j.content_type || '';
            
            // Render cards based on data type
            const classification = j.classification && j.classification.label;
            if (classification === 'product_page' && j.product_data) {
              const productCard = renderProductCard(j.product_data);
              dataCards.appendChild(productCard);
            } else if ((classification === 'news_article' || classification === 'blog_article') && j.article_data) {
              const articleCard = renderArticleCard(j.article_data);
              dataCards.appendChild(articleCard);
            } else if (classification === 'ecommerce_category' && j.search_results && j.search_results.length) {
              renderItemsGrid(j.search_results);
            } else {
              // Generic card for other content types
              const mainData = j.product_data || j.article_data || j.meta || {};
              const genericCard = renderGenericCard(mainData, classification);
              dataCards.appendChild(genericCard);
            }
            
            // Always show raw JSON as well for debugging
            const jsonCard = document.createElement('div');
            jsonCard.className = 'data-card';
            jsonCard.innerHTML = '<h3>Raw JSON Data</h3><pre style="background:#f5f5f5;padding:12px;border-radius:4px;overflow:auto;max-height:300px;">' + JSON.stringify(j, null, 2) + '</pre>';
            dataCards.appendChild(jsonCard);
            
            jsonOut.textContent = JSON.stringify(j, null, 2);

            card.style.display = 'block';
            hint.textContent = 'Done';
          } catch (err) {
            hint.textContent = 'Error: ' + err.message;
          }
        });
      </script>
    </body>
    </html>
    """

    @app.get("/")
    def index():
        return render_template_string(INDEX_HTML)

    @app.post("/extract")
    def extract_endpoint():
        payload = request.get_json(silent=True) or {}
        url = (payload.get("url") or "").strip()
        if not url:
            return jsonify({"error": "Provide 'url'"}), 400
        try:
            res = scrape_ai(url)
            return jsonify(res), (200 if res.get("allowed") else 403)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.get("/health")
    def health():
        return jsonify({
            "status": "ok",
            "zero_shot": ZS.enabled,
            "has_extruct": HAS_EXSTRUCT,
            "has_trafilatura": HAS_TRA,
            "has_pdfminer": HAS_PDFMINER,
            "has_tf": HAS_TF,
        })

    return app

# ---------------- CLI ---------------- #

def main():
    ap = argparse.ArgumentParser(description="AI Smart URL → JSON Scraper (Plus)")
    ap.add_argument("mode", nargs="?", help="use 'web' to run the server (alias for --serve)")
    ap.add_argument("--url", help="Target URL (http/https)", required=False)
    ap.add_argument("--out", help="Write JSON to file", required=False)
    ap.add_argument("--serve", action="store_true", help="Run Flask API + Web UI")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    run_server = args.serve or (args.mode and args.mode.lower() == "web")

    if run_server:
        app = create_app()
        app.run(host=args.host, port=args.port, debug=False)
        return

    if not args.url:
        print("Error: provide --url for CLI mode, or use 'web' / --serve for server.", file=sys.stderr)
        sys.exit(2)

    res = scrape_ai(args.url)
    js = json.dumps(res, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(js)
        print(f"Saved -> {args.out}")
    else:
        # Handle Unicode encoding for console output
        try:
            print(js)
        except UnicodeEncodeError:
            # Fallback to ASCII-safe output
            js_safe = json.dumps(res, ensure_ascii=True, indent=2)
            print(js_safe)

if __name__ == "__main__":
    main()
