# addons/ecommerce_connector/models/order.py
# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from dateutil import parser as dtparser
import pytz
import logging

_logger = logging.getLogger(__name__)


class EcomOrder(models.Model):
    _name = "ecom.order"
    _description = "Commande e‑commerce (staging)"
    _order = "date_order desc"

    # ------------------------------------------------------------------
    # Champs
    # ------------------------------------------------------------------
    name         = fields.Char(required=True)
    platform     = fields.Selection(
        [("youcan", "YouCan"), ("shopify", "Shopify")],
        default="youcan", required=True, index=True
    )
    external_id  = fields.Char(index=True, copy=False)
    status = fields.Selection([
                                ('1', 'En attente'),
                                ('2', 'Complétée'),
                                ('3', 'Annulée'),
                            ], string="Statut")
    line_ids = fields.One2many("ecom.order.line", "order_id", string="Lignes")

    connector_id = fields.Many2one("ecom.connector", ondelete="cascade", index=True)

    customer_name = fields.Char()
    total_amount  = fields.Monetary()
    currency_id   = fields.Many2one(
        "res.currency", default=lambda s: s.env.company.currency_id.id
    )

    date_order    = fields.Datetime(required=True)

    _sql_constraints = [
        (
            "uniq_external",
            "unique(platform, external_id, connector_id)",
            _("Cette commande existe déjà."),
        )
    ]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_iso(date_str):
        """Convertit ISO 8601 -> datetime naïf UTC (robuste)."""
        if not date_str:
            return False
        try:
            return fields.Datetime.to_datetime(date_str)
        except Exception:
            try:
                dt = dtparser.isoparse(date_str)
                if dt.tzinfo:
                    dt = dt.astimezone(pytz.UTC).replace(tzinfo=None)
                return dt
            except Exception:
                return False

    # ------------------------------------------------------------------
    # Composition du nom client (YouCan & Shopify fallback)
    # ------------------------------------------------------------------
    @staticmethod
    def _compose_customer_name(payload):
        """
        Construit le nom complet avec toutes les variantes rencontrées.
        Priorité :
          1. customer.full_name
          2. first+last dans customer
          3. champs top‑level customer_first_name / customer_last_name
          4. shipping / billing address
          5. email
        """
        # 1) Objet customer ↦ full_name
        cust = payload.get("customer") or {}
        name = cust.get("full_name") or cust.get("fullname") or ""
        if name:
            return name

        # 2) first + last dans customer
        first = cust.get("first_name") or cust.get("firstname") or ""
        last  = cust.get("last_name")  or cust.get("lastname")  or ""
        name  = f"{first} {last}".strip()
        if name:
            return name

        # 3) Champs top‑level (YouCan legacy)
        first = payload.get("customer_first_name") or ""
        last  = payload.get("customer_last_name")  or ""
        name  = f"{first} {last}".strip()
        if name:
            return name

        # 4) Adresses
        for key in ("shipping_address", "billing_address"):
            addr = payload.get(key) or {}
            first = addr.get("first_name") or addr.get("firstname") or ""
            last  = addr.get("last_name")  or addr.get("lastname")  or ""
            name  = f"{first} {last}".strip() or addr.get("name", "")
            if name:
                return name

        # 5) Email
        return cust.get("email") or payload.get("customer_email") or "-"

    # ------------------------------------------------------------------
    # Import YouCan
    # ------------------------------------------------------------------
    @api.model
    def create_from_youcan(self, connector, payload):
        ext_id = str(payload.get("id") or "")
        if not ext_id:
            return False

        existing = self.search([
            ("external_id", "=", ext_id),
            ("connector_id", "=", connector.id)
        ], limit=1)
        if existing:
            return existing

        vals = {
            "name":          payload.get("reference") or payload.get("ref") or payload.get("id"),
            "external_id":   ext_id,
            "status":        str(payload.get("status") or payload.get("status_new") or ""),
            "customer_name": self._compose_customer_name(payload),
            "total_amount":  float(payload.get("total") or payload.get("total_price") or 0.0),
            "date_order":    self._parse_iso(payload.get("created_at") or payload.get("createdAt")),
            "connector_id":  connector.id,
            "currency_id":   self.env.company.currency_id.id,
            "platform":      "youcan",
        }
        order = self.create(vals)

        # YouCan items: most tenants expose "items", sometimes "line_items"
        items = payload.get("items") or payload.get("line_items") or []
        for it in items:
            # Identify the product id in the line
            yc_product_id = (it.get("product_id")
                            or (it.get("product") or {}).get("id")
                            or (it.get("variant") or {}).get("product_id"))
            product_ext = str(yc_product_id or "")

            qty = it.get("quantity")
            if qty is None:
                qty = it.get("qty")
            qty = float(qty or 0.0)

            unit_price = it.get("price")
            if unit_price is None:
                unit_price = it.get("unit_price")
            if unit_price is None and it.get("price_cents") is not None:
                unit_price = float(it.get("price_cents")) / 100.0
            unit_price = float(unit_price or 0.0)

            subtotal = qty * unit_price

            prod = False
            if product_ext:
                prod = self.env["ecom.product"].search([
                    ("external_id", "=", product_ext),
                    ("connector_id", "=", connector.id),
                ], limit=1)

            # Create external line ID for idempotency
            external_line_id = str(it.get("id") or it.get("line_id") or f"{ext_id}_{len(items)}")
            
            # Check if line already exists (idempotency)
            existing_line = self.env["ecom.order.line"].search([
                ("connector_id", "=", connector.id),
                ("external_line_id", "=", external_line_id)
            ], limit=1)
            
            if existing_line:
                # Update existing line with delta logic
                old_effective_qty = existing_line.effective_qty or 0.0
                
                # Update line data
                existing_line.write({
                    "qty": qty,
                    "price_unit": unit_price,
                    "subtotal": subtotal,
                    "status": payload.get("status", "pending")
                })
                
                # Compute new effective quantity
                new_effective_qty = existing_line._compute_effective_qty_youcan(payload, it)
                existing_line.effective_qty = new_effective_qty
                
                # Apply delta to product statistics
                existing_line.update_sales_statistics(old_effective_qty)
            else:
                # Create new line
                line_vals = {
                    "order_id": order.id,
                    "ecom_product_id": prod.id if prod else False,
                    "external_line_id": external_line_id,
                    "connector_id": connector.id,
                    "currency_id": order.currency_id.id,
                    "name": (it.get("name")
                            or (it.get("product") or {}).get("name")
                            or "Ligne"),
                    "qty": qty,
                    "price_unit": unit_price,
                    "subtotal": subtotal,
                    "status": payload.get("status", "pending")
                }
                
                new_line = self.env["ecom.order.line"].create(line_vals)
                
                # Compute effective quantity for new line
                new_effective_qty = new_line._compute_effective_qty_youcan(payload, it)
                new_line.effective_qty = new_effective_qty
                
                # Apply delta to product statistics (old_effective_qty = 0 for new lines)
                new_line.update_sales_statistics(0.0)

        return order


    # ------------------------------------------------------------------
    # Import Shopify
    # ------------------------------------------------------------------
    @api.model
    def create_from_shopify(self, connector, payload):
        # idempotency: skip if already imported
        ext_id = str(payload.get("id") or "")
        if not ext_id:
            return False

        existing = self.search([
            ("external_id", "=", ext_id),
            ("connector_id", "=", connector.id)
        ], limit=1)
        if existing:
            return existing

        customer = payload.get("customer") or {}
        vals = {
            "name":          payload.get("name") or payload.get("order_number"),
            "external_id":   ext_id,
            "status":        payload.get("fulfillment_status") or "open",
            "customer_name": (f"{customer.get('first_name','')} {customer.get('last_name','')}".strip()
                            or customer.get("email") or "-"),
            "total_amount":  float(payload.get("total_price") or 0.0),
            "date_order":    self._parse_iso(payload.get("created_at")),
            "connector_id":  connector.id,
            "currency_id":   self.env.company.currency_id.id,
            "platform":      "shopify",
        }
        order = self.create(vals)

        # Create lines + update product counters with delta logic
        for li in payload.get("line_items", []):
            product_ext = str(li.get("product_id") or "")
            qty   = float(li.get("quantity") or 0.0)
            price = float(li.get("price") or 0.0)
            subtotal = qty * price

            prod = self.env["ecom.product"].search([
                ("external_id", "=", product_ext),
                ("connector_id", "=", connector.id),
            ], limit=1)

            # Create external line ID for idempotency
            external_line_id = str(li.get("id") or li.get("variant_id") or f"{ext_id}_{li.get('product_id')}")
            
            # Check if line already exists (idempotency)
            existing_line = self.env["ecom.order.line"].search([
                ("connector_id", "=", connector.id),
                ("external_line_id", "=", external_line_id)
            ], limit=1)
            
            # Extract fulfillment data
            fulfillment_qty = 0.0
            fulfillments = payload.get("fulfillments", [])
            for fulfillment in fulfillments:
                for fulfill_item in fulfillment.get("line_items", []):
                    if str(fulfill_item.get("id")) == external_line_id:
                        fulfillment_qty += float(fulfill_item.get("quantity", 0.0))
            
            if existing_line:
                # Update existing line with delta logic
                old_effective_qty = existing_line.effective_qty or 0.0
                
                # Update line data
                existing_line.write({
                    "qty": qty,
                    "price_unit": price,
                    "subtotal": subtotal,
                    "fulfillment_qty": fulfillment_qty,
                    "status": payload.get("financial_status", "pending")
                })
                
                # Compute new effective quantity
                new_effective_qty = existing_line._compute_effective_qty_shopify(payload, li)
                existing_line.effective_qty = new_effective_qty
                
                # Apply delta to product statistics
                existing_line.update_sales_statistics(old_effective_qty)
            else:
                # Create new line
                line_vals = {
                    "order_id": order.id,
                    "ecom_product_id": prod.id or False,
                    "external_line_id": external_line_id,
                    "connector_id": connector.id,
                    "currency_id": order.currency_id.id,
                    "name": li.get("title") or "Ligne",
                    "qty": qty,
                    "price_unit": price,
                    "subtotal": subtotal,
                    "fulfillment_qty": fulfillment_qty,
                    "status": payload.get("financial_status", "pending")
                }
                
                new_line = self.env["ecom.order.line"].create(line_vals)
                
                # Compute effective quantity for new line
                new_effective_qty = new_line._compute_effective_qty_shopify(payload, li)
                new_line.effective_qty = new_effective_qty
                
                # Apply delta to product statistics (old_effective_qty = 0 for new lines)
                new_line.update_sales_statistics(0.0)

        return order


    # ------------------------------------------------------------------
    # Méthode utilitaire commune
    # ------------------------------------------------------------------
    def _update_or_create(self, vals):
        rec = self.search(
            [("external_id", "=", vals["external_id"]),
             ("connector_id", "=", vals["connector_id"])],
            limit=1,
        )
        return rec.write(vals) and rec or self.create(vals)

    # ------------------------------------------------------------------
    # Dashboard Data Method
    # ------------------------------------------------------------------
    @api.model
    def get_dashboard_data(self):
        """Return dashboard data for the frontend."""
        orders = self.search([])
        total_orders = len(orders)
        total_revenue = sum(orders.mapped('total_amount'))
        avg_order_value = total_revenue / total_orders if total_orders > 0 else 0
        
        # Status counts
        pending_count = len(orders.filtered(lambda o: o.status == '1'))
        completed_count = len(orders.filtered(lambda o: o.status == '2'))
        cancelled_count = len(orders.filtered(lambda o: o.status == '3'))
        
        # Platform counts
        youcan_count = len(orders.filtered(lambda o: o.platform == 'youcan'))
        shopify_count = len(orders.filtered(lambda o: o.platform == 'shopify'))
        
        return {
            'total_orders': total_orders,
            'total_revenue': total_revenue,
            'avg_order_value': avg_order_value,
            'pending_count': pending_count,
            'completed_count': completed_count,
            'cancelled_count': cancelled_count,
            'youcan_count': youcan_count,
            'shopify_count': shopify_count,
        }
    
    # ================================================================
    # WEBHOOK SUPPORT METHODS
    # ================================================================
    
    @api.model
    def create_or_update_from_webhook(self, connector, webhook_data, platform):
        """Create or update order from webhook data (idempotent)"""
        try:
            if platform == 'shopify':
                return self._process_shopify_order_webhook(connector, webhook_data)
            elif platform == 'youcan':
                return self._process_youcan_order_webhook(connector, webhook_data)
            else:
                raise ValueError(f"Unsupported platform: {platform}")
        except Exception as e:
            _logger.exception("Webhook order processing failed: %s", str(e))
            raise
    
    def _process_shopify_order_webhook(self, connector, data):
        """Process Shopify order webhook data"""
        external_id = str(data.get('id'))
        if not external_id:
            raise ValueError("Missing order ID in webhook data")
        
        # Find existing order or create new one
        existing = self.search([
            ('connector_id', '=', connector.id),
            ('external_id', '=', external_id),
            ('platform', '=', 'shopify')
        ], limit=1)
        
        # Map Shopify status to our status
        status_mapping = {
            'pending': '1',
            'authorized': '1',
            'partially_paid': '1',
            'paid': '2',
            'partially_refunded': '2',
            'refunded': '3',
            'voided': '3',
            'cancelled': '3',
        }
        
        # Extract order data
        order_data = {
            'name': data.get('name', f"Order #{external_id}"),
            'external_id': external_id,
            'connector_id': connector.id,
            'platform': 'shopify',
            'status': status_mapping.get(data.get('financial_status'), '1'),
            'customer_name': self._extract_customer_name(data.get('customer', {})),
            'total_amount': float(data.get('total_price', 0.0)),
            'date_order': self._parse_datetime(data.get('created_at')),
        }
        
        if existing:
            # Update existing order
            existing.write(order_data)
            # Update order lines
            self._update_order_lines(existing, data.get('line_items', []), 'shopify')
            _logger.info("Updated Shopify order: %s (ID: %s)", order_data['name'], external_id)
            return existing
        else:
            # Create new order
            new_order = self.create(order_data)
            # Create order lines
            self._create_order_lines(new_order, data.get('line_items', []), 'shopify')
            _logger.info("Created Shopify order: %s (ID: %s)", order_data['name'], external_id)
            return new_order
    
    def _process_youcan_order_webhook(self, connector, data):
        """Process YouCan order webhook data"""
        external_id = str(data.get('id'))
        if not external_id:
            raise ValueError("Missing order ID in webhook data")
        
        # Find existing order or create new one
        existing = self.search([
            ('connector_id', '=', connector.id),
            ('external_id', '=', external_id),
            ('platform', '=', 'youcan')
        ], limit=1)
        
        # Map YouCan status to our status
        status_mapping = {
            'pending': '1',
            'processing': '1',
            'shipped': '2',
            'delivered': '2',
            'completed': '2',
            'cancelled': '3',
            'refunded': '3',
        }
        
        # Extract order data
        order_data = {
            'name': data.get('order_number', f"Order #{external_id}"),
            'external_id': external_id,
            'connector_id': connector.id,
            'platform': 'youcan',
            'status': status_mapping.get(data.get('status'), '1'),
            'customer_name': self._extract_customer_name(data.get('customer', {})),
            'total_amount': float(data.get('total_amount', 0.0)),
            'date_order': self._parse_datetime(data.get('created_at')),
        }
        
        if existing:
            # Update existing order
            existing.write(order_data)
            # Update order lines
            self._update_order_lines(existing, data.get('items', []), 'youcan')
            _logger.info("Updated YouCan order: %s (ID: %s)", order_data['name'], external_id)
            return existing
        else:
            # Create new order
            new_order = self.create(order_data)
            # Create order lines
            self._create_order_lines(new_order, data.get('items', []), 'youcan')
            _logger.info("Created YouCan order: %s (ID: %s)", order_data['name'], external_id)
            return new_order
    
    def _extract_customer_name(self, customer_data):
        """Extract customer name from customer data"""
        if not customer_data:
            return "Guest Customer"
        
        first_name = customer_data.get('first_name', '')
        last_name = customer_data.get('last_name', '')
        email = customer_data.get('email', '')
        
        if first_name or last_name:
            return f"{first_name} {last_name}".strip()
        elif email:
            return email
        else:
            return "Guest Customer"
    
    def _parse_datetime(self, datetime_str):
        """Parse datetime string to Odoo datetime"""
        if not datetime_str:
            return fields.Datetime.now()
        
        try:
            # Parse ISO datetime
            dt = dtparser.parse(datetime_str)
            # Convert to UTC if timezone aware
            if dt.tzinfo:
                dt = dt.astimezone(pytz.UTC).replace(tzinfo=None)
            return dt
        except Exception:
            return fields.Datetime.now()
    
    def _create_order_lines(self, order, line_items, platform):
        """Create order lines from webhook data using delta logic"""
        self._process_order_lines_delta(order, line_items, platform)
    
    def _update_order_lines(self, order, line_items, platform):
        """Update order lines from webhook data using delta logic"""
        self._process_order_lines_delta(order, line_items, platform)
    
    def _process_order_lines_delta(self, order, line_items, platform):
        """Process order lines with delta logic for webhooks (idempotent)"""
        OrderLine = self.env['ecom.order.line']
        
        for idx, item in enumerate(line_items):
            # Create external_line_id for idempotency
            if platform == 'shopify':
                external_line_id = str(item.get('id', f"{order.external_id}_line_{idx}"))
                # Extract fulfillment data
                fulfillment_qty = 0.0
                if 'fulfillments' in item:
                    for fulfillment in item['fulfillments']:
                        for line_item in fulfillment.get('line_items', []):
                            if str(line_item.get('id')) == external_line_id:
                                fulfillment_qty += float(line_item.get('quantity', 0))
            else:  # youcan
                external_line_id = str(item.get('id', f"{order.external_id}_line_{idx}"))
                fulfillment_qty = 0.0
            
            # Check if line already exists
            existing_line = OrderLine.search([
                ('connector_id', '=', order.connector_id.id),
                ('external_line_id', '=', external_line_id)
            ], limit=1)
            
            # Find the ecom.product
            ecom_product = None
            if platform == 'shopify':
                product_id = item.get('product_id')
                if product_id:
                    ecom_product = self.env['ecom.product'].search([
                        ('connector_id', '=', order.connector_id.id),
                        ('external_id', '=', str(product_id))
                    ], limit=1)
            else:  # youcan
                product_id = item.get('product_id')
                if product_id:
                    ecom_product = self.env['ecom.product'].search([
                        ('connector_id', '=', order.connector_id.id),
                        ('external_id', '=', str(product_id))
                    ], limit=1)
            
            if existing_line:
                # Calculate old effective qty for delta
                old_effective_qty = existing_line.effective_qty
                
                # Update line data
                line_data = {
                    'order_id': order.id,
                    'ecom_product_id': ecom_product.id if ecom_product else False,
                    'connector_id': order.connector_id.id,
                    'external_line_id': external_line_id,
                    'currency_id': order.currency_id.id if order.currency_id else False,
                    'status': order.status,
                    'qty': float(item.get('quantity', 1.0)),
                    'price_unit': float(item.get('price' if platform == 'shopify' else 'unit_price', 0.0)),
                    'fulfillment_qty': fulfillment_qty,
                    'refunded_qty': 0.0,  # Will be updated when refund data is available
                }
                
                if platform == 'shopify':
                    line_data['name'] = item.get('title', 'Unknown Product')
                    line_data['subtotal'] = float(item.get('price', 0.0)) * float(item.get('quantity', 1.0))
                else:  # youcan
                    line_data['name'] = item.get('product_name', 'Unknown Product')
                    line_data['subtotal'] = float(item.get('total_price', 0.0))
                
                existing_line.write(line_data)
                
                # Compute new effective qty
                if platform == 'shopify':
                    existing_line._compute_effective_qty_shopify()
                else:
                    existing_line._compute_effective_qty_youcan()
                
                # Apply delta to product sales statistics
                if ecom_product:
                    existing_line.update_sales_statistics(old_effective_qty)
                    
            else:
                # Create new line
                line_data = {
                    'order_id': order.id,
                    'ecom_product_id': ecom_product.id if ecom_product else False,
                    'connector_id': order.connector_id.id,
                    'external_line_id': external_line_id,
                    'currency_id': order.currency_id.id if order.currency_id else False,
                    'status': order.status,
                    'qty': float(item.get('quantity', 1.0)),
                    'price_unit': float(item.get('price' if platform == 'shopify' else 'unit_price', 0.0)),
                    'fulfillment_qty': fulfillment_qty,
                    'refunded_qty': 0.0,
                }
                
                if platform == 'shopify':
                    line_data['name'] = item.get('title', 'Unknown Product')
                    line_data['subtotal'] = float(item.get('price', 0.0)) * float(item.get('quantity', 1.0))
                else:  # youcan
                    line_data['name'] = item.get('product_name', 'Unknown Product')
                    line_data['subtotal'] = float(item.get('total_price', 0.0))
                
                new_line = OrderLine.create(line_data)
                
                # Compute effective qty
                if platform == 'shopify':
                    new_line._compute_effective_qty_shopify()
                else:
                    new_line._compute_effective_qty_youcan()
                
                # Update product sales statistics
                if ecom_product:
                    new_line.update_sales_statistics(0.0)  # old_effective_qty = 0 for new lines
    
    def _extract_line_data(self, item, platform):
        """Extract order line data from item"""
        if platform == 'shopify':
            return {
                'name': item.get('title', 'Unknown Product'),
                'qty': float(item.get('quantity', 1.0)),
                'price_unit': float(item.get('price', 0.0)),
                'subtotal': float(item.get('price', 0.0)) * float(item.get('quantity', 1.0)),
            }
        elif platform == 'youcan':
            return {
                'name': item.get('product_name', 'Unknown Product'),
                'qty': float(item.get('quantity', 1.0)),
                'price_unit': float(item.get('unit_price', 0.0)),
                'subtotal': float(item.get('total_price', 0.0)),
            }
        else:
            return {}


class EcomOrderLine(models.Model):
    _name = "ecom.order.line"
    _description = "Ligne de commande e‑commerce"
    _order = "id"
    _sql_constraints = [
        ('unique_external_line', 'UNIQUE(connector_id, external_line_id)', 
         'External line ID must be unique per connector')
    ]

    order_id = fields.Many2one("ecom.order", required=True, ondelete="cascade")
    ecom_product_id = fields.Many2one("ecom.product", string="Produit e‑commerce")
    connector_id = fields.Many2one("ecom.connector", related="order_id.connector_id", store=True)
    external_line_id = fields.Char(string="External Line ID", help="Unique line identifier from platform")
    name = fields.Char()
    qty = fields.Float(string="Quantity")
    price_unit = fields.Float(string="Unit Price")
    currency_id = fields.Many2one("res.currency", related="order_id.currency_id", store=True)
    subtotal = fields.Float()
    status = fields.Selection([
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('partially_paid', 'Partially Paid'),
        ('refunded', 'Refunded'),
        ('partially_refunded', 'Partially Refunded'),
        ('cancelled', 'Cancelled'),
        ('fulfilled', 'Fulfilled'),
        ('partially_fulfilled', 'Partially Fulfilled')
    ], string="Status", default='pending')
    effective_qty = fields.Float(string="Effective Quantity", store=True, 
                                 help="Quantity that counts toward sales statistics")
    fulfillment_qty = fields.Float(string="Fulfilled Quantity", default=0.0)
    refunded_qty = fields.Float(string="Refunded Quantity", default=0.0)

    def _compute_effective_qty_shopify(self, order_data, line_data):
        """Compute effective quantity for Shopify orders"""
        # Check if order is cancelled
        if order_data.get('cancelled_at'):
            return 0.0
            
        # Check financial status
        financial_status = order_data.get('financial_status', '')
        if financial_status == 'refunded':
            return 0.0
            
        # Use fulfillment quantity if available
        fulfillment_qty = self.fulfillment_qty or 0.0
        if fulfillment_qty > 0:
            return fulfillment_qty
            
        # For paid/partially_paid orders, use ordered quantity
        if financial_status in ['paid', 'partially_paid']:
            base_qty = self.qty or 0.0
            # Reduce by refunded quantity if partially refunded
            if financial_status == 'partially_refunded':
                return max(0.0, base_qty - (self.refunded_qty or 0.0))
            return base_qty
            
        return 0.0
        
    def _compute_effective_qty_youcan(self, order_data, line_data):
        """Compute effective quantity for YouCan orders"""
        order_status = order_data.get('status', '')
        
        # Check if order is cancelled or refunded
        if order_status in ['canceled', 'cancelled', 'refunded']:
            return 0.0
            
        # Use shipped/fulfilled quantities if available
        shipped_qty = line_data.get('shipped_quantity') or line_data.get('fulfilled_quantity')
        if shipped_qty is not None:
            return float(shipped_qty)
            
        # For paid/completed orders, use ordered quantity
        if order_status in ['paid', 'completed', 'processing']:
            return self.qty or 0.0
            
        return 0.0
        
    def update_sales_statistics(self, old_effective_qty=None):
        """Update product sales statistics with delta logic"""
        if not self.ecom_product_id:
            return
            
        if old_effective_qty is None:
            old_effective_qty = 0.0
            
        new_effective_qty = self.effective_qty or 0.0
        delta_qty = new_effective_qty - old_effective_qty
        
        if delta_qty != 0:
            delta_revenue = delta_qty * (self.price_unit or 0.0)
            
            # Update product statistics
            self.ecom_product_id.sudo().write({
                'quantity_sold': self.ecom_product_id.quantity_sold + delta_qty,
                'total_revenue': self.ecom_product_id.total_revenue + delta_revenue
            })
            
            # Log the delta application
            _logger.info(
                "Sales stats delta applied - Product: %s, Order: %s, Line: %s, "
                "Old effective_qty: %s -> New effective_qty: %s, Delta qty: %s, Delta revenue: %s",
                self.ecom_product_id.name, self.order_id.name, self.id,
                old_effective_qty, new_effective_qty, delta_qty, delta_revenue
            )
