# -*- coding: utf-8 -*-
import logging
import re
import time
import random
import base64
import json
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

_logger = logging.getLogger(__name__)

# ---------- User-Agents & Headers ----------
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Generic headers (safe default)
HEADERS = {
    "User-Agent": UA,
    "Accept-Language": "en-US,en;q=0.8",
}

# Friendlier headers for Jumia product detail
HEADERS_JUMIA = {
    "User-Agent": UA,
    "Accept-Language": "fr-MA,fr;q=0.9,en;q=0.8",
    "Referer": "https://www.jumia.ma/",
}

def _session_with_retries():
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


# ---------- Small helpers ----------
# --- ADD: put near your other imports/helpers ---
from datetime import datetime

def _parse_date_guess(s: str) -> str | None:
    """Accept '24-06-2025' or '24/06/2025' and return '2025-06-24 00:00:00'."""
    if not s:
        return None
    m = re.search(r'(\d{2})[\/\-](\d{2})[\/\-](\d{4})', s)
    if not m:
        return None
    d, mth, y = m.groups()
    try:
        dt = datetime(int(y), int(mth), int(d))
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except Exception:
        return f"{y}-{mth}-{d} 00:00:00"  # last resort

def _extract_rating_from_stars(stars_node) -> float | None:
    """Try 'x out of 5' then width%/20."""
    if not stars_node:
        return None
    txt = stars_node.get_text(" ", strip=True)
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*out of\s*5', txt, flags=re.I)
    if m:
        try:
            return float(m.group(1).replace(',', '.'))
        except Exception:
            pass
    ind = stars_node.select_one(".in")
    if ind and ind.has_attr("style"):
        m = re.search(r'width\s*:\s*([\d.]+)\s*%', ind["style"])
        if m:
            try:
                return round(float(m.group(1)) / 20.0, 2)
            except Exception:
                return None
    return None

def _parse_jumia_reviews_html(html: str) -> list[dict]:
    """Parse the 'Commentaires' section when JSON-LD has no per-review data."""
    out = []
    soup = BeautifulSoup(html, "lxml")

    # Try to locate the column that contains "Commentaires"
    cmnt_parent = None
    for h2 in soup.find_all("h2"):
        t = (h2.get_text(" ", strip=True) or "").lower()
        if "comment" in t:  # matches "Commentaires", "Commentaires (x)"
            cmnt_parent = h2.parent
            break

    articles = []
    if cmnt_parent:
        articles = cmnt_parent.find_all("article")
    if not articles:
        # Fallback: any article that has a .stars block (typical of Jumia reviews)
        articles = [a for a in soup.find_all("article") if a.select_one(".stars")]

    for a in articles:
        stars = a.select_one(".stars")
        rating = _extract_rating_from_stars(stars)

        # title + body
        title_el = a.find("h3") or a.find("h4")
        title = title_el.get_text(strip=True) if title_el else None
        # first <p> inside the article is typically the review body
        body_el = a.find("p")
        body = body_el.get_text(" ", strip=True) if body_el else None

        # date + author (often in the same line: "24-06-2025 par Tawaf")
        date_published, author = None, None
        date_text = a.find(string=re.compile(r'\d{2}[\/\-]\d{2}[\/\-]\d{4}'))
        if date_text:
            date_published = _parse_date_guess(str(date_text))
            # the container usually has "par <name>"
            container = date_text.parent if hasattr(date_text, "parent") else None
            line = ""
            if container:
                line = container.get_text(" ", strip=True)
            else:
                # fallback to the whole article text
                line = a.get_text(" ", strip=True)
            m = re.search(r'\bpar\s+(.+)$', line, flags=re.I)
            if m:
                # stop before "Achat vérifié" if present
                author = m.group(1).strip()
                author = re.sub(r'\bAchat vérifié\b.*', '', author, flags=re.I).strip()

        # verified?
        verified = bool(a.find(string=re.compile(r"Achat\s+v[ée]rifi[ée]", re.I))) or bool(
            a.select_one("use[xlink\\:href*='check-verified']")
        )

        if rating is None and not (title or body):
            # probably not a real review card
            continue

        out.append({
            "source_review_id": f"jumia_html_{hash((title or '') + (body or '') + (author or '') + (date_published or ''))}",
            "author": author,
            "title": title,
            "body": body,
            "rating": rating,
            "date_published": date_published,  # ISO string if we parsed it
            "verified": verified,
            "helpful_count": None,
        })
    return out

def _clean_number_text(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"[^\d,.\-]", "", s)
    return s.replace(",", "")

def _to_float(text):
    if not text:
        return None
    try:
        s = _clean_number_text(text)
        return float(s) if s not in ("", "-", ".", "-.") else None
    except Exception:
        return None

def _to_int(text):
    if not text:
        return None
    m = re.search(r"\d+", text)
    return int(m.group(0)) if m else None

def compute_winner_score(price, discount_pct, rating, reviews):
    d = max(0.0, min(60.0, (discount_pct or 0.0))) / 60.0
    r = max(0.0, min(5.0, (rating or 0.0))) / 5.0
    rc = min(1.0, (reviews or 0) / 1000.0)
    p = 1.0 - min(1.0, (price or 0.0) / 2000.0)
    return round(100 * (0.35 * d + 0.25 * r + 0.25 * rc + 0.15 * p), 2)


# ---------- Jumia LISTING ----------
def _parse_rating_and_reviews(card):
    rating = None
    reviews = None

    rev_div = card.select_one(".rev")
    stars = card.select_one(".rev .stars._s") or card.select_one(".stars._s")

    if stars and stars.has_attr("aria-label"):
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*out of\s*5", stars["aria-label"], flags=re.I)
        if m:
            rating = float(m.group(1).replace(",", "."))

    if rating is None and stars:
        txt = stars.get_text(" ", strip=True)
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*out of\s*5", txt, flags=re.I)
        if m:
            rating = float(m.group(1).replace(",", "."))

    if rating is None and stars:
        ind = stars.select_one(".in")
        if ind and ind.has_attr("style"):
            m = re.search(r"width\s*:\s*([\d.]+)\s*%", ind["style"])
            if m:
                rating = round(float(m.group(1)) / 20.0, 2)

    if rev_div:
        txt_all = rev_div.get_text(" ", strip=True)
        m = re.search(r"\((\d+)\)", txt_all)
        if m:
            reviews = int(m.group(1))

    return rating, reviews

def _parse_image(card, base_url):
    img = card.select_one("img")
    if not img:
        return None
    src = img.get("data-src") or img.get("data-srcset") or img.get("src")
    if not src:
        return None
    src = src.split()[0]
    return urljoin(base_url, src)

def _parse_jumia_listing(html, base_url):
    soup = BeautifulSoup(html, "lxml")
    cards = soup.select("article.prd._fb.col.c-prd")
    items = []

    for c in cards:
        a = c.select_one("a.core")
        if not a:
            continue
        url = urljoin(base_url, a.get("href"))

        title_el = c.select_one("h3.name")
        title = title_el.get_text(strip=True) if title_el else None

        price_el = c.select_one(".prc")
        price = _to_float(price_el.get_text()) if price_el else None

        old_el = c.select_one(".old")
        old_price = _to_float(old_el.get_text()) if old_el else None

        discount_pct = 0.0
        if price and old_price and old_price > price:
            discount_pct = round(100.0 * (old_price - price) / old_price, 2)

        rating, reviews = _parse_rating_and_reviews(c)
        image = _parse_image(c, base_url)
        brand_el = c.select_one(".brand")
        brand = brand_el.get_text(strip=True) if brand_el else None

        items.append({
            "title": title,
            "url": url,
            "price": price,
            "old_price": old_price,
            "discount_pct": discount_pct,
            "rating": rating,
            "reviews": reviews,
            "brand": brand,
            "image": image,
        })

    next_url = None
    nxt = (
        soup.select_one('a[rel="next"]')
        or soup.select_one('a[aria-label="Next"]')
        or soup.select_one('a[aria-label="Next Page"]')
        or soup.select_one('a[aria-label="Suivant"]')
        or soup.select_one('a[aria-label="Page suivante"]')
    )
    if nxt and nxt.get("href"):
        next_url = urljoin(base_url, nxt["href"])

    return items, next_url

def scrape_jumia_listing(start_url, max_pages=5, delay=(2, 5)):
    sess = _session_with_retries()
    url = start_url
    all_items = []
    page = 0

    while url and page < max_pages:
        page += 1
        _logger.info("Jumia scrape page %s: %s", page, url)
        r = sess.get(url, timeout=25)
        r.raise_for_status()
        items, next_url = _parse_jumia_listing(r.text, url)
        all_items.extend(items)
        url = next_url
        time.sleep(random.uniform(*delay))

    seen = set()
    uniq = []
    for it in all_items:
        if it["url"] in seen:
            continue
        seen.add(it["url"])
        uniq.append(it)
    return uniq


# ---------- eBay LISTING ----------
def _parse_ebay_listing(html, base_url):
    soup = BeautifulSoup(html, "lxml")
    cards = soup.select("li.s-item")
    items = []

    for c in cards:
        a = c.select_one("a.s-item__link")
        if not a or not a.get("href"):
            continue
        url = urljoin(base_url, a["href"])
        title_el = c.select_one("h3.s-item__title")
        title = title_el.get_text(strip=True) if title_el else None

        price_el = c.select_one(".s-item__price")
        price_txt = price_el.get_text() if price_el else None
        price = None
        if price_txt:
            m = re.search(r"([\d\.,]+)", price_txt)
            price = _to_float(m.group(1)) if m else _to_float(price_txt)

        old_el = c.select_one(".s-item__original-price")
        old_price = _to_float(old_el.get_text()) if old_el else None

        discount_pct = 0.0
        if price and old_price and old_price > price:
            discount_pct = round(100.0 * (old_price - price) / old_price, 2)

        rating = None
        sr = c.select_one(".x-star-rating span.clipped")
        if sr:
            m = re.search(r"(\d+(?:[.,]\d+)?)", sr.get_text(" ", strip=True))
            if m:
                rating = float(m.group(1).replace(",", "."))

        reviews = None
        rc = c.select_one(".s-item__reviews-count span")
        if rc:
            m = re.search(r"(\d[\d,\.]*)", rc.get_text())
            if m:
                reviews = int(re.sub(r"[^\d]", "", m.group(1)))

        image = None
        img = c.select_one("img.s-item__image-img")
        if img:
            image = img.get("src") or img.get("data-src")
            if image:
                image = urljoin(base_url, image)

        items.append({
            "title": title,
            "url": url,
            "price": price,
            "old_price": old_price,
            "discount_pct": discount_pct,
            "rating": rating,
            "reviews": reviews,
            "brand": None,
            "image": image,
        })

    next_url = None
    nxt = soup.select_one('a.pagination__next') or soup.select_one('a[aria-label="Next page"]')
    if nxt and nxt.get("href"):
        next_url = urljoin(base_url, nxt["href"])
    return items, next_url

def scrape_ebay_listing(start_url, max_pages=5, delay=(2,5)):
    sess = _session_with_retries()
    url = start_url
    all_items, page = [], 0
    while url and page < max_pages:
        page += 1
        r = sess.get(url, timeout=25, headers=HEADERS)
        r.raise_for_status()
        items, url = _parse_ebay_listing(r.text, url)
        all_items += items
        time.sleep(random.uniform(*delay))
    seen, uniq = set(), []
    for it in all_items:
        if it["url"] in seen:
            continue
        seen.add(it["url"])
        uniq.append(it)
    return uniq


# ---------- Amazon LISTING ----------
import random as _rnd
_AMZN_UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
]

def _new_amzn_session():
    s = requests.Session()
    ua = _rnd.choice(_AMZN_UAS)
    s.headers.update({
        "User-Agent": ua,
        "Accept-Language": "en-US,en;q=0.8",
        "Referer": "https://www.amazon.com/",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    })
    s.cookies.set("lc-main", "en_US", domain=".amazon.com")
    s.cookies.set("i18n-prefs", "USD",   domain=".amazon.com")
    return s

def _looks_like_botwall(html: str) -> bool:
    low = html.lower()
    return ("captcha" in low or "robot check" in low or
            "/errors/validatecaptcha" in low or "enter the characters you see" in low)

def _fetch_amazon_html_requests(url: str, timeout=30):
    sess = _new_amzn_session()
    r = sess.get(url, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.text, r.url

def _fetch_amazon_html_playwright(url: str, timeout_ms=35000):
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return "", url
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            chromium_sandbox=False,
            args=["--no-sandbox","--disable-setuid-sandbox","--disable-dev-shm-usage","--disable-gpu","--no-zygote","--single-process"],
        )
        context = browser.new_context(locale="en-US", user_agent=_rnd.choice(_AMZN_UAS))
        page = context.new_page()
        page.goto(url, wait_until="networkidle", timeout=timeout_ms)
        for _ in range(5):
            page.mouse.wheel(0, 1200)
            time.sleep(0.2)
        html = page.content()
        real_url = page.url
        browser.close()
    return html, real_url

def _parse_amazon_listing(html, base_url):
    soup = BeautifulSoup(html, "lxml")
    cards = soup.select(
        "div.s-result-item[data-component-type='s-search-result'][data-asin],"
        "div[data-component-type='s-search-result'][data-asin]"
    )
    items = []
    for c in cards:
        a = (c.select_one("h2 a.a-link-normal.s-underline-text.s-underline-link-text.s-link-style")
             or c.select_one("h2 a.a-link-normal"))
        if not a or not a.get("href"):
            continue
        url = urljoin(base_url, a["href"])
        title = (a.get_text(" ", strip=True) or "").strip()

        price = None
        pnode = c.select_one("span.a-price > span.a-offscreen")
        if pnode:
            price = _to_float(pnode.get_text())

        old_price = None
        onode = c.select_one("span.a-text-price span.a-offscreen")
        if onode:
            old_price = _to_float(onode.get_text())

        discount_pct = 0.0
        if price and old_price and old_price > price:
            discount_pct = round(100.0 * (old_price - price) / old_price, 2)

        rating = None
        rnode = c.select_one("span.a-icon-alt") or c.select_one("i.a-icon-star-small span.a-icon-alt")
        if rnode:
            m = re.search(r"(\d+(?:[.,]\d+)?)\s*out of\s*5", rnode.get_text(), flags=re.I)
            if m:
                rating = float(m.group(1).replace(",", "."))

        reviews = None
        rcount = c.select_one("a[aria-label$='ratings'], a[aria-label$='rating']")
        if rcount and rcount.has_attr("aria-label"):
            m = re.search(r"(\d[\d,\.]*)", rcount["aria-label"])
            if m:
                reviews = int(re.sub(r"[^\d]", "", m.group(1)))
        if reviews is None:
            any_span = (c.select_one("div[data-cy='reviews-block'] .s-underline-text")
                        or c.select_one(".s-underline-text"))
            if any_span:
                m = re.search(r"(\d[\d,\.]*)", any_span.get_text())
                if m:
                    reviews = int(re.sub(r"[^\d]", "", m.group(1)))

        image = None
        img = c.select_one("img.s-image")
        if img:
            image = (img.get("src") or "").split()[0]
            image = urljoin(base_url, image) if image else None

        if price is None:
            continue

        items.append({
            "title": title,
            "url": url,
            "price": price,
            "old_price": old_price,
            "discount_pct": discount_pct,
            "rating": rating,
            "reviews": reviews,
            "brand": None,
            "image": image,
        })

    next_url = None
    nxt = soup.select_one("a.s-pagination-next:not(.s-pagination-disabled)")
    if nxt and nxt.get("href"):
        next_url = urljoin(base_url, nxt["href"])
    return items, next_url

def scrape_amazon_listing(start_url, max_pages=3, delay=(3, 7)):
    url = start_url
    all_items, page = [], 0
    while url and page < max_pages:
        page += 1
        try:
            html, real_url = _fetch_amazon_html_requests(url)
        except Exception as e:
            _logger.warning("Amazon requests fetch failed (%s); will try browser.", e)
            html, real_url = "", url

        items, next_url = _parse_amazon_listing(html, real_url)

        if page == 1 and (not items or _looks_like_botwall(html)):
            _logger.warning("Amazon page looked empty/botwall; using browser fallback.")
            try:
                html, real_url = _fetch_amazon_html_playwright(url)
                items, next_url = _parse_amazon_listing(html, real_url)
            except Exception as e:
                _logger.error("Playwright fallback failed: %s", e)
                return all_items

        if page == 1 and not items:
            _logger.warning("Amazon parse returned 0 items on page 1; stopping.")
            break

        all_items.extend(items)
        url = next_url
        time.sleep(random.uniform(*delay))

    seen, uniq = set(), []
    for it in all_items:
        if it["url"] in seen:
            continue
        seen.add(it["url"])
        uniq.append(it)
    return uniq


# ---------- AliExpress LISTING ----------
def _extract_aliexpress_json(html):
    m = re.search(r"runParams\s*=\s*({.*?});\s*window\.", html, flags=re.S)
    if not m:
        return None
    raw = m.group(1)
    try:
        data = json.loads(raw)
        return data
    except Exception:
        return None

def _parse_aliexpress_listing(html, base_url):
    items = []
    data = _extract_aliexpress_json(html)
    if data:
        item_list = None
        mods = data.get("mods") or {}
        if "itemList" in mods:
            item_list = mods.get("itemList")
        elif "searchResultMods" in mods and isinstance(mods["searchResultMods"], dict):
            item_list = mods["searchResultMods"].get("itemList")

        if isinstance(item_list, list):
            for it in item_list:
                url = it.get("productDetailUrl") or it.get("productUrl")
                if not url:
                    continue
                url = urljoin(base_url, url)
                title = it.get("title") or it.get("productTitle")
                price = _to_float(str(it.get("price") or it.get("finalPrice") or ""))
                old_price = _to_float(str(it.get("originalPrice") or ""))
                discount_pct = 0.0
                if price and old_price and old_price > price:
                    discount_pct = round(100.0 * (old_price - price) / old_price, 2)
                rating = _to_float(str(it.get("rating") or it.get("avgRating") or ""))
                reviews = _to_int(str(it.get("review") or it.get("reviewCount") or ""))
                image = it.get("imageUrl") or it.get("image")
                items.append({
                    "title": title,
                    "url": url,
                    "price": price,
                    "old_price": old_price,
                    "discount_pct": discount_pct,
                    "rating": rating,
                    "reviews": reviews,
                    "brand": None,
                    "image": image,
                })
        return items, None

    soup = BeautifulSoup(html, "lxml")
    cards = soup.select("a._3t7zg._2f4Ho") or soup.select("a._3t7zg")
    for a in cards:
        url = urljoin(base_url, a.get("href"))
        title = a.get("title") or a.get_text(strip=True)
        price_el = a.select_one("div.mGXnE._37W_B")
        price = _to_float(price_el.get_text()) if price_el else None
        old_el = a.select_one("div.SI9Pv")
        old_price = _to_float(old_el.get_text()) if old_el else None
        discount_pct = 0.0
        if price and old_price and old_price > price:
            discount_pct = round(100.0 * (old_price - price) / old_price, 2)
        rating = None
        rnode = a.select_one("span._1kNf9")
        if rnode:
            rating = _to_float(rnode.get_text())
        reviews = None
        rc = a.select_one("span.eXPaM")
        if rc:
            reviews = _to_int(rc.get_text())
        img = a.select_one("img")
        image = urljoin(base_url, img.get("src")) if img and img.get("src") else None

        items.append({
            "title": title,
            "url": url,
            "price": price,
            "old_price": old_price,
            "discount_pct": discount_pct,
            "rating": rating,
            "reviews": reviews,
            "brand": None,
            "image": image,
        })

    return items, None

def scrape_aliexpress_listing(start_url, max_pages=2, delay=(3,6)):
    sess = _session_with_retries()
    sess.headers.update({"Accept-Language": "en-US,en;q=0.8"})
    url = start_url
    all_items, page = [], 0
    while url and page < max_pages:
        page += 1
        r = sess.get(url, timeout=25)
        r.raise_for_status()
        items, url = _parse_aliexpress_listing(r.text, url)
        all_items += items
        time.sleep(random.uniform(*delay))
    seen, uniq = set(), []
    for it in all_items:
        if it["url"] in seen:
            continue
        seen.add(it["url"])
        uniq.append(it)
    return uniq


# ---------- Image fetch ----------
def fetch_image_as_base64(url, timeout=20, max_bytes=4*1024*1024):
    if not url:
        return None
    try:
        # Some CDNs require a referer from the same origin
        parsed = urlparse(url)
        headers = dict(HEADERS)
        if parsed.scheme and parsed.netloc:
            headers["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
        r = requests.get(url, headers=headers, timeout=timeout, stream=True)
        r.raise_for_status()
        ctype = (r.headers.get("Content-Type") or "").lower()
        if "image" not in ctype:
            return None
        data = r.content
        if len(data) > max_bytes:
            return None
        return base64.b64encode(data)
    except Exception:
        return None


# ---------- JSON-LD helpers for product detail ----------
def _jsonld_blocks(html):
    soup = BeautifulSoup(html, "lxml")
    blocks = []
    for tag in soup.select('script[type="application/ld+json"]'):
        txt = (tag.string or tag.get_text() or "").strip()
        if not txt:
            continue
        try:
            data = json.loads(txt)
            blocks.append(data)
        except Exception:
            continue
    return blocks

def _jsonld_find_first(blocks, want_type):
    want = str(want_type).lower()

    def is_type(d):
        t = d.get("@type")
        if isinstance(t, list):
            return any(str(x).lower() == want for x in t)
        return str(t or "").lower() == want

    def walk(obj):
        if isinstance(obj, dict):
            if is_type(obj):
                return obj
            for v in obj.values():
                r = walk(v)
                if r:
                    return r
        elif isinstance(obj, list):
            for el in obj:
                r = walk(el)
                if r:
                    return r
        return None

    for b in blocks:
        r = walk(b)
        if r:
            return r
    return None

def _jsonld_breadcrumb_category(blocks):
    bc = _jsonld_find_first(blocks, "BreadcrumbList")
    if not bc:
        return None
    items = bc.get("itemListElement") or []
    names = []
    for it in items:
        if not isinstance(it, dict):
            continue
        name = it.get("name")
        if not name and isinstance(it.get("item"), dict):
            name = it["item"].get("name")
        if name:
            names.append(name)
    return names[-1] if names else None


# ---------- Product DETAIL scrapers ----------
def scrape_jumia_product_detail(url):
    sess = _session_with_retries()
    r = sess.get(url, timeout=30, headers=HEADERS_JUMIA)
    r.raise_for_status()
    html = r.text

    # ---- JSON-LD first (brand/category/description/image; sometimes reviews) ----
    blocks = _jsonld_blocks(html)
    prod = _jsonld_find_first(blocks, "Product") or {}
    category = _jsonld_breadcrumb_category(blocks)

    brand = None
    b = prod.get("brand")
    if isinstance(b, dict):
        brand = b.get("name") or b.get("@id")
    elif isinstance(b, str):
        brand = b

    description = prod.get("description")
    if isinstance(description, dict):
        description = description.get("text") or description.get("@value")

    image = None
    im = prod.get("image")
    if isinstance(im, dict):
        cu = im.get("contentUrl")
        if isinstance(cu, list) and cu:
            image = cu[0]
        elif isinstance(cu, str):
            image = cu
    elif isinstance(im, list) and im:
        image = im[0]
    elif isinstance(im, str):
        image = im

    # JSON-LD per-review (rare on Jumia)
    reviews_out = []
    reviews = prod.get("review") or []
    if isinstance(reviews, dict):
        reviews = [reviews]
    for rv in reviews:
        if not isinstance(rv, dict):
            continue
        rating = None
        rr = rv.get("reviewRating")
        if isinstance(rr, dict):
            val = rr.get("ratingValue")
            try:
                rating = float(str(val).replace(",", ".")) if val is not None else None
            except Exception:
                rating = None

        author = None
        a = rv.get("author")
        if isinstance(a, dict):
            author = a.get("name") or a.get("@id")
        elif isinstance(a, str):
            author = a

        reviews_out.append({
            "source_review_id": str(rv.get("@id") or rv.get("url") or rv.get("datePublished") or "")[:200],
            "author": author,
            "title": rv.get("name"),
            "body": rv.get("reviewBody"),
            "rating": rating,
            "date_published": rv.get("datePublished"),
            "verified": None,
            "helpful_count": None,
        })

    # ---- Fallback: parse HTML "Commentaires" block if JSON-LD had no items ----
    if not reviews_out:
        reviews_out = _parse_jumia_reviews_html(html)

    return {
        "brand": brand,
        "category": category,
        "description": description,
        "image": image,
        "reviews": reviews_out,
    }


def scrape_amazon_product_detail(url):
    try:
        html, real_url = _fetch_amazon_html_requests(url)
        if not html or _looks_like_botwall(html):
            return {}
        soup = BeautifulSoup(html, "lxml")

        brand = None
        brand_elem = soup.find('a', {'id': 'bylineInfo'}) or soup.find('span', class_='a-size-base-plus')
        if brand_elem:
            brand = brand_elem.get_text(strip=True).replace('Visit the ', '').replace(' Store', '')

        category = None
        breadcrumb = soup.find('div', {'id': 'wayfinding-breadcrumbs_feature_div'})
        if breadcrumb:
            links = breadcrumb.find_all('a')
            if links:
                category = ' > '.join([link.get_text(strip=True) for link in links[-2:]])

        description = None
        desc_elem = soup.find('div', {'id': 'feature-bullets'}) or soup.find('div', class_='a-section a-spacing-medium')
        if desc_elem:
            description = desc_elem.get_text(strip=True)[:1000]

        image = None
        img_elem = soup.find('img', {'id': 'landingImage'}) or soup.find('div', {'id': 'imgTagWrapperId'})
        if img_elem:
            if getattr(img_elem, "name", "") == 'img':
                image = img_elem.get('src') or img_elem.get('data-src')
            else:
                img_tag = img_elem.find('img')
                if img_tag:
                    image = img_tag.get('src') or img_tag.get('data-src')

        # Reviews scraping is intentionally minimal
        reviews_out = []

        return {
            'brand': brand,
            'category': category,
            'description': description,
            'image': image,
            'reviews': reviews_out,
        }
    except Exception as e:
        _logger.warning("scrape_amazon_product_detail failed: %s", e)
        return {}

def scrape_ebay_product_detail(url):
    try:
        sess = _session_with_retries()
        r = sess.get(url, timeout=30)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, 'lxml')

        brand = None
        title = soup.find('h1', {'id': 'itemTitle'}) or soup.find('h1', {'id': 'x-item-title'})
        if title:
            words = title.get_text(strip=True).split()
            if words:
                brand = words[0]

        category = None
        breadcrumb = soup.find('nav', class_='breadcrumbs')
        if breadcrumb:
            links = breadcrumb.find_all('a')
            if links:
                category = ' > '.join([link.get_text(strip=True) for link in links[-2:]])

        description = None
        desc_elem = soup.find('div', {'id': 'desc_div'}) or soup.find('div', class_='u-flL condText')
        if desc_elem:
            description = desc_elem.get_text(strip=True)[:1000]

        image = None
        img_elem = soup.find('img', {'id': 'icImg'})
        if img_elem:
            image = img_elem.get('src')

        return {
            'brand': brand,
            'category': category,
            'description': description,
            'image': image,
            'reviews': [],
        }
    except Exception as e:
        _logger.warning("scrape_ebay_product_detail failed: %s", e)
        return {}

def scrape_aliexpress_product_detail(url):
    try:
        sess = _session_with_retries()
        r = sess.get(url, timeout=30)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, 'lxml')

        product_data = {}
        for script in soup.find_all('script', type='application/ld+json'):
            try:
                data = json.loads(script.string or "")
                if isinstance(data, dict) and data.get('@type') == 'Product':
                    product_data = data
                    break
            except Exception:
                continue

        brand = product_data.get('brand', {}).get('name') if isinstance(product_data.get('brand'), dict) else product_data.get('brand')

        category = product_data.get('category')

        description = product_data.get('description')
        if not description:
            desc_elem = soup.find('div', class_='product-description')
            if desc_elem:
                description = desc_elem.get_text(strip=True)[:1000]

        image = None
        images = product_data.get('image')
        if isinstance(images, list) and images:
            image = images[0]
        elif isinstance(images, str):
            image = images

        return {
            'brand': brand,
            'category': category,
            'description': description,
            'image': image,
            'reviews': [],
        }
    except Exception as e:
        _logger.warning("scrape_aliexpress_product_detail failed: %s", e)
        return {}

def scrape_generic_product_detail(url):
    try:
        sess = _session_with_retries()
        r = sess.get(url, timeout=30)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, 'lxml')

        for script in soup.find_all('script', type='application/ld+json'):
            try:
                data = json.loads(script.string or "")
                if isinstance(data, dict) and data.get('@type') == 'Product':
                    brand = data.get('brand', {}).get('name') if isinstance(data.get('brand'), dict) else data.get('brand')
                    description = data.get('description')
                    image = data.get('image')
                    if isinstance(image, list) and image:
                        image = image[0]
                    return {
                        'brand': brand,
                        'category': None,
                        'description': description,
                        'image': image,
                        'reviews': [],
                    }
            except Exception:
                continue

        brand = None
        description = None
        image = None

        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc:
            description = meta_desc.get('content')

        og_image = soup.find('meta', attrs={'property': 'og:image'})
        if og_image:
            image = og_image.get('content')

        return {
            'brand': brand,
            'category': None,
            'description': description,
            'image': image,
            'reviews': [],
        }
    except Exception as e:
        _logger.warning("scrape_generic_product_detail failed: %s", e)
        return {}

def scrape_product_detail(site, url):
    if not url:
        return {}
    site = (site or 'other').lower()
    try:
        if site == 'jumia':
            return scrape_jumia_product_detail(url)
        if site == 'amazon':
            return scrape_amazon_product_detail(url)
        if site == 'ebay':
            return scrape_ebay_product_detail(url)
        if site == 'aliexpress':
            return scrape_aliexpress_product_detail(url)
        return scrape_generic_product_detail(url)
    except Exception as e:
        _logger.warning("scrape_product_detail failed (%s) for %s", e, url)
        return {}
