# -*- coding: utf-8 -*-
import json
import logging
import hmac
import hashlib
import base64
from odoo import http
from odoo.http import request
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class EcommerceWebhooks(http.Controller):
    """Webhook endpoints for Shopify and YouCan real-time synchronization"""

    # ================================================================
    # SHOPIFY WEBHOOKS
    # ================================================================
    
    @http.route('/webhook/shopify/products/<int:connector_id>', 
                type='http', auth='public', csrf=False, methods=['POST'])
    def shopify_product_webhook(self, connector_id, **kwargs):
        """Handle Shopify product create/update webhooks"""
        try:
            connector = request.env['ecom.connector'].sudo().browse(connector_id)
            if not connector.exists() or connector.platform != 'shopify':
                return self._error_response('Invalid connector', 404)
            
            # Verify webhook signature
            if not self._verify_shopify_webhook(connector):
                return self._error_response('Invalid signature', 401)
            
            # Parse webhook data
            webhook_data = json.loads(request.httprequest.data.decode('utf-8'))
            
            # Process product webhook
            self._process_shopify_product_webhook(connector, webhook_data)
            
            return self._success_response('Product processed successfully')
            
        except Exception as e:
            _logger.exception('Shopify product webhook error: %s', str(e))
            return self._error_response(str(e), 500)
    
    @http.route('/webhook/shopify/orders/<int:connector_id>', 
                type='http', auth='public', csrf=False, methods=['POST'])
    def shopify_order_webhook(self, connector_id, **kwargs):
        """Handle Shopify order create/update webhooks"""
        try:
            connector = request.env['ecom.connector'].sudo().browse(connector_id)
            if not connector.exists() or connector.platform != 'shopify':
                return self._error_response('Invalid connector', 404)
            
            # Verify webhook signature
            if not self._verify_shopify_webhook(connector):
                return self._error_response('Invalid signature', 401)
            
            # Parse webhook data
            webhook_data = json.loads(request.httprequest.data.decode('utf-8'))
            
            # Process order webhook
            self._process_shopify_order_webhook(connector, webhook_data)
            
            return self._success_response('Order processed successfully')
            
        except Exception as e:
            _logger.exception('Shopify order webhook error: %s', str(e))
            return self._error_response(str(e), 500)
    
    # ================================================================
    # YOUCAN WEBHOOKS
    # ================================================================
    
    @http.route('/webhook/youcan/products/<int:connector_id>', 
                type='http', auth='public', csrf=False, methods=['POST'])
    def youcan_product_webhook(self, connector_id, **kwargs):
        """Handle YouCan product create/update webhooks"""
        try:
            connector = request.env['ecom.connector'].sudo().browse(connector_id)
            if not connector.exists() or connector.platform != 'youcan':
                return self._error_response('Invalid connector', 404)
            
            # Verify webhook signature (if YouCan supports it)
            if not self._verify_youcan_webhook(connector):
                return self._error_response('Invalid signature', 401)
            
            # Parse webhook data
            webhook_data = json.loads(request.httprequest.data.decode('utf-8'))
            
            # Process product webhook
            self._process_youcan_product_webhook(connector, webhook_data)
            
            return self._success_response('Product processed successfully')
            
        except Exception as e:
            _logger.exception('YouCan product webhook error: %s', str(e))
            return self._error_response(str(e), 500)
    
    @http.route('/webhook/youcan/orders/<int:connector_id>', 
                type='http', auth='public', csrf=False, methods=['POST'])
    def youcan_order_webhook(self, connector_id, **kwargs):
        """Handle YouCan order create/update webhooks"""
        try:
            connector = request.env['ecom.connector'].sudo().browse(connector_id)
            if not connector.exists() or connector.platform != 'youcan':
                return self._error_response('Invalid connector', 404)
            
            # Verify webhook signature (if YouCan supports it)
            if not self._verify_youcan_webhook(connector):
                return self._error_response('Invalid signature', 401)
            
            # Parse webhook data
            webhook_data = json.loads(request.httprequest.data.decode('utf-8'))
            
            # Process order webhook
            self._process_youcan_order_webhook(connector, webhook_data)
            
            return self._success_response('Order processed successfully')
            
        except Exception as e:
            _logger.exception('YouCan order webhook error: %s', str(e))
            return self._error_response(str(e), 500)
    
    @http.route('/webhook/youcan/stock/<int:connector_id>', 
                type='http', auth='public', csrf=False, methods=['POST'])
    def youcan_stock_webhook(self, connector_id, **kwargs):
        """Handle YouCan stock update webhooks (optional)"""
        try:
            connector = request.env['ecom.connector'].sudo().browse(connector_id)
            if not connector.exists() or connector.platform != 'youcan':
                return self._error_response('Invalid connector', 404)
            
            # Verify webhook signature
            if not self._verify_youcan_webhook(connector):
                return self._error_response('Invalid signature', 401)
            
            # Parse webhook data
            webhook_data = json.loads(request.httprequest.data.decode('utf-8'))
            
            # Process stock webhook
            self._process_youcan_stock_webhook(connector, webhook_data)
            
            return self._success_response('Stock processed successfully')
            
        except Exception as e:
            _logger.exception('YouCan stock webhook error: %s', str(e))
            return self._error_response(str(e), 500)
    
    # ================================================================
    # WEBHOOK VERIFICATION
    # ================================================================
    
    def _verify_shopify_webhook(self, connector):
        """Verify Shopify webhook signature using HMAC-SHA256"""
        try:
            signature = request.httprequest.headers.get('X-Shopify-Hmac-Sha256')
            if not signature:
                _logger.warning('Missing Shopify webhook signature')
                return False
            
            # Calculate expected signature
            secret = connector.api_secret.encode('utf-8')
            body = request.httprequest.data
            expected = base64.b64encode(
                hmac.new(secret, body, hashlib.sha256).digest()
            ).decode('utf-8')
            
            # Compare signatures
            return hmac.compare_digest(signature, expected)
            
        except Exception as e:
            _logger.exception('Shopify webhook verification error: %s', str(e))
            return False
    
    def _verify_youcan_webhook(self, connector):
        """Verify YouCan webhook signature (implement based on YouCan docs)"""
        try:
            # YouCan webhook verification implementation
            # This depends on YouCan's webhook signature method
            signature = request.httprequest.headers.get('X-YouCan-Signature')
            if not signature:
                _logger.warning('Missing YouCan webhook signature')
                # For now, allow without signature if YouCan doesn't support it
                return True
            
            # Implement YouCan-specific verification here
            # secret = connector.client_secret.encode('utf-8')
            # body = request.httprequest.data
            # expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
            # return hmac.compare_digest(signature, expected)
            
            return True  # Placeholder - implement based on YouCan docs
            
        except Exception as e:
            _logger.exception('YouCan webhook verification error: %s', str(e))
            return False
    
    # ================================================================
    # WEBHOOK PROCESSORS
    # ================================================================
    
    def _process_shopify_product_webhook(self, connector, data):
        """Process Shopify product webhook data"""
        product_model = request.env['ecom.product'].sudo()
        product_model.create_or_update_from_webhook(connector, data, 'shopify')
    
    def _process_shopify_order_webhook(self, connector, data):
        """Process Shopify order webhook data"""
        order_model = request.env['ecom.order'].sudo()
        order_model.create_or_update_from_webhook(connector, data, 'shopify')
    
    def _process_youcan_product_webhook(self, connector, data):
        """Process YouCan product webhook data"""
        product_model = request.env['ecom.product'].sudo()
        product_model.create_or_update_from_webhook(connector, data, 'youcan')
    
    def _process_youcan_order_webhook(self, connector, data):
        """Process YouCan order webhook data"""
        order_model = request.env['ecom.order'].sudo()
        order_model.create_or_update_from_webhook(connector, data, 'youcan')
    
    def _process_youcan_stock_webhook(self, connector, data):
        """Process YouCan stock webhook data"""
        product_model = request.env['ecom.product'].sudo()
        product_model.update_stock_from_webhook(connector, data, 'youcan')
    
    # ================================================================
    # RESPONSE HELPERS
    # ================================================================
    
    def _success_response(self, message):
        """Return success response"""
        return request.make_response(
            json.dumps({'status': 'success', 'message': message}),
            headers=[('Content-Type', 'application/json')]
        )
    
    def _error_response(self, message, status_code=400):
        """Return error response"""
        return request.make_response(
            json.dumps({'status': 'error', 'message': message}),
            status=status_code,
            headers=[('Content-Type', 'application/json')]
        )