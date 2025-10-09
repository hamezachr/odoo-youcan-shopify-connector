from odoo import http
from odoo.http import request

class ShopifyOAuth(http.Controller):
    @http.route('/shopify/oauth/<int:connector_id>', type='http', auth='public', csrf=False)
    def shopify_callback(self, connector_id, **qs):
        connector = request.env['ecom.connector'].sudo().browse(connector_id)
        if qs.get("error"):
            return "Shopify OAuth error: %s" % qs["error_description"]
        code = qs.get("code")
        request.env['shopify.mixin']._exchange_code(connector, code)
        return request.redirect(
            f"/web#id={connector.id}&model=ecom.connector&view_type=form"
        )
