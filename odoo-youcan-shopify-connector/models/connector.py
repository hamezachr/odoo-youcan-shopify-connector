# addons/ecommerce_connector/models/connector.py
# -*- coding: utf-8 -*-
import logging
import time
import requests
from urllib.parse import urlencode

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class EcomConnector(models.Model):
    """
    Fiche de connexion à une plateforme e‑commerce :
      • YouCan  (OAuth v2)
      • Shopify (OAuth v2 – token permanent)
    Propose les boutons : Autoriser / Sync produits / Sync commandes
    """
    _name = "ecom.connector"
    _description = "Connecteur e‑commerce"
    _inherit = ["youcan.mixin", "shopify.mixin"]

    # ------------------------------------------------------------------
    # Champs
    # ------------------------------------------------------------------
    name = fields.Char(required=True)
    platform = fields.Selection(
        [("youcan", "YouCan"), ("shopify", "Shopify")],
        default="youcan",
        required=True,
    )

    # --- YouCan -------------------------------------------------------
    client_id     = fields.Char()
    client_secret = fields.Char()
    access_token  = fields.Char(readonly=True)
    refresh_token = fields.Char(readonly=True)
    expires_at    = fields.Float(readonly=True)

    # --- Shopify ------------------------------------------------------
    shop_domain = fields.Char()                 # ex: myshop.myshopify.com
    api_key     = fields.Char()
    api_secret  = fields.Char()
    shop_token  = fields.Char(readonly=True)

    @api.onchange('shop_domain')
    def _onchange_shop_domain(self):
        """Nettoie automatiquement le shop_domain lors de la saisie."""
        if self.shop_domain:
            # Supprime les espaces et convertit en minuscules
            domain = self.shop_domain.strip().lower()
            # Supprime http:// ou https://
            if domain.startswith('http://'):
                domain = domain[7:]
            elif domain.startswith('https://'):
                domain = domain[8:]
            # Ajoute .myshopify.com si pas déjà présent
            if not domain.endswith('.myshopify.com'):
                if '.' not in domain:
                    domain = f"{domain}.myshopify.com"
            self.shop_domain = domain

    @api.depends('access_token', 'shop_token', 'platform')
    def _compute_is_authorized(self):
        """Calcule si le connecteur est autorisé selon la plateforme."""
        for record in self:
            if record.platform == 'youcan':
                record.is_authorized = bool(record.access_token)
            elif record.platform == 'shopify':
                record.is_authorized = bool(record.shop_token)
            else:
                record.is_authorized = False

    # --- Infos diverses ----------------------------------------------
    last_sync_products = fields.Datetime()
    last_sync_orders   = fields.Datetime()
    
    # --- Champ calculé pour l'autorisation ----------------------------
    is_authorized = fields.Boolean(compute="_compute_is_authorized", store=False)

    # ------------------------------------------------------------------
    # Bouton “Autoriser”
    # ------------------------------------------------------------------
    def action_authorize(self):
        """Redirige vers la page OAuth de la plateforme choisie."""
        self.ensure_one()
        if self.platform == "youcan":
            url = self._build_youcan_auth_url()
        else:  # shopify
            scopes = [
                "read_products", "read_orders",   # produits + commandes
                "read_customers","read_inventory","read_locations", "write_products",
                "write_orders","write_customers","write_inventory"
            ]
            url = self._shopify_auth_url(self, scopes)
        return {
            "type": "ir.actions.act_url",
            "target": "new",
            "url": url,
        }

    # ------------------------------------------------------------------
    # Bouton “Sync produits”
    # ------------------------------------------------------------------
    def action_sync_products(self):
        self.ensure_one()
        self._check_authorized()

        if self.platform == "youcan":
            return self._sync_youcan_products()
        else:
            return self._sync_shopify_products()

    # ------------------------------------------------------------------
    # Bouton “Sync commandes”
    # ------------------------------------------------------------------
    def action_sync_orders(self):
        self.ensure_one()
        self._check_authorized()

        if self.platform == "youcan":
            return self._sync_youcan_orders()
        else:
            return self._sync_shopify_orders()

    # ------------------------------------------------------------------
    # YouCan – produits
    # ------------------------------------------------------------------
    def _sync_youcan_products(self):
        log = self._start_log("product")
        page = total = 0
        try:
            while True:
                page += 1
                params = {"page": page, "limit": 100, "include": "variants"}
                try:
                    data = self.youcan_get(self, "products", params)
                except Exception:
                    # some tenants use "with" instead of "include"
                    params = {"page": page, "limit": 100, "with": "variants"}
                    data = self.youcan_get(self, "products", params)

                rows = data.get("data") or []
                for prod in rows:
                    self.env["ecom.product"].create_from_youcan(self, prod)
                total += len(rows)
                if not data.get("links", {}).get("next"):
                    break

            self._finish_log(log, total, "products")
            self.last_sync_products = fields.Datetime.now()
        except Exception as exc:
            self._error_log(log, exc, "Product")
        return self._toast(_("Synchronisation produits"), log.message)

    # ------------------------------------------------------------------
    # YouCan – commandes
    # ------------------------------------------------------------------
    def _sync_youcan_orders(self):
        log = self._start_log("order")
        page = total = 0
        try:
            while True:
                page += 1
                data = self.youcan_get(
                    self,
                    "orders",
                    {"page": page, "limit": 100, "include": "customer"},
                )
                rows = data.get("data") or []
                for order in rows:
                    self.env["ecom.order"].create_from_youcan(self, order)
                total += len(rows)
                if not data.get("links", {}).get("next"):
                    break
            self._finish_log(log, total, "commandes")
            self.last_sync_orders = fields.Datetime.now()
        except Exception as exc:
            self._error_log(log, exc, "Order")
        return self._toast(_("Synchronisation commandes"), log.message)

    # ------------------------------------------------------------------
    # Shopify – produits
    # ------------------------------------------------------------------
    # def _sync_shopify_products(self):
    #     log = self._start_log("product")
    #     page = total = 0
    #     try:
    #         while True:
    #             page += 1
    #             data = self.s_get(self, "products", {"limit": 250, "page": page})
    #             rows = data.get("products") or []
    #             for prod in rows:
    #                 self.env["ecom.product"].create_from_shopify(self, prod)
    #             total += len(rows)
    #             if len(rows) < 250:
    #                 break
    #         self._finish_log(log, total, "products")
    #         self.last_sync_products = fields.Datetime.now()
    #     except Exception as exc:
    #         self._error_log(log, exc, "Product")
    #     return self._toast(_("Synchronisation produits Shopify"), log.message)

    # ------------------------------------------------------------------
    # Shopify – commandes
    # ------------------------------------------------------------------
    # def _sync_shopify_orders(self):
    #     log = self._start_log("order")
    #     page = total = 0
    #     try:
    #         while True:
    #             page += 1
    #             data = self.s_get(self, "orders", {"status": "any", "limit": 250, "page": page})
    #             rows = data.get("orders") or []
    #             for order in rows:
    #                 self.env["ecom.order"].create_from_shopify(self, order)
    #             total += len(rows)
    #             if len(rows) < 250:
    #                 break
    #         self._finish_log(log, total, "commandes")
    #         self.last_sync_orders = fields.Datetime.now()
    #     except Exception as exc:
    #         self._error_log(log, exc, "Order")
    #     return self._toast(_("Synchronisation commandes Shopify"), log.message)

    # ------------------------------------------------------------------
    # Helpers généraux
    # ------------------------------------------------------------------
    def _start_log(self, sync_type):
        return self.env["ecom.sync.log"].create(
            {"connector_id": self.id, "sync_type": sync_type, "status": "success"}
        )

    def _finish_log(self, log, total, label):
        log.message = _("%d %s synchronisés.", total, label)

    def _error_log(self, log, exc, label):
        log.status = "error"
        log.message = str(exc)
        _logger.exception("%s sync failed", label)
        raise UserError(_("Erreur de synchronisation : %s") % exc)

    def _toast(self, title, message):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": title, "message": message, "type": "success"},
        }

    # ------------------------------------------------------------------
    # Méthodes de refresh OAuth YouCan
    # ------------------------------------------------------------------
    def _should_refresh_youcan(self, margin_hours=72):
        """Vérifie si le token YouCan doit être rafraîchi.
        
        Args:
            margin_hours (int): Nombre d'heures avant expiration pour déclencher le refresh
            
        Returns:
            bool: True si le token doit être rafraîchi
        """
        self.ensure_one()
        if not self.refresh_token or not self.expires_at:
            return False
            
        # Calcule le timestamp de déclenchement du refresh
        margin_seconds = margin_hours * 3600
        refresh_threshold = time.time() + margin_seconds
        
        return self.expires_at < refresh_threshold
    
    def _refresh_youcan_token(self):
        """Rafraîchit le token d'accès YouCan en utilisant le refresh_token."""
        self.ensure_one()
        
        if not self.refresh_token:
            raise UserError(_("Aucun refresh_token disponible pour le connecteur %s") % self.name)
            
        url = "https://seller-area.youcan.shop/admin/oauth/token"
        data = {
            'grant_type': 'refresh_token',
            'refresh_token': self.refresh_token,
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'redirect_uri': self._callback_url("youcan")
        }
        
        try:
            response = requests.post(url, data=data, timeout=30)
            response.raise_for_status()
            
            token_data = response.json()
            
            # Mise à jour des tokens
            self.write({
                'access_token': token_data.get('access_token'),
                'refresh_token': token_data.get('refresh_token', self.refresh_token),  # Garde l'ancien si pas renvoyé
                'expires_at': time.time() + token_data.get('expires_in', 3600)
            })
            
            _logger.info("[YouCan] Token rafraîchi pour le connecteur %s", self.name)
            
        except requests.exceptions.RequestException as e:
            error_msg = _("Erreur lors du refresh du token YouCan pour %s: %s") % (self.name, str(e))
            _logger.error(error_msg)
            
            # Créer un message sur le connecteur
            self.message_post(
                body=error_msg,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
            raise UserError(error_msg)
        except Exception as e:
            error_msg = _("Erreur inattendue lors du refresh du token YouCan pour %s: %s") % (self.name, str(e))
            _logger.error(error_msg)
            
            self.message_post(
                body=error_msg,
                message_type='notification', 
                subtype_xmlid='mail.mt_note'
            )
            raise UserError(error_msg)
    @api.model
    def _cron_sync_products(self):
        """Cron global : synchronise les produits pour *tous* les connecteurs.
        Ignore ceux non autorisés ou en erreur (log + continue).
        Retourne True pour ne pas bloquer le job Odoo.
        """
        # Prevent concurrent executions with a simple lock
        lock_key = 'ecom_sync_products_lock'
        if self.env['ir.config_parameter'].sudo().get_param(lock_key):
            _logger.info("[CRON] Product sync already running, skipping")
            return True
            
        try:
            # Set lock
            self.env['ir.config_parameter'].sudo().set_param(lock_key, 'true')
            self.env.cr.commit()
            
            connectors = self.sudo().search([])
            for conn in connectors:
                try:
                    conn._check_authorized()
                except Exception:  # pas autorisé → on saute
                    _logger.info("[CRON] %s non autorisé, skip produits", conn.display_name)
                    continue
                try:
                    if conn.platform == "youcan":
                        conn._sync_youcan_products()
                    else:  # shopify
                        conn._sync_shopify_products()
                except Exception:
                    _logger.exception("[CRON] Sync produits échouée pour connecteur %s", conn.display_name)
        finally:
            # Release lock
            self.env['ir.config_parameter'].sudo().set_param(lock_key, '')
            self.env.cr.commit()
        return True

    @api.model
    def _cron_refresh_oauth_tokens(self):
        """Cron global : rafraîchit les tokens OAuth pour tous les connecteurs YouCan.
        Ignore ceux non autorisés ou en erreur (log + continue).
        Retourne True pour ne pas bloquer le job Odoo.
        """
        # Prevent concurrent executions with a simple lock
        lock_key = 'ecom_refresh_tokens_lock'
        if self.env['ir.config_parameter'].sudo().get_param(lock_key):
            _logger.info("[CRON] OAuth refresh already running, skipping")
            return True
            
        try:
            # Set lock
            self.env['ir.config_parameter'].sudo().set_param(lock_key, 'true')
            self.env.cr.commit()
            
            connectors = self.sudo().search([('platform', '=', 'youcan')])
            for conn in connectors:
                try:
                    if conn._should_refresh_youcan(72):
                        _logger.info("[CRON] Refreshing YouCan token for connector %s", conn.name)
                        conn._refresh_youcan_token()
                    else:
                        _logger.debug("[CRON] YouCan token for connector %s does not need refresh", conn.name)
                except Exception:
                    _logger.exception("[CRON] OAuth refresh failed for connector %s", conn.name)
                    # Continue with other connectors
                    continue
        finally:
            # Release lock
            self.env['ir.config_parameter'].sudo().set_param(lock_key, '')
            self.env.cr.commit()
        return True

    @api.model
    def _cron_sync_orders(self):
        """Cron global : synchronise les commandes pour *tous* les connecteurs."""
        # Prevent concurrent executions with a simple lock
        lock_key = 'ecom_sync_orders_lock'
        if self.env['ir.config_parameter'].sudo().get_param(lock_key):
            _logger.info("[CRON] Order sync already running, skipping")
            return True
            
        try:
            # Set lock
            self.env['ir.config_parameter'].sudo().set_param(lock_key, 'true')
            self.env.cr.commit()
            
            connectors = self.sudo().search([])
            for conn in connectors:
                try:
                    conn._check_authorized()
                except Exception:
                    _logger.info("[CRON] %s non autorisé, skip commandes", conn.display_name)
                    continue
                try:
                    if conn.platform == "youcan":
                        conn._sync_youcan_orders()
                    else:  # shopify
                        conn._sync_shopify_orders()
                except Exception:
                    _logger.exception("[CRON] Sync commandes échouée pour connecteur %s", conn.display_name)
        finally:
            # Release lock
            self.env['ir.config_parameter'].sudo().set_param(lock_key, '')
            self.env.cr.commit()
        return True
    # Vérifie qu’on possède le token adéquat
    def _check_authorized(self):
        if self.platform == "youcan" and not self.access_token:
            raise UserError(_("Veuillez d’abord autoriser le connecteur YouCan."))
        if self.platform == "shopify" and not self.shop_token:
            raise UserError(_("Veuillez d’abord autoriser le connecteur Shopify."))

    # ---------------- YouCan: URL OAuth --------------------------------
    def _build_youcan_auth_url(self):
        self.ensure_one()
        scopes = ["read-products", "edit-products","read-orders", "edit-orders", "read-customers", "edit-customers", "read-rest-hooks", "edit-rest-hooks","upload-media"  ]
        params = [
            ("client_id", self.client_id),
            ("redirect_uri", self._callback_url("youcan")),
            ("response_type", "code"),
        ] + [("scope[]", s) for s in scopes]
        base = "https://seller-area.youcan.shop/admin/oauth/authorize"
        return f"{base}?{urlencode(params, doseq=True)}"

    # ---------------- URL callback (YouCan et Shopify) -----------------
    def _callback_url(self, platform):
        base = self.env["ir.config_parameter"].sudo().get_param("web.base.url")
        return f"{base}/{platform}/oauth/{self.id}"

    # ------------------------------------------------------------------
    # Unlink : nettoyage des tokens
    # ------------------------------------------------------------------
    # ================================================================
    # WEBHOOK MANAGEMENT METHODS
    # ================================================================
    
    def register_webhooks(self):
        """Register webhooks for this connector"""
        self.ensure_one()
        if not self.is_authorized:
            raise UserError(_("Connector must be authorized before registering webhooks"))
        
        if self.platform == 'shopify':
            return self._register_shopify_webhooks()
        elif self.platform == 'youcan':
            return self._register_youcan_webhooks()
        else:
            raise UserError(_("Unsupported platform for webhooks: %s") % self.platform)
    
    def _register_shopify_webhooks(self):
        """Register Shopify webhooks"""
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        webhook_endpoints = [
            {
                'topic': 'products/create',
                'address': f"{base_url}/webhook/shopify/product/create",
                'format': 'json'
            },
            {
                'topic': 'products/update',
                'address': f"{base_url}/webhook/shopify/product/update",
                'format': 'json'
            },
            {
                'topic': 'orders/create',
                'address': f"{base_url}/webhook/shopify/order/create",
                'format': 'json'
            },
            {
                'topic': 'orders/updated',
                'address': f"{base_url}/webhook/shopify/order/update",
                'format': 'json'
            },
        ]
        
        registered_webhooks = []
        for webhook_data in webhook_endpoints:
            try:
                response = self._shopify_api_call('POST', 'webhooks.json', {
                    'webhook': webhook_data
                })
                if response and 'webhook' in response:
                    registered_webhooks.append(response['webhook'])
                    _logger.info("Registered Shopify webhook: %s -> %s", 
                               webhook_data['topic'], webhook_data['address'])
            except Exception as e:
                _logger.warning("Failed to register Shopify webhook %s: %s", 
                              webhook_data['topic'], str(e))
        
        return registered_webhooks
    
    def _register_youcan_webhooks(self):
        """Register YouCan webhooks"""
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        webhook_endpoints = [
            {
                'event': 'product.created',
                'url': f"{base_url}/webhook/youcan/product/create"
            },
            {
                'event': 'product.updated',
                'url': f"{base_url}/webhook/youcan/product/update"
            },
            {
                'event': 'product.stock_updated',
                'url': f"{base_url}/webhook/youcan/product/stock"
            },
            {
                'event': 'order.created',
                'url': f"{base_url}/webhook/youcan/order/create"
            },
            {
                'event': 'order.updated',
                'url': f"{base_url}/webhook/youcan/order/update"
            },
        ]
        
        registered_webhooks = []
        for webhook_data in webhook_endpoints:
            try:
                response = self._youcan_api_call('POST', 'webhooks', webhook_data)
                if response:
                    registered_webhooks.append(response)
                    _logger.info("Registered YouCan webhook: %s -> %s", 
                               webhook_data['event'], webhook_data['url'])
            except Exception as e:
                _logger.warning("Failed to register YouCan webhook %s: %s", 
                              webhook_data['event'], str(e))
        
        return registered_webhooks
    
    def unregister_webhooks(self):
        """Unregister all webhooks for this connector"""
        if self.platform == 'shopify':
            return self._unregister_shopify_webhooks()
        elif self.platform == 'youcan':
            return self._unregister_youcan_webhooks()
    
    def _unregister_shopify_webhooks(self):
        """Unregister all Shopify webhooks"""
        try:
            response = self._shopify_api_call('GET', 'webhooks.json')
            if response and 'webhooks' in response:
                for webhook in response['webhooks']:
                    webhook_id = webhook.get('id')
                    if webhook_id:
                        self._shopify_api_call('DELETE', f'webhooks/{webhook_id}.json')
                        _logger.info("Unregistered Shopify webhook: %s", webhook_id)
        except Exception as e:
            _logger.warning("Failed to unregister Shopify webhooks: %s", str(e))
    
    def _unregister_youcan_webhooks(self):
        """Unregister all YouCan webhooks"""
        try:
            response = self.youcan_get('webhooks')
            if response and isinstance(response, list):
                for webhook in response:
                    webhook_id = webhook.get('id')
                    if webhook_id:
                        self._youcan_api_call('DELETE', f'webhooks/{webhook_id}')
                        _logger.info("Unregistered YouCan webhook: %s", webhook_id)
        except Exception as e:
            _logger.warning("Failed to unregister YouCan webhooks: %s", str(e))

    def unlink(self):
        # Unregister webhooks before deletion
        for rec in self:
            try:
                rec.unregister_webhooks()
            except Exception as e:
                _logger.warning("Failed to unregister webhooks for connector %s: %s", rec.name, str(e))
            
            rec.write({
                "access_token": False,
                "refresh_token": False,
                "expires_at": 0,
                "shop_token":  False,
            })
        return super().unlink()

    