# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError
from unittest.mock import patch, MagicMock
import json


class TestPushToPlatform(TransactionCase):
    """Test cases for pushing products to remote platforms"""
    
    def setUp(self):
        super().setUp()
        
        # Create test connector
        self.connector = self.env['ecom.connector'].create({
            'name': 'Test Connector',
            'platform': 'youcan',
            'youcan_store_hash': 'test_store',
            'youcan_access_token': 'test_token',
        })
        
        # Create test product
        self.product = self.env['ecom.product'].create({
            'name': 'Test Product',
            'connector_id': self.connector.id,
            'list_price': 99.99,
            'quantity_on_hand': 10,
            'active': True,
        })
    
    def test_push_to_youcan_success(self):
        """Test successful push to YouCan platform"""
        # Mock API response
        mock_response = {'id': 12345, 'name': 'Test Product'}
        
        with patch.object(self.connector, '_youcan_api_call', return_value=mock_response):
            result = self.product.action_push_to_platform()
            
            # Verify product was updated
            self.assertEqual(self.product.external_id, '12345')
            self.assertTrue(self.product.is_pushed)
            self.assertIsNotNone(self.product.push_date)
            
            # Verify notification
            self.assertEqual(result['type'], 'ir.actions.client')
            self.assertEqual(result['tag'], 'display_notification')
    
    def test_push_to_shopify_success(self):
        """Test successful push to Shopify platform"""
        # Update connector to Shopify
        self.connector.platform = 'shopify'
        self.connector.shopify_shop_domain = 'test-shop.myshopify.com'
        self.connector.shopify_access_token = 'test_token'
        
        # Mock API response
        mock_response = {
            'product': {
                'id': 67890,
                'title': 'Test Product',
                'status': 'active'
            }
        }
        
        with patch.object(self.connector, '_shopify_api_call', return_value=mock_response):
            result = self.product.action_push_to_platform()
            
            # Verify product was updated
            self.assertEqual(self.product.external_id, '67890')
            self.assertTrue(self.product.is_pushed)
            self.assertIsNotNone(self.product.push_date)
    
    def test_push_already_pushed_product(self):
        """Test error when trying to push already pushed product"""
        # Mark product as already pushed
        self.product.external_id = '12345'
        self.product.is_pushed = True
        
        with self.assertRaises(UserError) as context:
            self.product.action_push_to_platform()
        
        self.assertIn('déjà été poussé', str(context.exception))
    
    def test_push_without_connector(self):
        """Test error when product has no connector"""
        # Remove connector
        self.product.connector_id = False
        
        with self.assertRaises(UserError) as context:
            self.product.action_push_to_platform()
        
        self.assertIn('Aucun connecteur', str(context.exception))
    
    def test_push_unsupported_platform(self):
        """Test error for unsupported platform"""
        # Set unsupported platform
        self.connector.platform = 'unsupported'
        
        with self.assertRaises(UserError) as context:
            self.product.action_push_to_platform()
        
        self.assertIn('non supportée', str(context.exception))
    
    def test_push_youcan_api_error(self):
        """Test handling of YouCan API errors"""
        # Mock API error
        with patch.object(self.connector, '_youcan_api_call', side_effect=Exception('API Error')):
            with self.assertRaises(UserError) as context:
                self.product.action_push_to_platform()
            
            self.assertIn('Erreur lors de la création', str(context.exception))
            # Verify product was not marked as pushed
            self.assertFalse(self.product.is_pushed)
            self.assertFalse(self.product.external_id)
    
    def test_push_shopify_api_error(self):
        """Test handling of Shopify API errors"""
        # Update connector to Shopify
        self.connector.platform = 'shopify'
        
        # Mock API error
        with patch.object(self.connector, '_shopify_api_call', side_effect=Exception('API Error')):
            with self.assertRaises(UserError) as context:
                self.product.action_push_to_platform()
            
            self.assertIn('Erreur lors de la création', str(context.exception))
            # Verify product was not marked as pushed
            self.assertFalse(self.product.is_pushed)
            self.assertFalse(self.product.external_id)
    
    def test_push_youcan_invalid_response(self):
        """Test handling of invalid YouCan API response"""
        # Mock invalid response (missing 'id')
        mock_response = {'name': 'Test Product'}
        
        with patch.object(self.connector, '_youcan_api_call', return_value=mock_response):
            with self.assertRaises(UserError) as context:
                self.product.action_push_to_platform()
            
            self.assertIn('Réponse invalide', str(context.exception))
    
    def test_push_shopify_invalid_response(self):
        """Test handling of invalid Shopify API response"""
        # Update connector to Shopify
        self.connector.platform = 'shopify'
        
        # Mock invalid response (missing 'product.id')
        mock_response = {'product': {'title': 'Test Product'}}
        
        with patch.object(self.connector, '_shopify_api_call', return_value=mock_response):
            with self.assertRaises(UserError) as context:
                self.product.action_push_to_platform()
            
            self.assertIn('Réponse invalide', str(context.exception))
    
    def test_push_with_image_url(self):
        """Test push with product image URL"""
        # Add image URL to product
        self.product.image_url = 'https://example.com/image.jpg'
        
        mock_response = {'id': 12345, 'name': 'Test Product'}
        
        with patch.object(self.connector, '_youcan_api_call', return_value=mock_response) as mock_post:
            self.product.action_push_to_platform()
            
            # Verify image was included in API call
            call_args = mock_post.call_args
            product_data = call_args[0][1]  # Second argument (data)
            self.assertIn('image', product_data)
            self.assertEqual(product_data['image']['url'], 'https://example.com/image.jpg')
    
    def test_push_with_linked_odoo_product(self):
        """Test push with linked Odoo product description"""
        # Create linked Odoo product
        odoo_product = self.env['product.product'].create({
            'name': 'Odoo Product',
            'description_sale': 'This is a great product!'
        })
        self.product.product_id = odoo_product
        
        mock_response = {'id': 12345, 'name': 'Test Product'}
        
        with patch.object(self.connector, '_youcan_api_call', return_value=mock_response) as mock_post:
            self.product.action_push_to_platform()
            
            # Verify description was included in API call
            call_args = mock_post.call_args
            product_data = call_args[0][2]  # Third argument (data) for _youcan_api_call
            self.assertIn('description', product_data)
            self.assertEqual(product_data['description'], 'This is a great product!')