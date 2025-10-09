# -*- coding: utf-8 -*-
import base64
import json
import logging
from unittest.mock import patch, MagicMock
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class TestImageIngestion(TransactionCase):
    """Test product image ingestion from Shopify and YouCan webhooks"""
    
    def setUp(self):
        super().setUp()
        
        # Create test connector
        self.connector = self.env['ecom.connector'].create({
            'name': 'Test Connector',
            'platform': 'shopify',
            'shop_url': 'test-shop.myshopify.com',
            'access_token': 'test_token',
            'webhook_secret': 'test_secret'
        })
        
        # Sample image data (1x1 pixel PNG)
        self.sample_image_b64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
        
    def test_shopify_product_with_image(self):
        """Test creating product from Shopify payload with image"""
        
        shopify_payload = {
            'id': 12345,
            'title': 'Test Product with Image',
            'variants': [{
                'id': 67890,
                'price': '29.99',
                'inventory_quantity': 10
            }],
            'images': [{
                'id': 111,
                'src': 'https://cdn.shopify.com/test-image.jpg',
                'position': 1
            }]
        }
        
        # Mock the image download
        with patch('requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = base64.b64decode(self.sample_image_b64)
            mock_get.return_value = mock_response
            
            # Create product from Shopify
            product = self.env['ecom.product'].create_from_shopify(self.connector, shopify_payload)
            
            # Verify product creation
            self.assertEqual(product.name, 'Test Product with Image')
            self.assertEqual(product.external_id, '12345')
            self.assertEqual(product.platform, 'shopify')
            self.assertEqual(product.image_url, 'https://cdn.shopify.com/test-image.jpg')
            self.assertTrue(product.image)  # Image should be stored
            
    def test_youcan_product_with_image(self):
        """Test creating product from YouCan payload with image"""
        
        # Update connector for YouCan
        self.connector.platform = 'youcan'
        
        youcan_payload = {
            'id': 54321,
            'name': 'Test YouCan Product',
            'price': 45.00,
            'quantity': 5,
            'images': [{
                'id': 222,
                'url': 'https://youcan.shop/test-image.png',
                'is_main': True
            }]
        }
        
        # Mock the image download
        with patch('requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = base64.b64decode(self.sample_image_b64)
            mock_get.return_value = mock_response
            
            # Create product from YouCan
            product = self.env['ecom.product'].create_from_youcan(self.connector, youcan_payload)
            
            # Verify product creation
            self.assertEqual(product.name, 'Test YouCan Product')
            self.assertEqual(product.external_id, '54321')
            self.assertEqual(product.platform, 'youcan')
            self.assertEqual(product.image_url, 'https://youcan.shop/test-image.png')
            self.assertTrue(product.image)  # Image should be stored
            
    def test_product_without_image(self):
        """Test creating product without image (should not fail)"""
        
        shopify_payload = {
            'id': 99999,
            'title': 'Product Without Image',
            'variants': [{
                'id': 88888,
                'price': '19.99',
                'inventory_quantity': 3
            }],
            'images': []  # No images
        }
        
        # Create product from Shopify without image
        product = self.env['ecom.product'].create_from_shopify(self.connector, shopify_payload)
        
        # Verify product creation
        self.assertEqual(product.name, 'Product Without Image')
        self.assertEqual(product.external_id, '99999')
        self.assertFalse(product.image)  # No image should be stored
        self.assertFalse(product.image_url)  # No image URL
        
    def test_image_download_failure(self):
        """Test handling of image download failure"""
        
        shopify_payload = {
            'id': 77777,
            'title': 'Product with Bad Image',
            'variants': [{
                'id': 66666,
                'price': '39.99',
                'inventory_quantity': 7
            }],
            'images': [{
                'id': 333,
                'src': 'https://invalid-url.com/bad-image.jpg',
                'position': 1
            }]
        }
        
        # Mock failed image download
        with patch('requests.get') as mock_get:
            mock_get.side_effect = Exception('Network error')
            
            # Create product (should not fail even if image download fails)
            product = self.env['ecom.product'].create_from_shopify(self.connector, shopify_payload)
            
            # Verify product creation (without image)
            self.assertEqual(product.name, 'Product with Bad Image')
            self.assertEqual(product.external_id, '77777')
            self.assertFalse(product.image)  # No image due to download failure
            self.assertEqual(product.image_url, 'https://invalid-url.com/bad-image.jpg')  # URL still stored
            
    def test_webhook_image_processing(self):
        """Test image processing through webhook endpoints"""
        
        # Test Shopify webhook
        shopify_webhook_data = {
            'id': 11111,
            'title': 'Webhook Product',
            'variants': [{
                'id': 22222,
                'price': '25.00',
                'inventory_quantity': 15
            }],
            'images': [{
                'id': 444,
                'src': 'https://cdn.shopify.com/webhook-image.jpg',
                'position': 1
            }]
        }
        
        # Mock the image download
        with patch('requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = base64.b64decode(self.sample_image_b64)
            mock_get.return_value = mock_response
            
            # Process webhook
            product = self.env['ecom.product'].create_or_update_from_webhook(
                self.connector, shopify_webhook_data, 'shopify'
            )
            
            # Verify webhook processing
            self.assertEqual(product.name, 'Webhook Product')
            self.assertEqual(product.image_url, 'https://cdn.shopify.com/webhook-image.jpg')
            self.assertTrue(product.image)
            
    def test_image_url_field_in_views(self):
        """Test that image_url field is properly accessible"""
        
        # Create a product with image URL
        product = self.env['ecom.product'].create({
            'name': 'Test Product',
            'platform': 'shopify',
            'external_id': '12345',
            'connector_id': self.connector.id,
            'list_price': 29.99,
            'image_url': 'https://example.com/test-image.jpg'
        })
        
        # Verify field is accessible
        self.assertEqual(product.image_url, 'https://example.com/test-image.jpg')
        
        # Test field update
        product.image_url = 'https://example.com/updated-image.jpg'
        self.assertEqual(product.image_url, 'https://example.com/updated-image.jpg')