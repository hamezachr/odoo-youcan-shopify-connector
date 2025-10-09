# -*- coding: utf-8 -*-

import json
import html
import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class EcomWebScraperCards(models.Model):
    _inherit = 'ecom.web.scraper'
    
    training_cards_html = fields.Text(
        string='Training Product Cards',
        compute='_compute_training_cards_html',
        store=False,
        help="HTML representation of products from training JSON data"
    )
    
    @api.depends('training_json_output')
    def _compute_training_cards_html(self):
        """Generate HTML product cards from training JSON data"""
        for record in self:
            if not record.training_json_output:
                record.training_cards_html = record._get_empty_state_html()
                continue
                
            try:
                # Parse the JSON data
                training_data = json.loads(record.training_json_output)
                
                # Extract products from the data structure
                products = []
                data_section = training_data.get('data', {})
                
                if data_section.get('type') == 'ecommerce_category' and 'products' in data_section:
                    products = data_section.get('products', [])
                elif data_section.get('type') == 'product_page':
                    # Single product page - create a list with one product
                    products = [{
                        'title': data_section.get('title', ''),
                        'price': data_section.get('price'),
                        'currency': data_section.get('currency', ''),
                        'brand': data_section.get('brand', ''),
                        'image_url': data_section.get('image_url', ''),
                        'rating': data_section.get('rating'),
                        'url': training_data.get('url', '')
                    }]
                
                if not products:
                    record.training_cards_html = record._get_no_products_html()
                    continue
                
                # Generate HTML cards
                record.training_cards_html = record._generate_product_cards_html(products)
                
            except (json.JSONDecodeError, Exception) as e:
                _logger.warning(f"Error parsing training JSON for scraper {record.id}: {e}")
                record.training_cards_html = record._get_error_state_html(str(e))
    
    def _generate_product_cards_html(self, products):
        """Generate HTML grid of product cards"""
        cards_html = []
        
        # Container styles
        container_style = (
            "display: grid; "
            # "grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); "
            "gap: 20px; "
            "padding: 20px; "
            "background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); "
            "border-radius: 15px; "
            "margin: 10px 0;"
        )
        
        cards_html.append(f'<div style="{container_style}">')
        
        for product in products:
            card_html = self._generate_single_card_html(product)
            cards_html.append(card_html)
        
        cards_html.append('</div>')
        
        return ''.join(cards_html)
    
    def _generate_single_card_html(self, product):
        """Generate HTML for a single product card"""
        # Safely extract and escape product data
        title = html.escape(str(product.get('title', 'Untitled Product')))
        price = product.get('price')
        currency = html.escape(str(product.get('currency', '')))
        brand = html.escape(str(product.get('brand', '')))
        image_url = product.get('image_url', '')
        rating = product.get('rating')
        product_url = product.get('url', '')
        
        # Format price
        if price is not None:
            try:
                price_display = f"{currency} {float(price):.2f}" if currency else f"${float(price):.2f}"
            except (ValueError, TypeError):
                price_display = "Price N/A"
        else:
            price_display = "Price N/A"
        
        # Generate star rating
        star_rating_html = self._generate_star_rating(rating)
        
        # Card styles
        card_style = (
            "background: white; "
            "border-radius: 12px; "
            "box-shadow: 0 4px 15px rgba(0,0,0,0.1); "
            "overflow: hidden; "
            "transition: transform 0.3s ease, box-shadow 0.3s ease; "
            "display: flex; "
            "flex-direction: column; "
            "height: 100%;"
        )
        
        # Image styles
        image_style = (
            "width: 100%; "
            "height: 200px; "
            "object-fit: cover; "
            "background: #f8f9fa;"
        )
        
        # Content styles
        content_style = (
            "padding: 15px; "
            "display: flex; "
            "flex-direction: column; "
            "flex-grow: 1;"
        )
        
        # Title styles (2-line clamp)
        title_style = (
            "font-size: 14px; "
            "font-weight: 600; "
            "color: #333; "
            "margin: 0 0 10px 0; "
            "line-height: 1.4; "
            "display: -webkit-box; "
            "-webkit-line-clamp: 2; "
            "-webkit-box-orient: vertical; "
            "overflow: hidden; "
            "text-overflow: ellipsis; "
            "min-height: 2.8em;"
        )
        
        # Price styles
        price_style = (
            "font-size: 16px; "
            "font-weight: 700; "
            "color: #28a745; "
            "margin: 5px 0;"
        )
        
        # Brand badge styles
        brand_style = (
            "display: inline-block; "
            "background: #6c757d; "
            "color: white; "
            "padding: 2px 8px; "
            "border-radius: 12px; "
            "font-size: 11px; "
            "font-weight: 500; "
            "margin: 5px 0;"
        )
        
        # Button styles
        button_style = (
            "background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); "
            "color: white; "
            "border: none; "
            "padding: 8px 16px; "
            "border-radius: 6px; "
            "font-size: 12px; "
            "font-weight: 600; "
            "text-decoration: none; "
            "text-align: center; "
            "display: inline-block; "
            "margin-top: auto; "
            "transition: opacity 0.3s ease;"
        )
        
        # Build the card HTML
        card_parts = []
        card_parts.append(f'<div style="{card_style}">')
        
        # Image section
        if image_url:
            # Escape the image URL for safety but allow it to be used as src
            safe_image_url = html.escape(image_url)
            card_parts.append(f'<img src="{safe_image_url}" alt="Product Image" style="{image_style}" onerror="this.style.display=\'none\';"/>')
        else:
            # Placeholder image
            placeholder_style = image_style + "display: flex; align-items: center; justify-content: center; background: #e9ecef; color: #6c757d; font-size: 14px;"
            card_parts.append(f'<div style="{placeholder_style}">No Image</div>')
        
        # Content section
        card_parts.append(f'<div style="{content_style}">')
        
        # Title
        card_parts.append(f'<h3 style="{title_style}">{title}</h3>')
        
        # Price
        card_parts.append(f'<div style="{price_style}">{html.escape(price_display)}</div>')
        
        # Brand badge (if present)
        if brand and brand.strip():
            card_parts.append(f'<span style="{brand_style}">{brand}</span>')
        
        # Star rating
        if star_rating_html:
            card_parts.append(star_rating_html)
        
        # View Product button
        if product_url:
            safe_url = html.escape(product_url)
            card_parts.append(f'<a href="{safe_url}" target="_blank" style="{button_style}">View Product</a>')
        
        card_parts.append('</div>')  # Close content
        card_parts.append('</div>')  # Close card
        
        return ''.join(card_parts)
    
    def _generate_star_rating(self, rating):
        """Generate star rating HTML"""
        if rating is None:
            return ''
        
        try:
            rating_float = float(rating)
            if rating_float < 0 or rating_float > 5:
                return ''
        except (ValueError, TypeError):
            return ''
        
        # Container styles
        rating_style = (
            "display: flex; "
            "align-items: center; "
            "gap: 5px; "
            "margin: 8px 0; "
            "font-size: 14px;"
        )
        
        stars_style = (
            "color: #ffc107; "
            "font-size: 16px;"
        )
        
        rating_text_style = (
            "color: #6c757d; "
            "font-size: 12px; "
            "font-weight: 500;"
        )
        
        # Generate stars
        full_stars = int(rating_float)
        has_half_star = (rating_float - full_stars) >= 0.5
        empty_stars = 5 - full_stars - (1 if has_half_star else 0)
        
        stars_html = []
        
        # Full stars
        for _ in range(full_stars):
            stars_html.append('★')
        
        # Half star (using a different character)
        if has_half_star:
            stars_html.append('☆')
        
        # Empty stars
        for _ in range(empty_stars):
            stars_html.append('☆')
        
        stars_display = ''.join(stars_html)
        rating_display = f"({rating_float:.1f})"
        
        return f'<div style="{rating_style}"><span style="{stars_style}">{stars_display}</span><span style="{rating_text_style}">{html.escape(rating_display)}</span></div>'
    
    def _get_empty_state_html(self):
        """HTML for when no training JSON data is available"""
        style = (
            "text-align: center; "
            "padding: 40px 20px; "
            "background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); "
            "border-radius: 15px; "
            "color: #6c757d; "
            "margin: 10px 0;"
        )
        
        return f'''
        <div style="{style}">
            <div style="font-size: 48px; margin-bottom: 15px; opacity: 0.5;">📦</div>
            <h4 style="margin: 0 0 10px 0; color: #495057;">No Training Data Available</h4>
            <p style="margin: 0; font-size: 14px;">Start scraping to see product cards here</p>
        </div>
        '''
    
    def _get_no_products_html(self):
        """HTML for when JSON data exists but contains no products"""
        style = (
            "text-align: center; "
            "padding: 40px 20px; "
            "background: linear-gradient(135deg, #fff3cd 0%, #ffeaa7 100%); "
            "border-radius: 15px; "
            "color: #856404; "
            "margin: 10px 0;"
        )
        
        return f'''
        <div style="{style}">
            <div style="font-size: 48px; margin-bottom: 15px; opacity: 0.7;">🔍</div>
            <h4 style="margin: 0 0 10px 0; color: #856404;">No Products Found</h4>
            <p style="margin: 0; font-size: 14px;">The scraped data doesn't contain any product information</p>
        </div>
        '''
    
    def _get_error_state_html(self, error_message):
        """HTML for when there's an error parsing JSON data"""
        style = (
            "text-align: center; "
            "padding: 40px 20px; "
            "background: linear-gradient(135deg, #f8d7da 0%, #f5c6cb 100%); "
            "border-radius: 15px; "
            "color: #721c24; "
            "margin: 10px 0;"
        )
        
        safe_error = html.escape(str(error_message)[:200])  # Limit error message length
        
        return f'''
        <div style="{style}">
            <div style="font-size: 48px; margin-bottom: 15px; opacity: 0.7;">⚠️</div>
            <h4 style="margin: 0 0 10px 0; color: #721c24;">Error Parsing Data</h4>
            <p style="margin: 0; font-size: 12px; font-family: monospace; background: rgba(0,0,0,0.1); padding: 8px; border-radius: 4px;">{safe_error}</p>
        </div>
        '''