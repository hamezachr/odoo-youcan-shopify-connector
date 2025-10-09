# -*- coding: utf-8 -*-
"""
Mixin Shopify – Odoo 17
REST API 2023‑07 : pagination cursor‑based (page_info) ou since_id.
"""
import logging, requests, time, re
from urllib.parse import urlencode, urlparse, parse_qs

from odoo import models, fields, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

API_VERSION = "2023-07"
SHOPIFY_API = f"https://{{shop}}/admin/api/{API_VERSION}"
TOKEN_URL   = "https://{shop}/admin/oauth/access_token"


class ShopifyMixin(models.AbstractModel):
    _name = "shopify.mixin"
    _description = "Mixin Shopify"

    # ==============================================================
    # ------------ OAUTH -------------------------------------------
    # ==============================================================
    def _shopify_auth_url(self, connector, scopes):
        # Clean shop_domain to remove any protocol prefix
        shop_domain = connector.shop_domain
        if shop_domain.startswith('https://'):
            shop_domain = shop_domain[8:]
        elif shop_domain.startswith('http://'):
            shop_domain = shop_domain[7:]
        
        params = {
            "client_id": connector.api_key,
            "scope": ",".join(scopes),
            "redirect_uri": connector._callback_url("shopify"),
            "state": str(int(time.time())),
            "grant_options[]": "per-user",          # permanent token
        }
        return (
            f"https://{shop_domain}/admin/oauth/authorize?"
            f"{urlencode(params)}"
        )

    def _exchange_code(self, connector, code):
        # Clean shop_domain to remove any protocol prefix
        shop_domain = connector.shop_domain
        if shop_domain.startswith('https://'):
            shop_domain = shop_domain[8:]
        elif shop_domain.startswith('http://'):
            shop_domain = shop_domain[7:]
            
        resp = requests.post(
            TOKEN_URL.format(shop=shop_domain),
            json={
                "client_id":     connector.api_key,
                "client_secret": connector.api_secret,
                "code":          code,
            },
            timeout=30,
        )
        resp.raise_for_status()
        connector.shop_token = resp.json()["access_token"]

    # ==============================================================
    # ------------ APPEL GÉNÉRIQUE  --------------------------------
    # ==============================================================

    def _s_headers(self, connector):
        return {
            "X-Shopify-Access-Token": connector.shop_token,
            "Accept":                "application/json",
        }

    def _s_request(self, connector, endpoint, params=None):
        """
        Retourne (payload_json, link_header|None)
        """
        # Vérifier que le connecteur a un token valide
        if not connector.shop_token:
            raise UserError(
                f"Le connecteur Shopify '{connector.name}' n'est pas autorisé. "
                f"Veuillez cliquer sur 'Autoriser' pour obtenir un token d'accès."
            )
        
        if not connector.shop_domain:
            raise UserError(
                f"Le domaine Shopify n'est pas configuré pour le connecteur '{connector.name}'. "
                f"Veuillez configurer le champ 'shop_domain'."
            )
        
        # Clean shop_domain to remove any protocol prefix
        shop_domain = connector.shop_domain
        if shop_domain.startswith('https://'):
            shop_domain = shop_domain[8:]
        elif shop_domain.startswith('http://'):
            shop_domain = shop_domain[7:]
        
        url = (
            f"{SHOPIFY_API.format(shop=shop_domain)}/"
            f"{endpoint.lstrip('/')}.json"
        )
        
        try:
            resp = requests.get(
                url,
                headers=self._s_headers(connector),
                params=params or {},
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json(), resp.headers.get("Link")
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise UserError(
                    f"Erreur d'authentification Shopify (401): Le token d'accès pour le connecteur '{connector.name}' "
                    f"est invalide ou expiré. Veuillez re-autoriser le connecteur."
                )
            elif e.response.status_code == 403:
                raise UserError(
                    f"Erreur d'autorisation Shopify (403): Le token d'accès n'a pas les permissions nécessaires "
                    f"pour accéder à '{endpoint}'. Vérifiez les scopes du token."
                )
            elif e.response.status_code == 404:
                raise UserError(
                    f"Erreur Shopify (404): L'endpoint '{endpoint}' ou le domaine '{connector.shop_domain}' "
                    f"n'existe pas. Vérifiez la configuration."
                )
            else:
                raise UserError(
                    f"Erreur Shopify ({e.response.status_code}): {e.response.text}"
                )
        except requests.exceptions.RequestException as e:
            raise UserError(
                f"Erreur de connexion Shopify pour le connecteur '{connector.name}': {str(e)}"
            )
    
    def _shopify_api_call(self, method, endpoint, data=None):
        """
        Generic API call method for Shopify (supports GET, POST, DELETE)
        """
        # Vérifier que le connecteur a un token valide
        if not self.shop_token:
            raise UserError(
                f"Le connecteur Shopify '{self.name}' n'est pas autorisé. "
                f"Veuillez cliquer sur 'Autoriser' pour obtenir un token d'accès."
            )
        
        if not self.shop_domain:
            raise UserError(
                f"Le domaine Shopify n'est pas configuré pour le connecteur '{self.name}'. "
                f"Veuillez configurer le champ 'shop_domain'."
            )
        
        # Clean shop_domain to remove any protocol prefix
        shop_domain = self.shop_domain
        if shop_domain.startswith('https://'):
            shop_domain = shop_domain[8:]
        elif shop_domain.startswith('http://'):
            shop_domain = shop_domain[7:]
        
        url = f"{SHOPIFY_API.format(shop=shop_domain)}/{endpoint.lstrip('/')}"
        if not url.endswith('.json'):
            url += '.json' if '?' not in url else '&format=json'
        
        headers = self._s_headers(self)
        if data:
            headers['Content-Type'] = 'application/json'
        
        try:
            if method.upper() == 'GET':
                resp = requests.get(url, headers=headers, timeout=30)
            elif method.upper() == 'POST':
                resp = requests.post(url, headers=headers, json=data, timeout=30)
            elif method.upper() == 'DELETE':
                resp = requests.delete(url, headers=headers, timeout=30)
            else:
                raise UserError(f"Unsupported HTTP method: {method}")
            
            resp.raise_for_status()
            
            # Return JSON response if available, otherwise return True for successful operations
            try:
                return resp.json()
            except ValueError:
                return True
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise UserError(
                    f"Erreur d'authentification Shopify (401): Le token d'accès pour le connecteur '{self.name}' "
                    f"est invalide ou expiré. Veuillez re-autoriser le connecteur."
                )
            elif e.response.status_code == 403:
                raise UserError(
                    f"Erreur d'autorisation Shopify (403): Le token d'accès n'a pas les permissions nécessaires "
                    f"pour accéder à '{endpoint}'. Vérifiez les scopes du token."
                )
            elif e.response.status_code == 404:
                raise UserError(
                    f"Erreur Shopify (404): L'endpoint '{endpoint}' ou le domaine '{self.shop_domain}' "
                    f"n'existe pas. Vérifiez la configuration."
                )
            else:
                raise UserError(
                    f"Erreur Shopify ({e.response.status_code}): {e.response.text}"
                )
        except requests.exceptions.RequestException as e:
            raise UserError(
                f"Erreur de connexion Shopify pour le connecteur '{self.name}': {str(e)}"
            )

    # ------------------------------------------------------------------
    # Pagination cursor‑based (page_info)
    # ------------------------------------------------------------------
    @staticmethod
    def _next_page_info(link_header: str | None) -> str | None:
        """
        Extrait le paramètre page_info du Link header (‘rel="next"’).
        """
        if not link_header:
            return None
        # Exemple : <https://shop.myshopify.com/...page_info=abcd&limit=250>; rel="next"
        m = re.search(r'<[^>]+[?&]page_info=([^&>]+)[^>]*>\s*;\s*rel="next"', link_header)
        return m.group(1) if m else None

    # ==============================================================
    # ------------ SYNC PRODUITS  ----------------------------------
    # ==============================================================
    def _sync_shopify_products(self):
        self.ensure_one()
        total = 0
        page_info = None

        while True:
            params = {"limit": 250}
            if page_info:
                params["page_info"] = page_info

            payload, link = self._s_request(self, "products", params)
            rows = payload.get("products") or []
            for prod in rows:
                self.env["ecom.product"].create_from_shopify(self, prod)
            total += len(rows)

            page_info = self._next_page_info(link)
            if not page_info:
                break

        self.last_sync_products = fields.Datetime.now()
        return self._notify(_("Produits Shopify"), _("%d produits synchronisés.", total))

    # ==============================================================
    # ------------ SYNC COMMANDES  ---------------------------------
    # ==============================================================
    def _sync_shopify_orders(self):
        self.ensure_one()
        total = 0
        page_info = None

        while True:
            params = {"limit": 250, "status": "any"}
            if page_info:
                params["page_info"] = page_info

            payload, link = self._s_request(self, "orders", params)
            rows = payload.get("orders") or []
            for order in rows:
                self.env["ecom.order"].create_from_shopify(self, order)
            total += len(rows)

            page_info = self._next_page_info(link)
            if not page_info:
                break

        self.last_sync_orders = fields.Datetime.now()
        return self._notify(_("Commandes Shopify"), _("%d commandes synchronisées.", total))

    # ----------------------------------------------------------------
    # Toast helper (identique à votre version)
    # ----------------------------------------------------------------
    def _notify(self, title, msg):
        return {
            "type": "ir.actions.client",
            "tag":  "display_notification",
            "params": {"title": title, "message": msg, "type": "success"},
        }
