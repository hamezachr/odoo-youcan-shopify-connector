# -*- coding: utf-8 -*-

import base64
import logging
from unittest.mock import patch, MagicMock
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class TestShopifyImageUpload(TransactionCase):
    """Test Shopify product creation with image uploads"""
    
    def setUp(self):
        super().setUp()
        
        # Create a Shopify connector
        self.connector = self.env['ecom.connector'].create({
            'name': 'Test Shopify Connector',
            'platform': 'shopify',
            'shop_domain': 'test-shop.myshopify.com',
            'shop_token': 'test_token_123',
        })
        
        # Create a test product
        self.product = self.env['ecom.product'].create({
            'name': 'Test Product with Images',
            'platform': 'shopify',
            'connector_id': self.connector.id,
            'list_price': 29.99,
            'active': True,
            'image_url': 'https://example.com/test-image.jpg',
            'image': base64.b64encode(b'fake_image_data').decode('utf-8'),
        })
    
    def test_push_to_shopify_with_images(self):
        """Test successful product creation with image uploads"""
        # Mock successful product creation
        mock_product_response = {
            'product': {
                'id': 12345,
                'title': 'Test Product with Images',
                'status': 'active'
            }
        }
        
        # Mock successful image uploads
        mock_image_response = {
            'image': {
                'id': 67890,
                'src': 'https://cdn.shopify.com/uploaded-image.jpg'
            }
        }
        
        with patch.object(self.connector, '_shopify_api_call') as mock_api:
            # Configure mock to return different responses for different calls
            mock_api.side_effect = [
                mock_product_response,  # Product creation
                mock_image_response,    # URL image upload
                mock_image_response,    # Binary image upload
            ]
            
            # Execute the push
            self.product._push_to_shopify()
            
            # Verify product was updated
            self.assertEqual(self.product.external_id, '12345')
            self.assertTrue(self.product.is_pushed)
            self.assertIsNotNone(self.product.push_date)
            
            # Verify API calls were made correctly
            self.assertEqual(mock_api.call_count, 3)
            
            # Check product creation call
            product_call = mock_api.call_args_list[0]
            self.assertEqual(product_call[0][0], 'POST')  # method
            self.assertEqual(product_call[0][1], 'products.json')  # endpoint
            self.assertIn('product', product_call[0][2])  # data
            self.assertEqual(product_call[0][2]['product']['title'], 'Test Product with Images')
            
            # Check image upload calls
            url_image_call = mock_api.call_args_list[1]
            self.assertEqual(url_image_call[0][0], 'POST')
            self.assertEqual(url_image_call[0][1], 'products/12345/images.json')
            self.assertIn('src', url_image_call[0][2]['image'])
            
            binary_image_call = mock_api.call_args_list[2]
            self.assertEqual(binary_image_call[0][0], 'POST')
            self.assertEqual(binary_image_call[0][1], 'products/12345/images.json')
            self.assertIn('attachment', binary_image_call[0][2]['image'])
    
    def test_push_to_shopify_unauthorized(self):
        """Test error when connector is not authorized"""
        self.connector.shop_token = False
        
        with self.assertRaises(UserError) as cm:
            self.product._push_to_shopify()
        
        self.assertIn('n\'est pas autorisé', str(cm.exception))
    
    def test_push_to_shopify_wrong_platform(self):
        """Test error when connector is not Shopify"""
        self.connector.platform = 'youcan'
        
        with self.assertRaises(UserError) as cm:
            self.product._push_to_shopify()
        
        self.assertIn('doit être de type Shopify', str(cm.exception))
    
    def test_upload_shopify_images_url_only(self):
        """Test image upload with URL only"""
        # Remove binary image
        self.product.image = False
        
        mock_response = {
            'image': {
                'id': 67890,
                'src': 'https://cdn.shopify.com/uploaded-image.jpg'
            }
        }
        
        with patch.object(self.connector, '_shopify_api_call', return_value=mock_response) as mock_api:
            self.product._upload_shopify_images(self.connector, 12345)
            
            # Should only make one call for URL image
            self.assertEqual(mock_api.call_count, 1)
            call_args = mock_api.call_args_list[0]
            self.assertEqual(call_args[0][1], 'products/12345/images.json')
            self.assertIn('src', call_args[0][2]['image'])
            self.assertEqual(call_args[0][2]['image']['src'], 'https://example.com/test-image.jpg')
    
    def test_upload_shopify_images_binary_only(self):
        """Test image upload with binary data only"""
        # Remove URL image
        self.product.image_url = False
        
        mock_response = {
            'image': {
                'id': 67890,
                'src': 'https://cdn.shopify.com/uploaded-image.jpg'
            }
        }
        
        with patch.object(self.connector, '_shopify_api_call', return_value=mock_response) as mock_api:
            self.product._upload_shopify_images(self.connector, 12345)
            
            # Should only make one call for binary image
            self.assertEqual(mock_api.call_count, 1)
            call_args = mock_api.call_args_list[0]
            self.assertEqual(call_args[0][1], 'products/12345/images.json')
            self.assertIn('attachment', call_args[0][2]['image'])
            self.assertIn('filename', call_args[0][2]['image'])
    
    def test_upload_shopify_images_no_images(self):
        """Test image upload when no images are available"""
        # Remove all images
        self.product.image_url = False
        self.product.image = False
        
        with patch.object(self.connector, '_shopify_api_call') as mock_api:
            self.product._upload_shopify_images(self.connector, 12345)
            
            # Should not make any API calls
            self.assertEqual(mock_api.call_count, 0)