# -*- coding: utf-8 -*-
import unittest
from unittest.mock import Mock, patch, MagicMock
import base64
import json

class TestYouCanImageUpload(unittest.TestCase):
    """Test YouCan product creation with image upload functionality"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Mock connector
        self.mock_connector = Mock()
        self.mock_connector.platform = 'youcan'
        self.mock_connector.access_token = 'test_token'
        self.mock_connector.name = 'Test YouCan Connector'
        
        # Mock product
        self.mock_product = Mock()
        self.mock_product.id = 123
        self.mock_product.name = 'Test Product'
        self.mock_product.list_price = 29.99
        self.mock_product.connector_id = self.mock_connector
        self.mock_product.image_url = 'https://example.com/image.jpg'
        
        # Sample base64 image data (1x1 pixel PNG)
        self.sample_base64_image = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='
        self.mock_product.image = self.sample_base64_image
        
        # Mock product_id
        self.mock_product.product_id = Mock()
        self.mock_product.product_id.default_code = 'TEST-SKU'
        self.mock_product.product_id.description_sale = 'Test description'
        
    @patch('addons.ecommerce_connector.models.product.logging.getLogger')
    def test_prepare_youcan_images_with_url_and_binary(self, mock_logger):
        """Test image preparation with both URL and binary images"""
        from addons.ecommerce_connector.models.product import EcomProduct
        
        # Mock the media upload method
        self.mock_connector._upload_youcan_media = Mock(return_value='https://youcan.com/uploaded_image.jpg')
        
        # Create product instance with mocked methods
        product = EcomProduct()
        product.id = self.mock_product.id
        product.image_url = self.mock_product.image_url
        product.image = self.mock_product.image
        
        # Test the image preparation method
        images = product._prepare_youcan_images(self.mock_connector)
        
        # Verify results
        self.assertEqual(len(images), 2)  # URL + uploaded binary
        self.assertIn({'url': 'https://example.com/image.jpg'}, images)
        self.assertIn({'url': 'https://youcan.com/uploaded_image.jpg'}, images)
        
        # Verify media upload was called
        self.mock_connector._upload_youcan_media.assert_called_once_with(
            self.sample_base64_image, 'product_123_image.jpg'
        )
    
    @patch('addons.ecommerce_connector.models.product.logging.getLogger')
    def test_prepare_youcan_images_binary_only(self, mock_logger):
        """Test image preparation with only binary images"""
        from addons.ecommerce_connector.models.product import EcomProduct
        
        # Mock the media upload method
        self.mock_connector._upload_youcan_media = Mock(return_value='media_id_123')
        
        # Create product instance without URL
        product = EcomProduct()
        product.id = self.mock_product.id
        product.image_url = None
        product.image = self.mock_product.image
        
        # Test the image preparation method
        images = product._prepare_youcan_images(self.mock_connector)
        
        # Verify results
        self.assertEqual(len(images), 1)
        self.assertIn({'id': 'media_id_123'}, images)
        
    @patch('addons.ecommerce_connector.models.product.logging.getLogger')
    def test_prepare_youcan_images_no_images(self, mock_logger):
        """Test image preparation with no images"""
        from addons.ecommerce_connector.models.product import EcomProduct
        
        # Create product instance without images
        product = EcomProduct()
        product.id = self.mock_product.id
        product.image_url = None
        product.image = None
        
        # Test the image preparation method
        images = product._prepare_youcan_images(self.mock_connector)
        
        # Verify results
        self.assertEqual(len(images), 0)
    
    @patch('addons.ecommerce_connector.models.product.logging.getLogger')
    def test_prepare_youcan_images_upload_failure(self, mock_logger):
        """Test image preparation when upload fails"""
        from addons.ecommerce_connector.models.product import EcomProduct
        
        # Mock the media upload method to raise exception
        self.mock_connector._upload_youcan_media = Mock(side_effect=Exception('Upload failed'))
        
        # Create product instance
        product = EcomProduct()
        product.id = self.mock_product.id
        product.image_url = None
        product.image = self.mock_product.image
        
        # Test the image preparation method
        images = product._prepare_youcan_images(self.mock_connector)
        
        # Verify results - should continue despite upload failure
        self.assertEqual(len(images), 0)
    
    def test_upload_youcan_media_success(self):
        """Test successful media upload to YouCan"""
        from addons.ecommerce_connector.models.mixin_youcan import YouCanMixin
        
        # Mock the API response
        mock_response = Mock()
        mock_response.json.return_value = {'url': 'https://youcan.com/media/uploaded_image.jpg'}
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            mixin = YouCanMixin()
            mixin.access_token = 'test_token'
            mixin.name = 'Test Connector'
            mixin._headers = Mock(return_value={'Authorization': 'Bearer test_token'})
            
            result = mixin._upload_youcan_media(self.sample_base64_image, 'test.jpg')
            
            self.assertEqual(result, 'https://youcan.com/media/uploaded_image.jpg')
            mock_post.assert_called_once()
    
    def test_upload_youcan_media_no_token(self):
        """Test media upload without access token"""
        from addons.ecommerce_connector.models.mixin_youcan import YouCanMixin
        from odoo.exceptions import UserError
        
        mixin = YouCanMixin()
        mixin.access_token = None
        mixin.name = 'Test Connector'
        
        with self.assertRaises(UserError) as context:
            mixin._upload_youcan_media(self.sample_base64_image)
        
        self.assertIn('n\'est pas autorisé', str(context.exception))
    
    def test_upload_youcan_media_empty_image(self):
        """Test media upload with empty image data"""
        from addons.ecommerce_connector.models.mixin_youcan import YouCanMixin
        from odoo.exceptions import UserError
        
        mixin = YouCanMixin()
        mixin.access_token = 'test_token'
        mixin.name = 'Test Connector'
        
        with self.assertRaises(UserError) as context:
            mixin._upload_youcan_media('')
        
        self.assertIn('Image data is required', str(context.exception))
    
    @patch('addons.ecommerce_connector.models.product.fields.Datetime.now')
    def test_push_to_youcan_with_images(self, mock_now):
        """Test complete product push with images"""
        from addons.ecommerce_connector.models.product import EcomProduct
        
        mock_now.return_value = '2023-01-01 12:00:00'
        
        # Mock the API call
        self.mock_connector._youcan_api_call = Mock(return_value={'id': 'youcan_product_123'})
        
        # Create product instance
        product = EcomProduct()
        product.id = self.mock_product.id
        product.name = self.mock_product.name
        product.list_price = self.mock_product.list_price
        product.connector_id = self.mock_connector
        product.image_url = self.mock_product.image_url
        product.image = self.mock_product.image
        product.product_id = self.mock_product.product_id
        product.write = Mock()
        
        # Mock image preparation
        product._prepare_youcan_images = Mock(return_value=[
            {'url': 'https://example.com/image.jpg'},
            {'url': 'https://youcan.com/uploaded_image.jpg'}
        ])
        
        # Test the push method
        product._push_to_youcan()
        
        # Verify API call
        expected_payload = {
            'name': 'Test Product',
            'price': 29.99,
            'has_variants': False,
            'sku': 'TEST-SKU',
            'description': 'Test description',
            'images': [
                {'url': 'https://example.com/image.jpg'},
                {'url': 'https://youcan.com/uploaded_image.jpg'}
            ]
        }
        
        self.mock_connector._youcan_api_call.assert_called_once_with('POST', 'products', expected_payload)
        
        # Verify product update
        product.write.assert_called_once_with({
            'external_id': 'youcan_product_123',
            'is_pushed': True,
            'push_date': '2023-01-01 12:00:00',
        })

if __name__ == '__main__':
    unittest.main()