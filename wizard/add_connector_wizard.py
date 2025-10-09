# -*- coding: utf-8 -*-
import base64
import requests
from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class EcomAddConnectorWizard(models.TransientModel):
    _name = 'ecom.add.connector.wizard'
    _description = 'Add Scraped Products to Connector'

    product_ids = fields.Many2many('ecom.market.product', required=True)
    backend_id = fields.Many2one('ecom.connector', required=True, domain=[('platform','in',['shopify','youcan'])])
    mode = fields.Selection([('create','Créer nouveau'), ('link','Lier existant')], default='create', required=True)
    product_tmpl_id = fields.Many2one('product.template')

    # mapping fields
    name = fields.Char(string='Nom du produit')
    list_price = fields.Float(string='Prix de vente')
    default_code = fields.Char(string='Référence interne (SKU)')
    barcode = fields.Char(string='Code-barres')
    categ_id = fields.Many2one('product.category', string='Catégorie')
    brand_name = fields.Char(string='Marque')
    website_published = fields.Boolean(string='Publié sur le site web', default=True)
    compare_at_price = fields.Float(string='Prix comparé')
    tags = fields.Char(string='Tags')
    currency_id = fields.Many2one('res.currency', string='Devise', 
                                 default=lambda self: self.env.company.currency_id)
    publish = fields.Boolean(string='Publier sur le canal', default=True)
    
    # Display fields
    product_count = fields.Integer(string='Nombre de produits', compute='_compute_product_count')
    
    @api.depends('product_ids')
    def _compute_product_count(self):
        for wizard in self:
            wizard.product_count = len(wizard.product_ids)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        active_ids = self.env.context.get('active_ids', [])
        if active_ids:
            res['product_ids'] = [(6, 0, active_ids)]
            prods = self.env['ecom.market.product'].browse(active_ids)
            if len(prods) == 1:
                p = prods[0]
                res.update({
                    'name': p.title,
                    'list_price': p.price or 0.0,
                    'compare_at_price': p.price_compare_at,
                    'default_code': p.external_id and p.external_id.split('/')[-1],
                })
                # Try to find category by name
                if p.category:
                    category = self.env['product.category'].search([
                        ('name', 'ilike', p.category)
                    ], limit=1)
                    if category:
                        res['categ_id'] = category.id
                # Pre-fill brand_name if available
                if p.brand:
                    res['brand_name'] = p.brand
        return res
    
    @api.onchange('mode')
    def _onchange_mode(self):
        """Clear product_tmpl_id when switching to create mode"""
        if self.mode == 'create':
            self.product_tmpl_id = False

    def _download_and_attach_image(self, url, product_tmpl):
        """Download image from URL and attach to product"""
        if not url:
            return
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            image_data = base64.b64encode(response.content)
            product_tmpl.write({'image_1920': image_data})
            
        except Exception as e:
            _logger.warning(f"Failed to download image from {url}: {str(e)}")

    def _prepare_template_vals(self, scraped, wiz):
        """Prepare values for product.template creation"""
        vals = {
            'name': wiz.name or scraped.title or 'Produit importé',
            'list_price': wiz.list_price or scraped.price or 0.0,
            'standard_price': (wiz.list_price or scraped.price or 0.0) * 0.6,  # Cost price estimation
            'type': 'product',
            'sale_ok': True,
            'purchase_ok': True,
            'website_published': wiz.website_published,
        }
        
        if wiz.barcode:
            vals['barcode'] = wiz.barcode
        
        if wiz.default_code:
            vals['default_code'] = wiz.default_code
        
        if wiz.categ_id:
            vals['categ_id'] = wiz.categ_id.id
        
        # Brand name is included in description_sale instead of separate field
        
        # Add description from scraped data
        description_parts = []
        if scraped.brand:
            description_parts.append(f"Marque: {scraped.brand}")
        if scraped.category:
            description_parts.append(f"Catégorie: {scraped.category}")
        if scraped.rating_avg:
            description_parts.append(f"Note: {scraped.rating_avg}/5")
        if scraped.review_count:
            description_parts.append(f"Avis: {scraped.review_count}")
        
        if description_parts:
            vals['description_sale'] = "\n".join(description_parts)
        
        return vals

    def _export_to_backend(self, backend, product_tmpl):
        """Export product to the selected backend"""
        if backend.platform == 'shopify':
            return self._export_to_shopify(backend, product_tmpl)
        elif backend.platform == 'youcan':
            return self._export_to_youcan(backend, product_tmpl)
        else:
            raise UserError(_("Type de backend non supporté: %s") % backend.platform)
    
    def _export_to_shopify(self, backend, product_tmpl):
        """Export product to Shopify"""
        try:
            # Create ecom.product record and push to Shopify
            ecom_product = self.env['ecom.product'].create({
                'name': product_tmpl.name,
                'connector_id': backend.id,
                'product_id': product_tmpl.product_variant_ids[0].id if product_tmpl.product_variant_ids else False,
                'list_price': product_tmpl.list_price,
                'quantity_on_hand': product_tmpl.qty_available if hasattr(product_tmpl, 'qty_available') else 0,
                'active': True,
            })
            
            # Copy image from product template if available
            if product_tmpl.image_1920:
                ecom_product.image = product_tmpl.image_1920
            
            # Push to Shopify using the real method
            ecom_product._push_to_shopify()
            
            return ecom_product.external_id
            
        except Exception as e:
            _logger.error(f"Shopify export failed: {str(e)}")
            raise UserError(_("Erreur lors de l'export Shopify: %s") % str(e))
    
    def _export_to_youcan(self, backend, product_tmpl):
        """Export product to YouCan"""
        try:
            # Create ecom.product record and push to YouCan
            ecom_product = self.env['ecom.product'].create({
                'name': product_tmpl.name,
                'connector_id': backend.id,
                'product_id': product_tmpl.product_variant_ids[0].id if product_tmpl.product_variant_ids else False,
                'list_price': product_tmpl.list_price,
                'quantity_on_hand': product_tmpl.qty_available if hasattr(product_tmpl, 'qty_available') else 0,
                'active': True,
            })
            
            # Copy image from product template if available
            if product_tmpl.image_1920:
                ecom_product.image = product_tmpl.image_1920
            
            # Push to YouCan using the real method
            ecom_product._push_to_youcan()
            
            return ecom_product.external_id
            
        except Exception as e:
            _logger.error(f"YouCan export failed: {str(e)}")
            raise UserError(_("Erreur lors de l'export YouCan: %s") % str(e))

    def action_confirm(self):
        """Process the wizard and export products to connector"""
        self.ensure_one()
        
        if not self.product_ids:
            raise UserError(_("Aucun produit sélectionné."))
        
        if not self.backend_id:
            raise UserError(_("Veuillez sélectionner un backend connecteur."))
        
        # Check if backend is authorized
        if not self.backend_id.is_authorized:
            raise UserError(_("Le backend %s n'est pas autorisé. Veuillez d'abord l'autoriser.") % self.backend_id.name)
        
        if self.mode == 'link' and not self.product_tmpl_id:
            raise UserError(_("Veuillez sélectionner un produit Odoo à lier."))
        
        success_count = 0
        error_count = 0
        
        for product in self.product_ids:
            try:
                self._process_single_product(product)
                success_count += 1
            except Exception as e:
                error_count += 1
                product.write({
                    'sync_state': 'fail',
                    'sync_message': str(e)
                })
                _logger.error(f"Error processing product {product.id}: {str(e)}")
        
        # Show result message
        message = _("Traitement terminé: %d succès, %d erreurs") % (success_count, error_count)
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Résultat'),
                'message': message,
                'type': 'success' if error_count == 0 else 'warning',
                'sticky': False,
            }
        }
    
    def _process_single_product(self, product):
        """Process a single scraped product"""
        product_tmpl = None
        
        try:
            if self.mode == 'create':
                # Create new product template
                vals = self._prepare_template_vals(product, self)
                _logger.info(f"Creating product template with vals: {vals}")
                product_tmpl = self.env['product.template'].create(vals)
                
                # Download and attach image
                if product.image_url:
                    self._download_and_attach_image(product.image_url, product_tmpl)
            
            elif self.mode == 'link':
                # Use existing product template
                product_tmpl = self.product_tmpl_id
            
            if not product_tmpl:
                raise UserError(_("Aucun produit template créé ou sélectionné"))
            
            # Export to backend
            _logger.info(f"Exporting product {product_tmpl.name} to backend {self.backend_id.name}")
            external_id = self._export_to_backend(self.backend_id, product_tmpl)
            
            if not external_id:
                raise UserError(_("L'export vers le backend a échoué - aucun ID externe retourné"))
            
            # Update scraped product with sync info
            product.write({
                'product_tmpl_id': product_tmpl.id,
                'connector_id': self.backend_id.id,
                'external_pushed_id': external_id,
                'sync_state': 'done',
                'sync_message': _('Exporté avec succès vers %s') % self.backend_id.name
            })
            
        except Exception as e:
            _logger.error(f"Error processing product {product.title}: {str(e)}")
            raise e
