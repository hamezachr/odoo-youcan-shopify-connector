# youcan_connector/models/product.py
# -*- coding: utf-8 -*-

import logging
import requests
import base64
from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class EcomProduct(models.Model):
    """Produit importé depuis YouCan (ou autres plateformes)."""
    _name = "ecom.product"
    _description = "Produit e-commerce"
    _order = "name"
    

    # ---------------------------------------------------------------------
    # Champs
    # ---------------------------------------------------------------------
    name = fields.Char(required=True)
    active = fields.Boolean(default=True, string="Actif")
    platform = fields.Selection(related="connector_id.platform", store=True)
    external_id = fields.Char(index=True, copy=False)

    connector_id = fields.Many2one(
        "ecom.connector",
        ondelete="cascade",
        required=True,
        index=True,
        string="Connecteur",
    )

    product_id = fields.Many2one(
        "product.product",
        string="Produit Odoo lié",
        ondelete="set null",
    )

    list_price = fields.Float(string="Prix de vente")
    currency_id = fields.Many2one(
        "res.currency",
        default=lambda self: self.env.company.currency_id.id,
    )
    
    # Inventory tracking fields
    quantity_on_hand = fields.Float(
        string="Quantité en stock",
        default=0.0,
        help="Quantité disponible en stock"
    )
    
    # Sales tracking fields
    quantity_sold = fields.Float(
        string="Quantité vendue",
        default=0.0,
        help="Quantité totale vendue de ce produit"
    )
    total_revenue = fields.Float(
        string="Chiffre d'affaires total",
        default=0.0,
        help="Chiffre d'affaires total généré par ce produit"
    )
    avg_price = fields.Float(
        string="Prix moyen",
        compute="_compute_avg_price",
        help="Prix moyen de vente de ce produit"
    )
    
    # Image field for product picture
    image = fields.Image(
        string="Image du produit",
        help="Image principale du produit e-commerce"
    )
    image_medium = fields.Image(
        string="Image moyenne",
        related="image",
        max_width=256,
        max_height=256,
        store=True
    )
    image_small = fields.Image(
        string="Image petite",
        related="image",
        max_width=128,
        max_height=128,
        store=True
    )
    image_url = fields.Char(
        string="URL de l'image",
        help="URL de référence de l'image du produit"
    )
    
    # Push status tracking
    is_pushed = fields.Boolean(
        string="Poussé vers la plateforme",
        default=False,
        help="Indique si ce produit a été poussé vers la plateforme distante"
    )
    push_date = fields.Datetime(
        string="Date de push",
        help="Date à laquelle le produit a été poussé vers la plateforme"
    )

    _sql_constraints = [
        (
            "uniq_external",
            "unique(platform, external_id, connector_id)",
            _("Ce produit existe déjà pour ce connecteur."),
        )
    ]

    @api.depends('total_revenue', 'quantity_sold')
    def _compute_avg_price(self):
        """Calcule le prix moyen basé sur le chiffre d'affaires total et la quantité vendue."""
        for product in self:
            if product.quantity_sold > 0:
                product.avg_price = product.total_revenue / product.quantity_sold
            else:
                product.avg_price = 0.0

    # ---------------------------------------------------------------------
    # Image Processing Methods
    # ---------------------------------------------------------------------
    def _download_and_store_image(self, image_url):
        """Download image from URL and store as binary data"""
        if not image_url:
            return None, None
            
        try:
            # Clean and validate URL
            if not image_url.startswith(('http://', 'https://')):
                image_url = 'https://' + image_url.lstrip('/')
            
            # Download image with timeout
            response = requests.get(image_url, timeout=30, stream=True)
            response.raise_for_status()
            
            # Check content type
            content_type = response.headers.get('content-type', '').lower()
            if not content_type.startswith('image/'):
                _logger.warning("URL does not point to an image: %s (content-type: %s)", image_url, content_type)
                return None, image_url
            
            # Check file size (max 10MB)
            content_length = response.headers.get('content-length')
            if content_length and int(content_length) > 10 * 1024 * 1024:
                _logger.warning("Image too large: %s (%s bytes)", image_url, content_length)
                return None, image_url
            
            # Read image data
            image_data = response.content
            if len(image_data) > 10 * 1024 * 1024:  # Double check after download
                _logger.warning("Downloaded image too large: %s (%d bytes)", image_url, len(image_data))
                return None, image_url
            
            # Convert to base64 for Odoo
            image_base64 = base64.b64encode(image_data)
            _logger.info("Successfully downloaded image from %s (%d bytes)", image_url, len(image_data))
            
            return image_base64, image_url
            
        except requests.exceptions.RequestException as e:
            _logger.warning("Failed to download image from %s: %s", image_url, str(e))
            return None, image_url
        except Exception as e:
            _logger.error("Unexpected error downloading image from %s: %s", image_url, str(e))
            return None, image_url
    
    def _extract_main_image_url(self, payload, platform):
        """Extract main product image URL from platform payload"""
        if platform == 'shopify':
            return self._extract_shopify_image_url(payload)
        elif platform == 'youcan':
            return self._extract_youcan_image_url(payload)
        return None
    
    def _extract_shopify_image_url(self, payload):
        """Extract main image URL from Shopify product payload"""
        # Try main product image first
        image = payload.get('image')
        if image and isinstance(image, dict):
            return image.get('src')
        
        # Try images array
        images = payload.get('images', [])
        if images and isinstance(images, list) and len(images) > 0:
            first_image = images[0]
            if isinstance(first_image, dict):
                return first_image.get('src')
            elif isinstance(first_image, str):
                return first_image
        
        # Try featured_image
        featured_image = payload.get('featured_image')
        if featured_image:
            return featured_image
            
        return None
    
    def _extract_youcan_image_url(self, payload):
        """Extract main image URL from YouCan product payload"""
        # Try main image field
        image = payload.get('image')
        if image:
            if isinstance(image, dict):
                return image.get('url') or image.get('src')
            elif isinstance(image, str):
                return image
        
        # Try images array
        images = payload.get('images', [])
        if images and isinstance(images, list) and len(images) > 0:
            first_image = images[0]
            if isinstance(first_image, dict):
                return first_image.get('url') or first_image.get('src')
            elif isinstance(first_image, str):
                return first_image
        
        # Try media or gallery
        media = payload.get('media', [])
        if media and isinstance(media, list) and len(media) > 0:
            first_media = media[0]
            if isinstance(first_media, dict):
                return first_media.get('url') or first_media.get('src')
        
        # Try featured_image or main_image
        for field in ['featured_image', 'main_image', 'thumbnail']:
            value = payload.get(field)
            if value:
                if isinstance(value, dict):
                    return value.get('url') or value.get('src')
                elif isinstance(value, str):
                    return value
                    
        return None

    # ---------------------------------------------------------------------
    # Import YouCan
    # ---------------------------------------------------------------------
    @api.model
    def create_from_youcan(self, connector, payload):
        """
        Create/update ecom.product from YouCan payload and update Odoo stock.
        """
        external_id = payload.get("id")
        if not external_id:
            return False

        # ---- Name ----
        raw_name = payload.get("name")
        if isinstance(raw_name, dict):
            name = next((v for v in raw_name.values() if v), "N/A")
        else:
            name = raw_name or "N/A"

        # ---- Price ----
        price = payload.get("price")
        if price is None:
            cents = payload.get("price_cents")
            price = cents / 100.0 if cents else 0.0

        variants = payload.get("variants") or []
        if variants and isinstance(variants, list):
            # If variant price available, prefer it
            v0_price = variants[0].get("price")
            if v0_price is not None:
                try:
                    price = float(v0_price)
                except Exception:
                    pass

        # ---- Quantity: product-level or sum of variants ----
        def _num(v):
            try:
                return float(v or 0.0)
            except Exception:
                return 0.0

        # Prefer explicit product-level quantity if present
        product_qty = _num(payload.get("quantity"))

        # Sum variant quantities if present
        def _extract_variant_qty(v):
            # Try a set of common keys YouCan tenants use
            for key in ("quantity", "qty", "stock", "inventory",
                        "available", "available_quantity", "inventory_quantity"):
                val = v.get(key)
                if isinstance(val, dict):
                    # sometimes nested like {"quantity": 5}
                    if "quantity" in val:
                        return _num(val.get("quantity"))
                if val is not None:
                    return _num(val)
            return 0.0

        variants_sum = sum(_extract_variant_qty(v) for v in variants) if variants else 0.0
        quantity = product_qty if product_qty > 0 else variants_sum

        vals = {
            "name": name,
            "external_id": external_id,
            "connector_id": connector.id,
            "list_price": price,
            "quantity_on_hand": quantity,
        }
        
        # ---- Image Processing ----
        image_url = self._extract_main_image_url(payload, 'youcan')
        if image_url:
            image_binary, stored_url = self._download_and_store_image(image_url)
            if image_binary:
                vals['image'] = image_binary
            vals['image_url'] = stored_url

        ecom_prod = self.search(
            [("external_id", "=", external_id), ("connector_id", "=", connector.id)],
            limit=1,
        )
        if ecom_prod:
            ecom_prod.write(vals)
        else:
            ecom_prod = self.create(vals)

        # ---- Link/create Odoo storable product (type='product') ----
        prod_vals = {
            "name": ecom_prod.name,
            "list_price": ecom_prod.list_price,
            "type": "product",      # <-- must be 'product' for stock
            "sale_ok": True,
            "purchase_ok": False,
        }
        if ecom_prod.product_id:
            ecom_prod.product_id.write(prod_vals)
        else:
            product = self.env["product.product"].create(prod_vals)
            ecom_prod.product_id = product.id
            _logger.info("Created Odoo product '%s' for ecom.product %s", product.name, ecom_prod.id)

        # ---- Update Odoo stock using delta in stock.quant ----
        try:
            StockQuant = self.env["stock.quant"].sudo()
            stock_loc = self.env.ref("stock.stock_location_stock")
            # Get current qty in that location
            current = StockQuant._get_available_quantity(ecom_prod.product_id, stock_loc)
            delta = (quantity or 0.0) - (current or 0.0)
            if abs(delta) > 1e-6 and ecom_prod.product_id.type == "product":
                StockQuant._update_available_quantity(ecom_prod.product_id, stock_loc, delta)
        except Exception as e:
            _logger.warning("Could not update stock for %s: %s", ecom_prod.product_id.display_name, e)

        return ecom_prod
        # ------------------------------------------------------------------
    @api.model
    def create_from_shopify(self, connector, payload):
        variants = payload.get("variants") or []
        # price: take the first variant price if present
        try:
            price = float(variants[0].get("price", 0.0)) if variants else float(payload.get("price", 0.0))
        except Exception:
            price = 0.0

        def _num(v):
            try:
                return float(v or 0.0)
            except Exception:
                return 0.0

        # Most stores expose inventory on the variant (if inventory_management='shopify')
        qty = sum(_num(v.get("inventory_quantity")) for v in variants)

        vals = {
            "name": payload.get("title", "N/A"),
            "external_id": payload.get("id"),
            "connector_id": connector.id,
            "list_price": price,
            "quantity_on_hand": qty,
        }
        
        # ---- Image Processing ----
        image_url = self._extract_main_image_url(payload, 'shopify')
        if image_url:
            image_binary, stored_url = self._download_and_store_image(image_url)
            if image_binary:
                vals['image'] = image_binary
            vals['image_url'] = stored_url

        ecom_prod = self.search(
            [("external_id", "=", vals["external_id"]), ("connector_id", "=", connector.id)],
            limit=1,
        )
        if ecom_prod:
            ecom_prod.write(vals)
        else:
            ecom_prod = self.create(vals)

        # Link/create storable product
        prod_vals = {
            "name": ecom_prod.name,
            "list_price": ecom_prod.list_price,
            "type": "product",     # storable
            "sale_ok": True,
            "purchase_ok": False,
        }
        if ecom_prod.product_id:
            ecom_prod.product_id.write(prod_vals)
        else:
            product = self.env["product.product"].create(prod_vals)
            ecom_prod.product_id = product.id

        # Update stock quant using delta
        try:
            StockQuant = self.env["stock.quant"].sudo()
            stock_loc = self.env.ref("stock.stock_location_stock")
            current = StockQuant._get_available_quantity(ecom_prod.product_id, stock_loc)
            delta = (qty or 0.0) - (current or 0.0)
            if abs(delta) > 1e-6 and ecom_prod.product_id.type == "product":
                StockQuant._update_available_quantity(ecom_prod.product_id, stock_loc, delta)
        except Exception as e:
            _logger.warning("Shopify stock update failed for %s: %s", ecom_prod.product_id.display_name, e)

        return ecom_prod

    # Put this method inside EcomProduct
    def _inc_sales(self, qty, unit_price, adjust_stock=False):
        """Increment counters when an order line is imported.
        adjust_stock=False because your inventory is already synced from the catalog;
        if you want orders to reduce stock, set True.
        """
        qty = float(qty or 0.0)
        price = float(unit_price or 0.0)
        if qty <= 0:
            return
        self.sudo().write({
            "quantity_sold": (self.quantity_sold or 0.0) + qty,
            "total_revenue": (self.total_revenue or 0.0) + qty * price,
        })

        if adjust_stock and self.product_id and self.product_id.type == "product":
            # Optional: also decrement stock in Odoo
            StockQuant = self.env["stock.quant"].sudo()
            stock_loc = self.env.ref("stock.stock_location_stock")
            StockQuant._update_available_quantity(self.product_id, stock_loc, -qty)
    
    # ================================================================
    # WEBHOOK SUPPORT METHODS
    # ================================================================
    
    @api.model
    def create_or_update_from_webhook(self, connector, webhook_data, platform):
        """Create or update product from webhook data (idempotent)"""
        try:
            if platform == 'shopify':
                return self._process_shopify_product_webhook(connector, webhook_data)
            elif platform == 'youcan':
                return self._process_youcan_product_webhook(connector, webhook_data)
            else:
                raise ValueError(f"Unsupported platform: {platform}")
        except Exception as e:
            _logger.exception("Webhook product processing failed: %s", str(e))
            raise
    
    def _process_shopify_product_webhook(self, connector, data):
        """Process Shopify product webhook data"""
        external_id = str(data.get('id'))
        if not external_id:
            raise ValueError("Missing product ID in webhook data")
        
        # Find existing product or create new one
        existing = self.search([
            ('connector_id', '=', connector.id),
            ('external_id', '=', external_id),
            ('platform', '=', 'shopify')
        ], limit=1)
        
        # Extract product data
        product_data = {
            'name': data.get('title', 'Unknown Product'),
            'external_id': external_id,
            'connector_id': connector.id,
            'platform': 'shopify',
            'active': data.get('status') == 'active',
        }
        
        # ---- Image Processing ----
        image_url = self._extract_main_image_url(data, 'shopify')
        if image_url:
            image_binary, stored_url = self._download_and_store_image(image_url)
            if image_binary:
                product_data['image'] = image_binary
            product_data['image_url'] = stored_url
        
        # Handle variants and pricing
        variants = data.get('variants', [])
        if variants:
            # Use first variant for main product data
            first_variant = variants[0]
            product_data.update({
                'list_price': float(first_variant.get('price', 0.0)),
                'quantity_on_hand': float(first_variant.get('inventory_quantity', 0.0)),
            })
        
        if existing:
            # Update existing product
            existing.write(product_data)
            _logger.info("Updated Shopify product: %s (ID: %s)", product_data['name'], external_id)
            return existing
        else:
            # Create new product
            new_product = self.create(product_data)
            _logger.info("Created Shopify product: %s (ID: %s)", product_data['name'], external_id)
            return new_product
    
    def _process_youcan_product_webhook(self, connector, data):
        """Process YouCan product webhook data"""
        external_id = str(data.get('id'))
        if not external_id:
            raise ValueError("Missing product ID in webhook data")
        
        # Find existing product or create new one
        existing = self.search([
            ('connector_id', '=', connector.id),
            ('external_id', '=', external_id),
            ('platform', '=', 'youcan')
        ], limit=1)
        
        # Extract product data
        product_data = {
            'name': data.get('name', 'Unknown Product'),
            'external_id': external_id,
            'connector_id': connector.id,
            'platform': 'youcan',
            'active': data.get('is_active', True),
            'list_price': float(data.get('price', 0.0)),
            'quantity_on_hand': float(data.get('stock_quantity', 0.0)),
        }
        
        # ---- Image Processing ----
        image_url = self._extract_main_image_url(data, 'youcan')
        if image_url:
            image_binary, stored_url = self._download_and_store_image(image_url)
            if image_binary:
                product_data['image'] = image_binary
            product_data['image_url'] = stored_url
        
        if existing:
            # Update existing product
            existing.write(product_data)
            _logger.info("Updated YouCan product: %s (ID: %s)", product_data['name'], external_id)
            return existing
        else:
            # Create new product
            new_product = self.create(product_data)
            _logger.info("Created YouCan product: %s (ID: %s)", product_data['name'], external_id)
            return new_product
    
    @api.model
    def update_stock_from_webhook(self, connector, webhook_data, platform):
        """Update product stock from webhook data"""
        try:
            external_id = str(webhook_data.get('product_id') or webhook_data.get('id'))
            if not external_id:
                raise ValueError("Missing product ID in stock webhook data")
            
            # Find the product
            product = self.search([
                ('connector_id', '=', connector.id),
                ('external_id', '=', external_id),
                ('platform', '=', platform)
            ], limit=1)
            
            if not product:
                _logger.warning("Product not found for stock update: %s", external_id)
                return
            
            # Update stock quantity
            new_quantity = float(webhook_data.get('quantity', 0.0))
            product.write({'quantity_on_hand': new_quantity})
            
            # Update Odoo stock if linked
            if product.product_id and product.product_id.type == 'product':
                StockQuant = self.env["stock.quant"].sudo()
                stock_loc = self.env.ref("stock.stock_location_stock")
                current = StockQuant._get_available_quantity(product.product_id, stock_loc)
                delta = new_quantity - (current or 0.0)
                if abs(delta) > 1e-6:
                    StockQuant._update_available_quantity(product.product_id, stock_loc, delta)
            
            _logger.info("Updated stock for product %s: %s", product.name, new_quantity)
            
        except Exception as e:
            _logger.exception("Stock webhook processing failed: %s", str(e))
            raise
    
    # ---------------------------------------------------------------------
    # Push to Remote Platform Methods
    # ---------------------------------------------------------------------
    def action_push_to_platform(self):
        """Button action to push product to remote platform"""
        self.ensure_one()
        
        if not self.connector_id:
            raise UserError(_("Aucun connecteur associé à ce produit."))
        
        if self.external_id or self.is_pushed:
             raise UserError(_("Ce produit a déjà été poussé vers la plateforme (external_id: %s).") % self.external_id)
        
        try:
            if self.platform == 'youcan':
                self._push_to_youcan()
            elif self.platform == 'shopify':
                self._push_to_shopify()
            else:
                raise UserError(_("Plateforme non supportée: %s") % self.platform)
                
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _("Succès"),
                    'message': _("Produit poussé avec succès vers %s") % self.platform.title(),
                    'type': 'success',
                    'sticky': False,
                }
            }
            
        except Exception as e:
            _logger.exception("Failed to push product %s to %s: %s", self.name, self.platform, str(e))
            raise UserError(_("Erreur lors de la création du produit sur %s: %s") % (self.platform.title(), str(e)))
    
    def _push_to_youcan(self):
        """Push product to YouCan platform with images support"""
        connector = self.connector_id
        
        # Verify connector is YouCan and authorized
        if connector.platform != 'youcan':
            raise UserError(_("Le connecteur doit être de type YouCan"))
        
        if not connector.access_token:
            raise UserError(
                _("Le connecteur YouCan '%s' n'est pas autorisé. "
                  "Veuillez cliquer sur 'Autoriser' pour obtenir un token d'accès.") % connector.name
            )
        
        # Build minimal payload that YouCan accepts
        product_data = {
            'name': self.name,
            'price': float(self.list_price),
            'has_variants': False,  # Initially set to false
        }
        
        # Add optional but safe fields only if available
        if self.product_id and self.product_id.default_code:
            product_data['sku'] = self.product_id.default_code
        
        if self.product_id and self.product_id.description_sale:
            product_data['description'] = self.product_id.description_sale
        
        # Add inventory tracking if available
        if hasattr(self, 'qty_available'):
            product_data['track_inventory'] = True
            product_data['inventory'] = int(self.qty_available)
        
        try:
            # Step 1: Create product first without images for better reliability
            response = connector._youcan_api_call('POST', 'products', product_data)
            
            if response and 'id' in response:
                external_id = str(response['id'])
                self.write({
                    'external_id': external_id,
                    'is_pushed': True,
                    'push_date': fields.Datetime.now(),
                })
                _logger.info(f"Successfully created YouCan product with ID: {external_id}")
                
                # Step 2: Attach images after product creation
                images_data = self._prepare_youcan_images(connector)
                if images_data['urls'] or images_data['media_ids']:
                    try:
                        connector._youcan_attach_images(
                            external_id, 
                            urls=images_data['urls'], 
                            media_ids=images_data['media_ids']
                        )
                        _logger.info(f"Successfully attached images to YouCan product {external_id}")
                    except Exception as img_error:
                        _logger.warning(f"Product created but image attachment failed: {str(img_error)}")
                        # Don't fail the entire operation if only images fail
                        pass
                
                _logger.info("Successfully pushed product %s to YouCan with ID: %s", self.name, external_id)
            else:
                raise UserError(_("Réponse invalide de l'API YouCan: %s") % response)
                
        except Exception as e:
            _logger.error("Failed to push product %s to YouCan: %s", self.name, str(e))
            raise
    
    def _prepare_youcan_images(self, connector):
        """
        Prepare images for YouCan product creation
        Returns a dict with separate lists: {"urls": [...], "media_ids": [...]}
        """
        urls = []
        media_ids = []
        
        # Handle public URL images (preferred method)
        if self.image_url:
            try:
                # Validate URL format
                if self.image_url.startswith(('http://', 'https://')):
                    urls.append(self.image_url)
                    _logger.info(f"Added public URL image: {self.image_url}")
                else:
                    _logger.warning(f"Invalid image URL format: {self.image_url}")
            except Exception as e:
                _logger.warning(f"Error processing image URL {self.image_url}: {str(e)}")
        
        # Handle binary images from Odoo fields
        binary_images = []
        
        # Check main image field
        if self.image:
            binary_images.append(('image', self.image))
        
        # Check medium and small images if they exist and are different
        if hasattr(self, 'image_medium') and self.image_medium and self.image_medium != self.image:
            binary_images.append(('image_medium', self.image_medium))
        
        if hasattr(self, 'image_small') and self.image_small and self.image_small != self.image:
            binary_images.append(('image_small', self.image_small))
        
        # Upload binary images to YouCan media endpoint
        for field_name, image_data in binary_images:
            if not image_data:
                continue
                
            try:
                # Generate filename based on product and field
                filename = f"product_{self.id}_{field_name}.jpg"
                
                # Upload to YouCan media endpoint
                media_result = connector._upload_youcan_media(image_data, filename)
                
                if media_result:
                    # Determine if result is URL or media ID
                    if isinstance(media_result, str) and media_result.startswith(('http://', 'https://')):
                        urls.append(media_result)
                        _logger.info(f"Successfully uploaded {field_name} as URL: {media_result}")
                    else:
                        # Treat as media ID
                        media_ids.append(str(media_result))
                        _logger.info(f"Successfully uploaded {field_name} as media ID: {media_result}")
                else:
                    _logger.warning(f"Failed to upload {field_name}: no result returned")
                    
            except Exception as e:
                _logger.error(f"Error uploading {field_name} to YouCan: {str(e)}")
                # Continue with other images even if one fails
                continue
        
        # Limit number of images if YouCan has restrictions
        max_images = 10  # Adjust based on YouCan's actual limit
        total_images = len(urls) + len(media_ids)
        if total_images > max_images:
            _logger.warning(f"Too many images ({total_images}), limiting to {max_images}")
            # Prioritize URLs over media IDs, then trim
            if len(urls) > max_images:
                urls = urls[:max_images]
                media_ids = []
            else:
                remaining = max_images - len(urls)
                media_ids = media_ids[:remaining]
        
        _logger.info(f"Prepared {len(urls)} URL images and {len(media_ids)} media ID images for YouCan")
        return {"urls": urls, "media_ids": media_ids}
    
    def _push_to_shopify(self):
        """Push product to Shopify platform with images"""
        connector = self.connector_id
        
        # Verify connector is Shopify and authorized
        if connector.platform != 'shopify':
            raise UserError(_("Le connecteur doit être de type Shopify"))
        
        if not connector.shop_token:
            raise UserError(
                _("Le connecteur Shopify '%s' n'est pas autorisé. "
                  "Veuillez cliquer sur 'Autoriser' pour obtenir un token d'accès.") % connector.name
            )
        
        # Step 1: Create product first (without images for robustness)
        product_data = {
            'product': {
                'title': self.name,
                'status': 'active' if self.active else 'draft',
                'variants': [{
                    'price': str(self.list_price),
                    'inventory_quantity': int(self.quantity_on_hand),
                    'inventory_management': 'shopify',
                }]
            }
        }
        
        # Add description if linked to Odoo product
        if self.product_id and self.product_id.description_sale:
            product_data['product']['body_html'] = self.product_id.description_sale
        
        # Add SKU if available
        if self.product_id and self.product_id.default_code:
            product_data['product']['variants'][0]['sku'] = self.product_id.default_code
        
        try:
            # Call Shopify API to create product
            response = connector._shopify_api_call('POST', 'products.json', product_data)
            
            if not response or 'product' not in response or 'id' not in response['product']:
                raise UserError(_("Réponse invalide de l'API Shopify: %s") % response)
            
            external_id = str(response['product']['id'])
            shopify_product_id = response['product']['id']
            
            # Update product with Shopify ID
            self.write({
                'external_id': external_id,
                'is_pushed': True,
                'push_date': fields.Datetime.now(),
            })
            
            _logger.info("Successfully created Shopify product %s with ID: %s", self.name, external_id)
            
            # Step 2: Upload images after product creation
            self._upload_shopify_images(connector, shopify_product_id)
                
        except Exception as e:
            _logger.error("Failed to push product %s to Shopify: %s", self.name, str(e))
            raise
    
    def _upload_shopify_images(self, connector, shopify_product_id):
        """Upload images to Shopify product after creation"""
        images_uploaded = 0
        
        # Upload public URL images first (if available)
        if self.image_url:
            try:
                image_data = {
                    'image': {
                        'src': self.image_url
                    }
                }
                
                response = connector._shopify_api_call(
                    'POST', 
                    f'products/{shopify_product_id}/images.json', 
                    image_data
                )
                
                if response and 'image' in response:
                    images_uploaded += 1
                    _logger.info("Successfully uploaded image URL to Shopify product %s: %s", 
                               shopify_product_id, self.image_url)
                else:
                    _logger.warning("Failed to upload image URL to Shopify: %s", response)
                    
            except Exception as e:
                _logger.warning("Error uploading image URL to Shopify product %s: %s", 
                              shopify_product_id, str(e))
        
        # Upload Odoo binary images (base64)
        if self.image:
            try:
                # Get base64 image data without data URI prefix
                image_base64 = base64.b64encode(base64.b64decode(self.image)).decode('utf-8')
                
                # Determine filename
                filename = f"product_{self.id}.jpg"
                if self.product_id and self.product_id.default_code:
                    filename = f"{self.product_id.default_code}.jpg"
                
                image_data = {
                    'image': {
                        'attachment': image_base64,
                        'filename': filename
                    }
                }
                
                response = connector._shopify_api_call(
                    'POST', 
                    f'products/{shopify_product_id}/images.json', 
                    image_data
                )
                
                if response and 'image' in response:
                    images_uploaded += 1
                    _logger.info("Successfully uploaded binary image to Shopify product %s (filename: %s)", 
                               shopify_product_id, filename)
                else:
                    _logger.warning("Failed to upload binary image to Shopify: %s", response)
                    
            except Exception as e:
                _logger.warning("Error uploading binary image to Shopify product %s: %s", 
                              shopify_product_id, str(e))
        
        if images_uploaded > 0:
            _logger.info("Successfully uploaded %d image(s) to Shopify product %s", 
                       images_uploaded, shopify_product_id)
        else:
            _logger.info("No images were uploaded for Shopify product %s", shopify_product_id)

    def action_recompute_sales_stats(self):
        """Recompute quantity_sold and total_revenue from ecom.order.line records.
        This method provides a way to ensure consistency and handle backfill scenarios.
        """
        for product in self:
            # Get all order lines for this product with effective_qty > 0
            order_lines = self.env['ecom.order.line'].search([
                ('ecom_product_id', '=', product.id),
                ('effective_qty', '>', 0)
            ])
            
            # Calculate totals
            total_qty = sum(line.effective_qty for line in order_lines)
            total_revenue = sum(line.effective_qty * line.price_unit for line in order_lines)
            
            # Update the product
            old_qty = product.quantity_sold
            old_revenue = product.total_revenue
            
            product.sudo().write({
                'quantity_sold': total_qty,
                'total_revenue': total_revenue
            })
            
            _logger.info(
                "Recomputed sales stats for product %s (ID: %d): "
                "quantity_sold %s -> %s, total_revenue %s -> %s",
                product.name, product.id, old_qty, total_qty, old_revenue, total_revenue
            )

# -------------------------------------------------------------------------
# Extension du modèle standard pour voir le lien inverse
# -------------------------------------------------------------------------
class ProductProduct(models.Model):
    _inherit = "product.product"

    ecom_product_ids = fields.One2many(
        "ecom.product",
        "product_id",
        string="Produits e-commerce liés",
    )
