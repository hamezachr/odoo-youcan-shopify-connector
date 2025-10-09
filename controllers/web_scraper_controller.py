# -*- coding: utf-8 -*-

import json
import logging
from odoo import http
from odoo.http import request
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class WebScraperController(http.Controller):
    """Controller for handling web scraper AJAX requests"""

    @http.route('/ecommerce_connector/scraper/start', type='json', auth='user', methods=['POST'])
    def start_scraping(self, scraper_id):
        """Start scraping process for a given scraper ID"""
        try:
            scraper = request.env['ecom.web.scraper'].browse(int(scraper_id))
            if not scraper.exists():
                return {'error': 'Scraper not found'}
            
            # Start scraping in background
            scraper.start_scraping()
            
            return {
                'success': True,
                'message': 'Scraping started successfully',
                'scraper_id': scraper_id,
                'state': scraper.state
            }
        except Exception as e:
            _logger.error("Error starting scraper: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/training/publish_shopify', type='json', auth='user', methods=['POST'])
    def publish_training_product_to_shopify(self, product_data, connector_id):
        """Publish training JSON product to Shopify"""
        try:
            # Get the Shopify connector
            connector = request.env['ecom.connector'].browse(int(connector_id))
            if not connector.exists():
                return {'error': 'Connector not found'}
            
            if connector.platform != 'shopify':
                return {'error': 'Connector is not a Shopify connector'}
            
            # Create ecom.product record from training data
            ecom_product = request.env['ecom.product'].create({
                'name': product_data.get('title', 'Untitled Product'),
                'connector_id': connector.id,
                'list_price': float(product_data.get('price', '0').replace('$', '').replace(',', '') or 0),
                'quantity_on_hand': int(product_data.get('stock', 0) or 0),
                'active': True,
                'image_url': product_data.get('image'),
                'description': product_data.get('description', ''),
                'brand': product_data.get('brand', ''),
                'sku': product_data.get('sku', ''),
            })
            
            # Push to Shopify using the real method
            ecom_product._push_to_shopify()
            
            return {
                'success': True,
                'message': f'Product "{ecom_product.name}" published to Shopify successfully',
                'external_id': ecom_product.external_id,
                'ecom_product_id': ecom_product.id
            }
            
        except Exception as e:
            _logger.error("Error publishing to Shopify: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/training/publish_youcan', type='json', auth='user', methods=['POST'])
    def publish_training_product_to_youcan(self, product_data, connector_id):
        """Publish training JSON product to YouCan"""
        try:
            # Get the YouCan connector
            connector = request.env['ecom.connector'].browse(int(connector_id))
            if not connector.exists():
                return {'error': 'Connector not found'}
            
            if connector.platform != 'youcan':
                return {'error': 'Connector is not a YouCan connector'}
            
            # Create ecom.product record from training data
            ecom_product = request.env['ecom.product'].create({
                'name': product_data.get('title', 'Untitled Product'),
                'connector_id': connector.id,
                'list_price': float(product_data.get('price', '0').replace('$', '').replace(',', '') or 0),
                'quantity_on_hand': int(product_data.get('stock', 0) or 0),
                'active': True,
                'image_url': product_data.get('image'),
                'description': product_data.get('description', ''),
                'brand': product_data.get('brand', ''),
                'sku': product_data.get('sku', ''),
            })
            
            # Push to YouCan using the connector's push method
            ecom_product._push_to_youcan()
            
            return {
                'success': True,
                'message': f'Product "{ecom_product.name}" published to YouCan successfully',
                'external_id': ecom_product.external_id,
                'ecom_product_id': ecom_product.id
            }
            
        except Exception as e:
            _logger.error("Error publishing to YouCan: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/training/get_connectors', type='json', auth='user', methods=['POST'])
    def get_available_connectors(self):
        """Get list of available connectors for publishing"""
        try:
            connectors = request.env['ecom.connector'].search([
                ('state', '=', 'connected'),
                ('platform', 'in', ['shopify', 'youcan'])
            ])
            
            connector_data = []
            for connector in connectors:
                connector_data.append({
                    'id': connector.id,
                    'name': connector.name,
                    'platform': connector.platform,
                    'shop_domain': connector.shop_domain if connector.platform == 'shopify' else None
                })
            
            return {
                'success': True,
                'connectors': connector_data
            }
            
        except Exception as e:
            _logger.error("Error getting connectors: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/scraper/status', type='json', auth='user', methods=['POST'])
    def get_scraper_status(self, scraper_id):
        """Get current status of a scraper"""
        try:
            scraper = request.env['ecom.web.scraper'].browse(int(scraper_id))
            if not scraper.exists():
                return {'error': 'Scraper not found'}
            
            return {
                'success': True,
                'scraper_id': scraper_id,
                'state': scraper.state,
                'progress': scraper.progress,
                'scraped_products_count': scraper.scraped_products_count,
                'classification': scraper.classification,
                'confidence_score': scraper.confidence_score,
                'error_message': scraper.error_message,
                'scraping_started_at': scraper.scraping_started_at.isoformat() if scraper.scraping_started_at else None,
                'scraping_completed_at': scraper.scraping_completed_at.isoformat() if scraper.scraping_completed_at else None
            }
        except Exception as e:
            _logger.error("Error getting scraper status: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/scraper/reset', type='json', auth='user', methods=['POST'])
    def reset_scraper(self, scraper_id):
        """Reset scraper to initial state"""
        try:
            scraper = request.env['ecom.web.scraper'].browse(int(scraper_id))
            if not scraper.exists():
                return {'error': 'Scraper not found'}
            
            scraper.reset_scraper()
            
            return {
                'success': True,
                'message': 'Scraper reset successfully',
                'scraper_id': scraper_id,
                'state': scraper.state
            }
        except Exception as e:
            _logger.error("Error resetting scraper: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/scraper/validate_url', type='json', auth='user', methods=['POST'])
    def validate_url(self, url):
        """Validate URL and check robots.txt compliance"""
        try:
            # Basic URL validation
            if not url or not url.startswith(('http://', 'https://')):
                return {'error': 'Invalid URL format'}
            
            # Check robots.txt compliance if app4 is available
            try:
                from ..app4 import is_allowed_by_robots
                is_allowed = is_allowed_by_robots(url)
                robots_message = "URL is allowed by robots.txt" if is_allowed else "URL is disallowed by robots.txt"
            except ImportError:
                is_allowed = True
                robots_message = "Robots.txt check not available (app4.py not found)"
            
            return {
                'success': True,
                'url': url,
                'is_allowed': is_allowed,
                'robots_message': robots_message
            }
        except Exception as e:
            _logger.error("Error validating URL: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/scraper/products', type='json', auth='user', methods=['POST'])
    def get_scraped_products(self, scraper_id, limit=20, offset=0):
        """Get scraped products for a given scraper"""
        try:
            scraper = request.env['ecom.web.scraper'].browse(int(scraper_id))
            if not scraper.exists():
                return {'error': 'Scraper not found'}
            
            products = request.env['ecom.scraped.product'].search([
                ('scraper_id', '=', scraper.id)
            ], limit=limit, offset=offset, order='create_date desc')
            
            product_data = []
            for product in products:
                product_data.append({
                    'id': product.id,
                    'name': product.name,
                    'price': product.price,
                    'currency': product.currency,
                    'brand': product.brand,
                    'image_url': product.image_url,
                    'rating': product.rating,
                    'availability': product.availability,
                    'sku': product.sku,
                    'url': product.url,
                    'odoo_product_id': product.odoo_product_id.id if product.odoo_product_id else None,
                    'create_date': product.create_date.isoformat() if product.create_date else None
                })
            
            total_count = request.env['ecom.scraped.product'].search_count([
                ('scraper_id', '=', scraper.id)
            ])
            
            return {
                'success': True,
                'products': product_data,
                'total_count': total_count,
                'limit': limit,
                'offset': offset
            }
        except Exception as e:
            _logger.error("Error getting scraped products: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/scraper/create_product', type='json', auth='user', methods=['POST'])
    def create_odoo_product(self, scraped_product_id):
        """Create Odoo product from scraped product data"""
        try:
            scraped_product = request.env['ecom.scraped.product'].browse(int(scraped_product_id))
            if not scraped_product.exists():
                return {'error': 'Scraped product not found'}
            
            if scraped_product.odoo_product_id:
                return {'error': 'Product already created'}
            
            # Create Odoo product
            odoo_product = scraped_product.create_odoo_product()
            
            return {
                'success': True,
                'message': 'Product created successfully',
                'product_id': odoo_product.id,
                'product_name': odoo_product.name
            }
        except Exception as e:
            _logger.error("Error creating Odoo product: %s", str(e))
            return {'error': str(e)}

    @http.route('/ecommerce_connector/scraper/bulk_create_products', type='json', auth='user', methods=['POST'])
    def bulk_create_products(self, scraper_id, product_ids=None):
        """Bulk create Odoo products from scraped data"""
        try:
            scraper = request.env['ecom.web.scraper'].browse(int(scraper_id))
            if not scraper.exists():
                return {'error': 'Scraper not found'}
            
            # Get products to create
            domain = [('scraper_id', '=', scraper.id), ('odoo_product_id', '=', False)]
            if product_ids:
                domain.append(('id', 'in', product_ids))
            
            scraped_products = request.env['ecom.scraped.product'].search(domain)
            
            created_products = []
            errors = []
            
            for scraped_product in scraped_products:
                try:
                    odoo_product = scraped_product.create_odoo_product()
                    created_products.append({
                        'scraped_id': scraped_product.id,
                        'product_id': odoo_product.id,
                        'product_name': odoo_product.name
                    })
                except Exception as e:
                    errors.append({
                        'scraped_id': scraped_product.id,
                        'product_name': scraped_product.name,
                        'error': str(e)
                    })
            
            return {
                'success': True,
                'created_count': len(created_products),
                'error_count': len(errors),
                'created_products': created_products,
                'errors': errors
            }
        except Exception as e:
            _logger.error("Error bulk creating products: %s", str(e))
            return {'error': str(e)}