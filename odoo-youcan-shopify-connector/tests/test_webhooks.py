# -*- coding: utf-8 -*-

import json
import hmac
import hashlib
import base64
from unittest.mock import patch
from odoo.tests.common import HttpCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestWebhooks(HttpCase):
    """
    Test webhook endpoints for Shopify and YouCan
    """

    def setUp(self):
        super().setUp()
        
        # Create test connector
        self.connector = self.env['ecom.connector'].create({
            'name': 'Test Connector',
            'platform': 'shopify',
            'shop_domain': 'test-shop.myshopify.com',
            'access_token': 'test_token_123',
            'webhook_secret': 'test_secret_456'
        })
        
        # Sample webhook payloads
        self.shopify_product_payload = {
            'id': 123456789,
            'title': 'Test Product',
            'handle': 'test-product',
            'status': 'active',
            'variants': [{
                'id': 987654321,
                'price': '29.99',
                'inventory_quantity': 100
            }]
        }
        
        self.youcan_product_payload = {
            'id': 123456789,
            'name': 'Test Product YouCan',
            'status': 'published',
            'price': 2999,  # in cents
            'stock_quantity': 50
        }
        
        self.shopify_order_payload = {
            'id': 555666777,
            'name': '#1001',
            'financial_status': 'paid',
            'fulfillment_status': 'unfulfilled',
            'total_price': '59.98',
            'currency': 'USD',
            'customer': {
                'first_name': 'John',
                'last_name': 'Doe'
            },
            'line_items': [{
                'product_id': 123456789,
                'variant_id': 987654321,
                'title': 'Test Product',
                'quantity': 2,
                'price': '29.99'
            }]
        }

    def _generate_shopify_signature(self, payload, secret):
        """
        Generate HMAC signature for Shopify webhook
        """
        payload_bytes = json.dumps(payload, separators=(',', ':')).encode('utf-8')
        signature = hmac.new(
            secret.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).digest()
        return base64.b64encode(signature).decode('utf-8')

    def _generate_youcan_signature(self, payload, secret):
        """
        Generate signature for YouCan webhook (simplified)
        """
        payload_str = json.dumps(payload, separators=(',', ':'))
        signature = hmac.new(
            secret.encode('utf-8'),
            payload_str.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return signature

    def test_shopify_product_webhook(self):
        """
        Test Shopify product webhook endpoint
        """
        url = '/ecommerce/webhook/shopify/products'
        payload = self.shopify_product_payload
        signature = self._generate_shopify_signature(payload, self.connector.webhook_secret)
        
        headers = {
            'X-Shopify-Hmac-Sha256': signature,
            'X-Shopify-Shop-Domain': self.connector.shop_domain,
            'Content-Type': 'application/json'
        }
        
        with patch('odoo.addons.ecommerce_connector.models.product.EcomProduct.create_or_update_from_webhook') as mock_create:
            mock_create.return_value = True
            
            response = self.url_open(
                url,
                data=json.dumps(payload),
                headers=headers
            )
            
            self.assertEqual(response.status_code, 200)
            mock_create.assert_called_once()

    def test_shopify_order_webhook(self):
        """
        Test Shopify order webhook endpoint
        """
        url = '/ecommerce/webhook/shopify/orders'
        payload = self.shopify_order_payload
        signature = self._generate_shopify_signature(payload, self.connector.webhook_secret)
        
        headers = {
            'X-Shopify-Hmac-Sha256': signature,
            'X-Shopify-Shop-Domain': self.connector.shop_domain,
            'Content-Type': 'application/json'
        }
        
        with patch('odoo.addons.ecommerce_connector.models.order.EcomOrder.create_or_update_from_webhook') as mock_create:
            mock_create.return_value = True
            
            response = self.url_open(
                url,
                data=json.dumps(payload),
                headers=headers
            )
            
            self.assertEqual(response.status_code, 200)
            mock_create.assert_called_once()

    def test_youcan_product_webhook(self):
        """
        Test YouCan product webhook endpoint
        """
        # Create YouCan connector
        youcan_connector = self.env['ecom.connector'].create({
            'name': 'Test YouCan Connector',
            'platform': 'youcan',
            'access_token': 'youcan_test_token',
            'webhook_secret': 'youcan_secret_123'
        })
        
        url = '/ecommerce/webhook/youcan/products'
        payload = self.youcan_product_payload
        signature = self._generate_youcan_signature(payload, youcan_connector.webhook_secret)
        
        headers = {
            'X-YouCan-Signature': signature,
            'Content-Type': 'application/json'
        }
        
        with patch('odoo.addons.ecommerce_connector.models.product.EcomProduct.create_or_update_from_webhook') as mock_create:
            mock_create.return_value = True
            
            response = self.url_open(
                url,
                data=json.dumps(payload),
                headers=headers
            )
            
            self.assertEqual(response.status_code, 200)
            mock_create.assert_called_once()

    @mute_logger('odoo.addons.ecommerce_connector.controllers.webhooks')
    def test_invalid_signature(self):
        """
        Test webhook with invalid signature
        """
        url = '/ecommerce/webhook/shopify/products'
        payload = self.shopify_product_payload
        
        headers = {
            'X-Shopify-Hmac-Sha256': 'invalid_signature',
            'X-Shopify-Shop-Domain': self.connector.shop_domain,
            'Content-Type': 'application/json'
        }
        
        response = self.url_open(
            url,
            data=json.dumps(payload),
            headers=headers
        )
        
        self.assertEqual(response.status_code, 401)

    @mute_logger('odoo.addons.ecommerce_connector.controllers.webhooks')
    def test_missing_connector(self):
        """
        Test webhook for non-existent connector
        """
        url = '/ecommerce/webhook/shopify/products'
        payload = self.shopify_product_payload
        signature = self._generate_shopify_signature(payload, 'wrong_secret')
        
        headers = {
            'X-Shopify-Hmac-Sha256': signature,
            'X-Shopify-Shop-Domain': 'non-existent-shop.myshopify.com',
            'Content-Type': 'application/json'
        }
        
        response = self.url_open(
            url,
            data=json.dumps(payload),
            headers=headers
        )
        
        self.assertEqual(response.status_code, 404)

    def test_webhook_registration(self):
        """
        Test webhook registration functionality
        """
        with patch.object(self.connector, '_register_shopify_webhooks') as mock_register:
            mock_register.return_value = True
            
            result = self.connector.register_webhooks()
            
            self.assertTrue(result)
            mock_register.assert_called_once()

    def test_webhook_unregistration(self):
        """
        Test webhook unregistration functionality
        """
        with patch.object(self.connector, '_unregister_shopify_webhooks') as mock_unregister:
            mock_unregister.return_value = True
            
            result = self.connector.unregister_webhooks()
            
            self.assertTrue(result)
            mock_unregister.assert_called_once()