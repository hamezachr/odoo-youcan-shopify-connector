# -*- coding: utf-8 -*-

import json
import logging
import re
import time
import urllib.parse as up
import urllib.robotparser as robotparser
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

# Import scraping functions from app4.py
try:
    import sys
    import os
    # Add the module directory to Python path
    module_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if module_dir not in sys.path:
        sys.path.insert(0, module_dir)
    
    from app4 import (
        scrape_ai, is_allowed_by_robots, fetch, content_is_pdf,
        bs, extruct_all, soup_meta, extract_main_text, extract_product,
        USER_AGENTS, HEADERS, TIMEOUT, CANDIDATE_LABELS
    )
    HAS_APP4_SCRAPER = True
except ImportError as e:
    _logger.warning(f"Could not import app4 scraper: {e}")
    HAS_APP4_SCRAPER = False
    
    # Fallback functions if app4 is not available
    def scrape_ai(url: str) -> Dict[str, Any]:
        return {"error": "Advanced scraper not available"}
    
    def is_allowed_by_robots(url: str) -> bool:
        return True
    
    CANDIDATE_LABELS = ["product_page", "ecommerce_category", "generic_website"]

# User agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/124.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
]

TIMEOUT = 25

class EcomWebScraper(models.Model):
    _name = 'ecom.web.scraper'
    _description = 'Web Scraper for E-commerce Products'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    _rec_name = 'url'
    
    # Basic fields
    url = fields.Char('URL to Scrape', required=True, help="Enter the URL of the product or category page to scrape")
    name = fields.Char('Scraper Name', compute='_compute_name', store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('scraping', 'Scraping'),
        ('done', 'Completed'),
        ('error', 'Error')
    ], default='draft', string='Status')
    
    # Configuration
    scraper_type = fields.Selection([
        ('product', 'Single Product'),
        ('category', 'Category/Search Results'),
        ('auto', 'Auto-detect')
    ], default='auto', string='Scraper Type')
    
    respect_robots = fields.Boolean('Respect robots.txt', default=True, 
                                   help="Check robots.txt before scraping")
    max_retries = fields.Integer('Max Retries', default=3)
    delay_between_requests = fields.Float('Delay Between Requests (seconds)', default=1.0)
    use_app4_scraper = fields.Boolean('Use Advanced Scraper', default=True,
                                     help="Use app4.py advanced scraping when available")
    
    # Results
    scraped_data = fields.Text('Scraped Data (JSON)', readonly=True)
    training_json_output = fields.Text('Training JSON Output', readonly=True, compute='_compute_training_json_output', store=True,
                                      help="Standardized JSON structure for training AI models")
    training_cards_display = fields.Char('Training Cards Display', default='training_cards', readonly=True,
                                        help="Field for displaying training product cards widget")
    scraped_products_count = fields.Integer('Products Found', readonly=True)
    classification = fields.Char('Page Classification', readonly=True)
    confidence_score = fields.Float('Classification Confidence', readonly=True)
    
    # Metadata
    scraping_started_at = fields.Datetime('Scraping Started', readonly=True)
    scraping_completed_at = fields.Datetime('Scraping Completed', readonly=True)
    duration = fields.Float('Duration (seconds)', readonly=True, compute='_compute_duration', store=True)
    error_message = fields.Text('Error Message', readonly=True)
    scraper_engine = fields.Char('Scraper Engine Used', readonly=True,
                                help="Which scraping engine was used (app4 or fallback)")
    
    # Relations
    scraped_product_ids = fields.One2many('ecom.scraped.product', 'scraper_id', string='Scraped Products')
    
    @api.depends('url')
    def _compute_name(self):
        for record in self:
            if record.url:
                parsed = up.urlparse(record.url)
                record.name = f"{parsed.netloc} - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            else:
                record.name = 'New Scraper'
    
    @api.depends('scraping_started_at', 'scraping_completed_at')
    def _compute_duration(self):
        for record in self:
            if record.scraping_started_at and record.scraping_completed_at:
                delta = record.scraping_completed_at - record.scraping_started_at
                record.duration = delta.total_seconds()
            else:
                record.duration = 0.0
    
    @api.depends('scraped_data', 'url')
    def _compute_training_json_output(self):
        """Generate standardized JSON structure for training purposes"""
        for record in self:
            if not record.scraped_data:
                record.training_json_output = json.dumps({
                    "url": record.url or "",
                    "status": "pending",
                    "data": {
                        "type": "unknown",
                        "title": "",
                        "description": "",
                        "price": None,
                        "currency": "",
                        "brand": "",
                        "category": "",
                        "image_url": "",
                        "rating": None,
                        "availability": "",
                        "features": [],
                        "specifications": {},
                        "reviews_count": 0
                    },
                    "metadata": {
                        "scraped_at": "",
                        "classification": "",
                        "confidence_score": 0.0,
                        "source_domain": ""
                    }
                }, indent=2)
                continue
            
            try:
                # Parse existing scraped data
                scraped_data = json.loads(record.scraped_data)
                
                # Extract URL domain
                parsed_url = up.urlparse(record.url or "")
                source_domain = parsed_url.netloc
                
                # Create standardized training structure
                training_data = {
                    "url": record.url or "",
                    "status": "completed" if record.state == 'done' else record.state,
                    "data": {
                        "type": scraped_data.get('classification', 'unknown'),
                        "title": "",
                        "description": "",
                        "price": None,
                        "currency": "",
                        "brand": "",
                        "category": "",
                        "image_url": "",
                        "rating": None,
                        "availability": "",
                        "features": [],
                        "specifications": {},
                        "reviews_count": 0
                    },
                    "metadata": {
                        "scraped_at": scraped_data.get('scraped_at', ''),
                        "classification": scraped_data.get('classification', ''),
                        "confidence_score": scraped_data.get('confidence', 0.0),
                        "source_domain": source_domain
                    }
                }
                
                # Extract product data if available
                products = scraped_data.get('products', [])
                if products and len(products) > 0:
                    # Check if this is a category page with multiple products
                    if len(products) > 1 and scraped_data.get('classification') == 'ecommerce_category':
                        # For category pages, include all products
                        training_data["data"] = {
                            "type": "ecommerce_category",
                            "title": scraped_data.get('meta', {}).get('title', 'Product Category'),
                            "description": scraped_data.get('meta', {}).get('description', ''),
                            "products": []
                        }
                        
                        # Add all products to the training data, filtering out null/empty products
                        for product in products:
                            product_data = {
                                "title": product.get('name', ''),
                                "price": product.get('price'),
                                "currency": product.get('currency', ''),
                                "brand": product.get('brand', ''),
                                "image_url": product.get('image_url', ''),
                                "rating": product.get('rating'),
                                "availability": product.get('availability', ''),
                                "url": product.get('url', '')
                            }
                            
                            # Extract additional data from raw_data if available
                            raw_data = product.get('raw_data', {})
                            if isinstance(raw_data, dict):
                                product_data.update({
                                    "description": raw_data.get('description', ''),
                                    "category": raw_data.get('category', ''),
                                    "features": raw_data.get('features', []),
                                    "specifications": raw_data.get('specifications', {}),
                                    "reviews_count": raw_data.get('reviews_count', 0)
                                })
                            
                            # Filter out products with null or empty essential fields
                            if (product_data.get('title') and 
                                product_data.get('title') not in [None, '', 'null'] and
                                product_data.get('url') and 
                                product_data.get('url') not in [None, '', 'null']):
                                training_data["data"]["products"].append(product_data)
                    else:
                        # Use first product for single product pages
                        product = products[0]
                        training_data["data"].update({
                            "title": product.get('name', ''),
                            "price": product.get('price'),
                            "currency": product.get('currency', ''),
                            "brand": product.get('brand', ''),
                            "image_url": product.get('image_url', ''),
                            "rating": product.get('rating'),
                            "availability": product.get('availability', '')
                        })
                        
                        # Extract additional data from raw_data if available
                        raw_data = product.get('raw_data', {})
                        if isinstance(raw_data, dict):
                            training_data["data"].update({
                                "description": raw_data.get('description', ''),
                                "category": raw_data.get('category', ''),
                                "features": raw_data.get('features', []),
                                "specifications": raw_data.get('specifications', {})
                            })
                
                # Add meta information
                meta_data = scraped_data.get('meta', {})
                if isinstance(meta_data, dict):
                    if 'description' in meta_data and not training_data["data"]["description"]:
                        training_data["data"]["description"] = meta_data['description']
                
                record.training_json_output = json.dumps(training_data, indent=2)
                
            except (json.JSONDecodeError, Exception) as e:
                _logger.warning(f"Error generating training JSON for scraper {record.id}: {e}")
                # Fallback structure
                record.training_json_output = json.dumps({
                    "url": record.url or "",
                    "status": "error",
                    "data": {
                        "type": "unknown",
                        "title": "",
                        "description": "",
                        "price": None,
                        "currency": "",
                        "brand": "",
                        "category": "",
                        "image_url": "",
                        "rating": None,
                        "availability": "",
                        "features": [],
                        "specifications": {},
                        "reviews_count": 0
                    },
                    "metadata": {
                        "scraped_at": "",
                        "classification": "",
                        "confidence_score": 0.0,
                        "source_domain": "",
                        "error": str(e)
                    }
                }, indent=2)
    
    @api.constrains('url')
    def _check_url(self):
        for record in self:
            if record.url:
                parsed = up.urlparse(record.url)
                if not parsed.scheme or not parsed.netloc:
                    raise ValidationError(_("Please enter a valid URL with http:// or https://"))
    
    def action_start_scraping(self):
        """Start the scraping process"""
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_("Can only start scraping from draft state"))
        
        self.write({
            'state': 'scraping',
            'scraping_started_at': fields.Datetime.now(),
            'error_message': False,
            'scraped_data': False,
            'scraper_engine': 'app4' if (HAS_APP4_SCRAPER and self.use_app4_scraper) else 'fallback'
        })
        
        try:
            self._perform_scraping()
        except Exception as e:
            _logger.error(f"Scraping failed for {self.url}: {str(e)}")
            self.write({
                'state': 'error',
                'error_message': str(e),
                'scraping_completed_at': fields.Datetime.now()
            })
            raise UserError(_("Scraping failed: %s") % str(e))
    
    def action_reset_to_draft(self):
        """Reset scraper to draft state"""
        self.write({
            'state': 'draft',
            'scraped_data': False,
            'training_json_output': False,
            'error_message': False,
            'scraping_started_at': False,
            'scraping_completed_at': False,
            'scraped_products_count': 0,
            'classification': False,
            'confidence_score': 0.0,
            'scraper_engine': False
        })
        # Delete existing scraped products
        self.scraped_product_ids.unlink()
    
    def _perform_scraping(self):
        """Main scraping logic using app4.py integration"""
        try:
            if HAS_APP4_SCRAPER and self.use_app4_scraper:
                 # Use the advanced scraper from app4.py
                 result = scrape_ai(self.url)
                 
                 if "error" in result:
                     raise UserError(_("Scraping failed: %s") % result["error"])
                 
                 # Extract data from app4 result
                 classification_data = result.get('classification', {})
                 if isinstance(classification_data, dict):
                     classification = classification_data.get('label', 'generic_website')
                     confidence = classification_data.get('score', 0.0)
                 else:
                     classification = str(classification_data) if classification_data else 'generic_website'
                     confidence = 0.0
                 
                 # Extract products from data section
                 data_section = result.get('data', {})
                 if data_section.get('type') == 'product_page':
                     # Single product page
                     products = [{
                         'name': data_section.get('name'),
                         'price': data_section.get('price'),
                         'currency': data_section.get('currency'),
                         'brand': data_section.get('brand'),
                         'image_url': data_section.get('image'),
                         'rating': data_section.get('rating'),
                         'availability': data_section.get('availability'),
                         'sku': data_section.get('sku'),
                         'url': result.get('final_url', self.url),
                         'raw_data': data_section
                     }]
                 elif data_section.get('type') == 'ecommerce_category' and 'items' in data_section:
                     # Category/listing page with multiple products
                     products = []
                     for item in data_section.get('items', []):
                         products.append({
                             'name': item.get('title') or item.get('name'),
                             'price': item.get('price'),
                             'currency': item.get('currency'),
                             'brand': item.get('brand'),
                             'image_url': item.get('image'),
                             'rating': item.get('rating'),
                             'availability': item.get('availability'),
                             'sku': item.get('sku') or item.get('asin'),
                             'url': item.get('url'),
                             'raw_data': item
                         })
                 else:
                     products = []
                 
                 # Store results
                 scraped_data = {
                     'url': result.get('final_url', self.url),
                     'classification': classification,
                     'confidence': confidence,
                     'meta': result.get('meta', {}),
                     'structured_data': result.get('structured_data', {}),
                     'products': products,
                     'scraped_at': fields.Datetime.now().isoformat(),
                     'app4_result': result  # Store full app4 result
                 }
                 
                 self.write({
                     'state': 'done',
                     'scraped_data': json.dumps(scraped_data, indent=2),
                     'scraped_products_count': len(products),
                     'classification': classification,
                     'confidence_score': confidence or 0.0,
                     'scraping_completed_at': fields.Datetime.now(),
                     'scraper_engine': 'app4'
                 })
                 
                 # Create scraped product records
                 self._create_scraped_products(products)
                
            else:
                # Fallback to basic scraping
                self._perform_basic_scraping()
            
        except Exception as e:
            _logger.error(f"Scraping error for {self.url}: {str(e)}")
            raise
    
    def _perform_basic_scraping(self):
        """Fallback scraping logic when app4.py is not available"""
        # Check robots.txt if enabled
        if self.respect_robots and not self._is_allowed_by_robots(self.url):
            raise UserError(_("Scraping is not allowed by robots.txt for this URL"))
        
        # Fetch the page
        html_bytes, headers, final_url = self._fetch_url(self.url)
        
        # Parse with BeautifulSoup
        soup = BeautifulSoup(html_bytes, 'lxml')
        
        # Extract structured data
        structured_data = self._extract_structured_data(html_bytes, final_url)
        
        # Get page metadata
        meta_data = self._extract_meta_data(soup)
        
        # Classify the page
        classification, confidence = self._classify_page(structured_data, meta_data, final_url)
        
        # Extract products based on classification
        if classification == 'product_page':
            products = self._extract_single_product(soup, html_bytes, final_url, structured_data)
        elif classification == 'ecommerce_category':
            products = self._extract_product_list(soup, html_bytes, final_url)
        else:
            products = []
        
        # Store results
        scraped_data = {
            'url': final_url,
            'classification': classification,
            'confidence': confidence,
            'meta': meta_data,
            'structured_data': structured_data,
            'products': products,
            'scraped_at': fields.Datetime.now().isoformat()
        }
        
        self.write({
             'state': 'done',
             'scraped_data': json.dumps(scraped_data, indent=2),
             'scraped_products_count': len(products),
             'classification': classification,
             'confidence_score': confidence or 0.0,
             'scraping_completed_at': fields.Datetime.now(),
             'scraper_engine': 'fallback'
         })
        
        # Create scraped product records
        self._create_scraped_products(products)
    
    def _is_allowed_by_robots(self, url):
        """Check if scraping is allowed by robots.txt"""
        if HAS_APP4_SCRAPER:
            return is_allowed_by_robots(url)
        
        # Fallback implementation
        try:
            parsed = up.urlparse(url)
            if parsed.scheme not in ("http", "https"):
                return True
            
            robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
            
            for ua in USER_AGENTS[:3]:  # Try first 3 user agents
                rp = robotparser.RobotFileParser()
                rp.set_url(robots_url)
                try:
                    rp.read()
                    if rp.can_fetch(ua, url):
                        return True
                except Exception:
                    continue
            
            # Special handling for known e-commerce sites
            domain = parsed.netloc.lower()
            if any(site in domain for site in ['jumia.', 'ebay.', 'aliexpress.', 'amazon.']):
                return True
            
            return False
        except Exception:
            return True  # If we can't check, assume allowed
    
    def _fetch_url(self, url):
        """Fetch URL with retry logic and user agent rotation"""
        if HAS_APP4_SCRAPER:
            try:
                return fetch(url)
            except Exception as e:
                _logger.warning(f"app4 fetch failed, using fallback: {e}")
        
        # Fallback implementation
        last_exception = None
        
        for attempt in range(self.max_retries):
            ua = USER_AGENTS[attempt % len(USER_AGENTS)]
            headers = {
                "User-Agent": ua,
                "Accept-Language": "en-US,en;q=0.8",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Encoding": "gzip, deflate, br",
                "DNT": "1",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1"
            }
            
            try:
                with requests.Session() as session:
                    session.headers.update(headers)
                    response = session.get(url, allow_redirects=True, timeout=25)
                    response.raise_for_status()
                    return response.content, dict(response.headers), response.url
            except Exception as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    time.sleep(self.delay_between_requests + attempt)
                    continue
        
        if last_exception:
            raise last_exception
        else:
            raise Exception(f"Failed to fetch {url} after {self.max_retries} attempts")
    
    def _extract_structured_data(self, html_bytes, url):
        """Extract JSON-LD and other structured data"""
        if HAS_APP4_SCRAPER:
            try:
                return extruct_all(html_bytes, url)
            except Exception as e:
                _logger.warning(f"app4 extruct_all failed, using fallback: {e}")
        
        # Fallback implementation
        try:
            soup = BeautifulSoup(html_bytes, 'lxml')
            structured_data = {"json-ld": [], "microdata": [], "rdfa": []}
            
            # Extract JSON-LD
            for script in soup.find_all("script", attrs={"type": re.compile(r"application/(ld\+json|json)", re.I)}):
                try:
                    text = script.string or script.text
                    if text:
                        text = text.strip()
                        data = json.loads(text)
                        if isinstance(data, list):
                            structured_data["json-ld"].extend(data)
                        else:
                            structured_data["json-ld"].append(data)
                except Exception:
                    continue
            
            return structured_data
        except Exception:
            return {"json-ld": [], "microdata": [], "rdfa": []}
    
    def _extract_meta_data(self, soup):
        """Extract meta tags, OpenGraph, and Twitter cards"""
        if HAS_APP4_SCRAPER:
            try:
                return soup_meta(soup)
            except Exception as e:
                _logger.warning(f"app4 soup_meta failed, using fallback: {e}")
        
        # Fallback implementation
        data = {"title": None, "canonical": None, "meta": {}, "opengraph": {}, "twitter": {}}
        
        # Title
        if soup.title and soup.title.string:
            data["title"] = soup.title.string.strip()
        
        # Canonical URL
        canonical = soup.find("link", rel=lambda v: v and "canonical" in v)
        if canonical and canonical.get("href"):
            data["canonical"] = canonical["href"]
        
        # Meta tags
        for meta in soup.find_all("meta"):
            name = (meta.get("name") or meta.get("property") or "").lower()
            content = meta.get("content")
            if not name or content is None:
                continue
            
            if name.startswith("og:"):
                data["opengraph"][name] = content
            elif name.startswith("twitter:"):
                data["twitter"][name] = content
            else:
                data["meta"][name] = content
        
        return data
    
    def _classify_page(self, structured_data, meta_data, url):
        """Classify the page type"""
        # Check structured data first
        classification = self._classify_from_schema(structured_data)
        if classification:
            return classification, 0.9
        
        # Check OpenGraph
        classification = self._classify_from_opengraph(meta_data)
        if classification:
            return classification, 0.8
        
        # Domain-based hints
        classification = self._classify_from_domain(url)
        if classification:
            return classification, 0.7
        
        return 'generic_website', 0.5
    
    def _classify_from_schema(self, structured_data):
        """Classify based on schema.org data"""
        schema_map = {
            "product": "product_page",
            "itemlist": "ecommerce_category",
            "collectionpage": "ecommerce_category",
            "newsarticle": "news_article",
            "article": "blog_article"
        }
        
        for node in structured_data.get("json-ld", []):
            node_type = node.get("@type", "")
            if isinstance(node_type, list):
                node_type = node_type[0] if node_type else ""
            
            node_type = str(node_type).lower().strip()
            node_type = re.sub(r".*schema\.org/", "", node_type)
            
            if node_type in schema_map:
                return schema_map[node_type]
        
        return None
    
    def _classify_from_opengraph(self, meta_data):
        """Classify based on OpenGraph data"""
        og_type = meta_data.get("opengraph", {}).get("og:type", "").lower()
        if not og_type:
            return None
        
        if "product" in og_type:
            return "product_page"
        elif og_type in ("article", "news"):
            return "news_article"
        elif "video" in og_type:
            return "video_page"
        
        return None
    
    def _classify_from_domain(self, url):
        """Classify based on URL patterns"""
        parsed = up.urlparse(url)
        domain = parsed.netloc.lower()
        path = parsed.path.lower()
        
        # E-commerce patterns
        if any(site in domain for site in ['amazon.', 'ebay.', 'aliexpress.', 'jumia.']):
            if any(pattern in path for pattern in ['/dp/', '/item/', '/product/', '/p/']):
                return "product_page"
            elif any(pattern in path for pattern in ['/s/', '/search', '/category', '/c/']):
                return "ecommerce_category"
        
        return None
    
    def _extract_single_product(self, soup, html_bytes, url, structured_data):
        """Extract single product data"""
        if HAS_APP4_SCRAPER:
             try:
                 # Get meta data for app4 extract_product function
                 meta_data = soup_meta(soup)
                 xd = extruct_all(html_bytes, url)
                 product = extract_product(soup, meta_data, xd)
                 return [product] if product else []
             except Exception as e:
                 _logger.warning(f"app4 extract_product failed, using fallback: {e}")
        
        # Fallback implementation
        product = {}
        
        # Try to extract from JSON-LD first
        for node in structured_data.get("json-ld", []):
            if str(node.get("@type", "")).lower() == "product":
                product.update(self._parse_product_jsonld(node))
                break
        
        # Fallback to HTML parsing
        if not product:
            product = self._extract_product_from_html(soup, url)
        
        return [product] if product else []
    
    def _extract_product_list(self, soup, html_bytes, url):
        """Extract multiple products from category/search pages"""
        products = []
        
        # Domain-specific extractors
        parsed = up.urlparse(url)
        domain = parsed.netloc.lower()
        
        if 'amazon.' in domain:
            products = self._extract_amazon_products(soup)
        elif 'jumia.' in domain:
            products = self._extract_jumia_products(soup)
        elif 'aliexpress.' in domain:
            products = self._extract_aliexpress_products(soup)
        else:
            # Generic extraction
            products = self._extract_generic_products(soup)
        
        return products
    
    def _parse_product_jsonld(self, node):
        """Parse product data from JSON-LD"""
        product = {
            'name': node.get('name'),
            'description': node.get('description'),
            'brand': node.get('brand', {}).get('name') if isinstance(node.get('brand'), dict) else node.get('brand'),
            'sku': node.get('sku'),
            'gtin': node.get('gtin'),
            'url': node.get('url')
        }
        
        # Price
        offers = node.get('offers', {})
        if isinstance(offers, list) and offers:
            offers = offers[0]
        
        if offers:
            product['price'] = self._to_float(offers.get('price'))
            product['currency'] = offers.get('priceCurrency')
            product['availability'] = offers.get('availability')
        
        # Images
        images = node.get('image', [])
        if isinstance(images, str):
            product['image'] = images
        elif isinstance(images, list) and images:
            product['image'] = images[0] if isinstance(images[0], str) else images[0].get('url')
        
        # Rating
        rating = node.get('aggregateRating', {})
        if rating:
            product['rating'] = self._to_float(rating.get('ratingValue'))
            product['review_count'] = self._to_float(rating.get('reviewCount'))
        
        return {k: v for k, v in product.items() if v is not None}
    
    def _extract_product_from_html(self, soup, url):
        """Extract product data from HTML"""
        product = {}
        
        # Title
        title_selectors = ['h1', '.product-title', '#product-title', '.product-name']
        for selector in title_selectors:
            element = soup.select_one(selector)
            if element:
                product['name'] = element.get_text(strip=True)
                break
        
        # Price
        price_selectors = ['.price', '.product-price', '.current-price', '[data-price]']
        for selector in price_selectors:
            element = soup.select_one(selector)
            if element:
                price_text = element.get_text(strip=True)
                product['price'] = self._to_float(price_text)
                # Extract currency
                currency_match = re.search(r'([€$£]|USD|EUR|GBP)', price_text)
                if currency_match:
                    product['currency'] = currency_match.group(1)
                break
        
        # Image
        img_selectors = ['.product-image img', '.main-image', '#main-image', '.product-photo img']
        for selector in img_selectors:
            element = soup.select_one(selector)
            if element and element.get('src'):
                product['image'] = element['src']
                break
        
        return product
    
    def _extract_amazon_products(self, soup):
        """Extract products from Amazon search results"""
        products = []
        
        for card in soup.select("div.s-main-slot div[data-asin]"):
            asin = card.get("data-asin")
            if not asin:
                continue
            
            product = {'asin': asin}
            
            # Title and URL
            link = card.select_one("h2 a[href]")
            if link:
                product['name'] = link.get_text(strip=True)
                href = link.get('href')
                if href:
                    if href.startswith('/'):
                        product['url'] = f"https://www.amazon.com{href}"
                    else:
                        product['url'] = href
            
            # Price
            price_element = card.select_one("span.a-price > span.a-offscreen")
            if price_element:
                price_text = price_element.get_text(strip=True)
                product['price'] = self._to_float(price_text)
                
                # Currency
                currency_element = card.select_one("span.a-price > span.a-price-symbol")
                if currency_element:
                    currency_map = {"$": "USD", "€": "EUR", "£": "GBP"}
                    symbol = currency_element.get_text(strip=True)
                    product['currency'] = currency_map.get(symbol, symbol)
            
            # Rating
            rating_element = card.select_one("span.a-icon-alt")
            if rating_element:
                rating_match = re.search(r"([0-9]+\.?[0-9]*)\s+out of\s+5", rating_element.get_text())
                if rating_match:
                    product['rating'] = self._to_float(rating_match.group(1))
            
            # Image
            img = card.select_one("img.s-image")
            if img and img.get('src'):
                product['image'] = img['src']
            
            if product.get('name') or product.get('url'):
                products.append(product)
        
        return products
    
    def _extract_jumia_products(self, soup):
        """Extract products from Jumia search results"""
        products = []
        
        for card in soup.select(".prd"):
            product = {}
            
            # Title and URL
            link = card.select_one("a.core")
            if link:
                product['name'] = link.get('title') or link.get_text(strip=True)
                href = link.get('href')
                if href and href.startswith('/'):
                    product['url'] = f"https://www.jumia.ma{href}"
            
            # Price
            price_element = card.select_one(".prc")
            if price_element:
                price_text = price_element.get_text(strip=True)
                product['price'] = self._to_float(price_text)
                if 'DH' in price_text or 'MAD' in price_text:
                    product['currency'] = 'MAD'
            
            # Image
            img = card.select_one("img.img")
            if img:
                product['image'] = img.get('data-src') or img.get('src')
            
            if product.get('name'):
                products.append(product)
        
        return products
    
    def _extract_aliexpress_products(self, soup):
        """Extract products from AliExpress search results"""
        products = []
        
        # AliExpress uses dynamic loading, so this is basic extraction
        for card in soup.select(".product-item"):
            product = {}
            
            # Title
            title_element = card.select_one(".product-title a")
            if title_element:
                product['name'] = title_element.get('title') or title_element.get_text(strip=True)
                href = title_element.get('href')
                if href:
                    product['url'] = href if href.startswith('http') else f"https:{href}"
            
            # Price
            price_element = card.select_one(".price-current")
            if price_element:
                price_text = price_element.get_text(strip=True)
                product['price'] = self._to_float(price_text)
                if '$' in price_text:
                    product['currency'] = 'USD'
            
            # Image
            img = card.select_one("img")
            if img:
                product['image'] = img.get('src') or img.get('data-src')
            
            if product.get('name'):
                products.append(product)
        
        return products
    
    def _extract_generic_products(self, soup):
        """Generic product extraction for unknown sites"""
        products = []
        
        # Look for common product containers
        selectors = [
            ".product", ".product-item", ".item", ".product-card",
            "[data-product]", ".listing-item", ".search-result"
        ]
        
        for selector in selectors:
            cards = soup.select(selector)
            if len(cards) > 3:  # If we find multiple items, likely a product list
                for card in cards[:20]:  # Limit to first 20
                    product = self._extract_product_from_card(card)
                    if product.get('name'):
                        products.append(product)
                break
        
        return products
    
    def _extract_product_from_card(self, card):
        """Extract product data from a product card element"""
        product = {}
        
        # Title
        title_selectors = ['h1', 'h2', 'h3', '.title', '.name', '.product-name', 'a[title]']
        for selector in title_selectors:
            element = card.select_one(selector)
            if element:
                product['name'] = element.get('title') or element.get_text(strip=True)
                if len(product['name']) > 10:  # Reasonable title length
                    break
        
        # URL
        link = card.select_one('a[href]')
        if link:
            href = link.get('href')
            if href:
                product['url'] = href
        
        # Price
        price_selectors = ['.price', '.cost', '.amount', '[data-price]']
        for selector in price_selectors:
            element = card.select_one(selector)
            if element:
                price_text = element.get_text(strip=True)
                price = self._to_float(price_text)
                if price and price > 0:
                    product['price'] = price
                    # Try to extract currency
                    currency_match = re.search(r'([€$£]|USD|EUR|GBP|MAD|DH)', price_text)
                    if currency_match:
                        product['currency'] = currency_match.group(1)
                    break
        
        # Image
        img = card.select_one('img')
        if img:
            product['image'] = img.get('src') or img.get('data-src')
        
        return product
    
    def _to_float(self, value):
        """Convert value to float"""
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        
        try:
            # Clean the string
            value_str = str(value)
            # Remove spaces between digits
            value_str = re.sub(r"(?<=\d)[\s\u00A0](?=\d)", "", value_str)
            # Remove non-numeric characters except decimal separators
            cleaned = re.sub(r"[^\d,\.\-]", "", value_str).replace(",", ".")
            return float(cleaned) if cleaned else None
        except Exception:
            return None
    
    def _create_scraped_products(self, products):
        """Create scraped product records"""
        ScrapedProduct = self.env['ecom.scraped.product']
        
        for product_data in products:
            if not product_data.get('name'):
                continue
            
            ScrapedProduct.create({
                'scraper_id': self.id,
                'name': product_data.get('name'),
                'url': product_data.get('url'),
                'price': product_data.get('price'),
                'currency': product_data.get('currency'),
                'image_url': product_data.get('image'),
                'brand': product_data.get('brand'),
                'sku': product_data.get('sku'),
                'rating': product_data.get('rating'),
                'review_count': product_data.get('review_count'),
                'availability': product_data.get('availability'),
                'raw_data': json.dumps(product_data)
            })
    
    def action_view_scraped_products(self):
        """View scraped products for this scraper"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': 'Scraped Products',
            'res_model': 'ecom.scraped.product',
            'view_mode': 'tree,form',
            'domain': [('scraper_id', '=', self.id)],
            'context': {'default_scraper_id': self.id},
            'target': 'current'
        }
    
    def action_process_training_data(self):
        """Process training data and mark products as processed"""
        self.ensure_one()
        
        try:
            # Mark all scraped products as processed
            scraped_products = self.scraped_product_ids
            if scraped_products:
                scraped_products.write({'processed': True})
                
                # Log the processing action
                self.message_post(
                    body=f"Training data processed successfully. {len(scraped_products)} products marked as processed.",
                    message_type='notification'
                )
                
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': 'Success',
                        'message': f'Training data processed successfully. {len(scraped_products)} products marked as processed.',
                        'type': 'success',
                        'sticky': False,
                    }
                }
            else:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': 'Warning',
                        'message': 'No products found to process.',
                        'type': 'warning',
                        'sticky': False,
                    }
                }
        except Exception as e:
            _logger.error(f"Error processing training data: {e}")
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Error',
                    'message': f'Error processing training data: {str(e)}',
                    'type': 'danger',
                    'sticky': True,
                }
            }


class EcomScrapedProduct(models.Model):
    _name = 'ecom.scraped.product'
    _description = 'Scraped Product Data'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    
    # Relations
    scraper_id = fields.Many2one('ecom.web.scraper', string='Scraper', required=True, ondelete='cascade')
    
    # Product data
    name = fields.Char('Product Name', required=True)
    url = fields.Char('Product URL')
    price = fields.Float('Price')
    currency = fields.Char('Currency')
    image_url = fields.Char('Image URL')
    image = fields.Image('Product Image', max_width=1920, max_height=1920)
    brand = fields.Char('Brand')
    sku = fields.Char('SKU')
    rating = fields.Float('Rating')
    review_count = fields.Integer('Review Count')
    availability = fields.Char('Availability')
    
    # Detailed product information
    description = fields.Html('Product Description')
    category = fields.Char('Product Category')
    specifications = fields.Text('Product Specifications (JSON)')
    
    # Review and comment data
    reviews_data = fields.Text('Reviews Data (JSON)', help='Scraped reviews and comments in JSON format')
    average_rating = fields.Float('Average Rating', help='Calculated from scraped reviews')
    total_reviews = fields.Integer('Total Reviews', help='Total number of scraped reviews')
    review_ids = fields.One2many('ecom.scraped.product.review', 'scraped_product_id', string='Reviews')
    
    # Metadata
    raw_data = fields.Text('Raw Data (JSON)')
    processed = fields.Boolean('Processed', default=False)
    product_template_id = fields.Many2one('product.template', string='Linked Product')
    
    @api.model
    def create(self, vals):
        """Override create to download image after creation"""
        record = super().create(vals)
        if record.image_url and not record.image:
            record._download_image()
        return record
    
    def _download_image(self):
        """Download image from image_url and store in image field"""
        if not self.image_url:
            return
        
        try:
            response = requests.get(self.image_url, timeout=10, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            if response.status_code == 200:
                import base64
                image_data = base64.b64encode(response.content)
                self.image = image_data
                _logger.info(f"Successfully downloaded image for product: {self.name}")
            else:
                _logger.warning(f"Failed to download image for {self.name}: HTTP {response.status_code}")
        except Exception as e:
            _logger.warning(f"Failed to download image for product {self.name}: {str(e)}")
    
    def action_create_product(self):
        """Create an Odoo product from scraped data"""
        self.ensure_one()
        
        if self.product_template_id:
            raise UserError(_("Product already created for this scraped item"))
        
        # Create product template
        product_vals = {
            'name': self.name,
            'list_price': self.price or 0.0,
            'default_code': self.sku,
            'description': f"Scraped from: {self.url}" if self.url else "",
            'type': 'product',
            'categ_id': self.env.ref('product.product_category_all').id,
        }
        
        if self.brand:
            # Try to find or create brand (if you have a brand model)
            product_vals['description'] += f"\nBrand: {self.brand}"
        
        product = self.env['product.template'].create(product_vals)
        
        # Attach image if available
        if self.image:
            product.image_1920 = self.image
        
        self.write({
            'product_template_id': product.id,
            'processed': True
        })
        
        return {
            'type': 'ir.actions.act_window',
            'name': 'Created Product',
            'res_model': 'product.template',
            'res_id': product.id,
            'view_mode': 'form',
            'target': 'current'
        }
    
    def action_view_product(self):
        """View the linked product"""
        self.ensure_one()
        if not self.product_template_id:
            raise UserError(_("No product linked to this scraped item"))
        
        return {
            'type': 'ir.actions.act_window',
            'name': 'Linked Product',
            'res_model': 'product.template',
            'res_id': self.product_template_id.id,
            'view_mode': 'form',
            'target': 'current'
        }
    
    def action_scrape_detailed_product(self):
        """Scrape detailed product information, images, and reviews from product page"""
        self.ensure_one()
        
        if not self.url:
            raise UserError(_("No product URL available for detailed scraping"))
        
        try:
            # Import scraper service functions
            from .scraper_service import scrape_product_detail, fetch_image_as_base64
            
            # Determine site type from URL
            site = 'other'
            if 'jumia' in self.url.lower():
                site = 'jumia'
            elif 'amazon' in self.url.lower():
                site = 'amazon'
            elif 'ebay' in self.url.lower():
                site = 'ebay'
            elif 'aliexpress' in self.url.lower():
                site = 'aliexpress'
            
            # Scrape detailed product information
            product_data = scrape_product_detail(site, self.url)
            
            if not product_data:
                raise UserError(_("Failed to scrape detailed product information"))
            
            # Update scraped product with detailed information
            update_vals = {}
            
            if product_data.get('brand') and not self.brand:
                update_vals['brand'] = product_data['brand']
            
            if product_data.get('description'):
                update_vals['description'] = product_data['description']
                
            if product_data.get('category'):
                update_vals['category'] = product_data['category']
                
            if product_data.get('specifications'):
                update_vals['specifications'] = json.dumps(product_data['specifications'])
            
            # Download and update image if better quality available
            if product_data.get('image') and product_data['image'] != self.image_url:
                try:
                    image_b64 = fetch_image_as_base64(product_data['image'])
                    if image_b64:
                        update_vals['image'] = image_b64
                        update_vals['image_url'] = product_data['image']
                except Exception as e:
                    _logger.warning(f"Failed to download detailed image: {e}")
            
            # Handle reviews data
            reviews_created = 0
            if product_data.get('reviews'):
                # Store reviews data as JSON
                update_vals['reviews_data'] = json.dumps(product_data['reviews'])
                
                # Calculate average rating and total reviews
                reviews = product_data['reviews']
                if reviews:
                    ratings = [r.get('rating', 0) for r in reviews if r.get('rating')]
                    if ratings:
                        update_vals['average_rating'] = sum(ratings) / len(ratings)
                    update_vals['total_reviews'] = len(reviews)
                    
                    # Create individual review records
                    for review_data in reviews:
                        if review_data.get('content') or review_data.get('title'):
                            review_vals = {
                                'scraped_product_id': self.id,
                                'reviewer_name': review_data.get('reviewer_name', ''),
                                'rating': review_data.get('rating', 0.0),
                                'title': review_data.get('title', ''),
                                'content': review_data.get('content', ''),
                                'source_url': self.url,
                                'raw_data': json.dumps(review_data)
                            }
                            
                            # Parse review date if available
                            if review_data.get('date'):
                                try:
                                    from datetime import datetime
                                    if isinstance(review_data['date'], str):
                                        # Try to parse common date formats
                                        for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y']:
                                            try:
                                                review_vals['review_date'] = datetime.strptime(review_data['date'], fmt).date()
                                                break
                                            except ValueError:
                                                continue
                                except Exception:
                                    pass
                            
                            if review_data.get('verified_purchase'):
                                review_vals['verified_purchase'] = review_data['verified_purchase']
                            
                            if review_data.get('helpful_count'):
                                review_vals['helpful_count'] = review_data['helpful_count']
                            
                            self.env['ecom.scraped.product.review'].create(review_vals)
                            reviews_created += 1
            
            # Update the record
            if update_vals:
                self.write(update_vals)
            
            # Show success message
            message = _("Detailed product information scraped successfully!")
            if reviews_created > 0:
                message += _(" %d reviews were also scraped.") % reviews_created
                
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _("Success"),
                    'message': message,
                    'type': 'success',
                    'sticky': False,
                }
            }
            
        except Exception as e:
            _logger.error(f"Error scraping detailed product: {e}")
            raise UserError(_(f"Failed to scrape detailed product information: {str(e)}"))
    
    def action_publish_to_connector(self):
        """Publish scraped product to YouCan or Shopify connector"""
        self.ensure_one()
        
        # Check if product is processed (has linked Odoo product)
        if not self.product_template_id:
            # Create product first
            self.action_create_product()
        
        # Open wizard to select connector and publish
        return {
            'type': 'ir.actions.act_window',
            'name': 'Publish to Connector',
            'res_model': 'ecom.add.connector.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_product_ids': [(6, 0, [self.product_template_id.id])],
                'default_mode': 'link',
            }
        }


class EcomScrapedProductReview(models.Model):
    _name = 'ecom.scraped.product.review'
    _description = 'Scraped Product Review'
    _order = 'create_date desc'
    
    # Relations
    scraped_product_id = fields.Many2one('ecom.scraped.product', string='Scraped Product', required=True, ondelete='cascade')
    
    # Review data
    reviewer_name = fields.Char('Reviewer Name')
    rating = fields.Float('Rating')
    title = fields.Char('Review Title')
    content = fields.Text('Review Content')
    review_date = fields.Date('Review Date')
    verified_purchase = fields.Boolean('Verified Purchase')
    helpful_count = fields.Integer('Helpful Count')
    
    # Metadata
    source_url = fields.Char('Source URL')
    raw_data = fields.Text('Raw Review Data (JSON)')