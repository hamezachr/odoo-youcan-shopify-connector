# youcan_connector/controllers/main.py
import time
import requests
from odoo import http
from odoo.http import request

TOKEN_URL = "https://api.youcan.shop/oauth/token"


class YouCanOAuth(http.Controller):
    """
    Endpoint appelé par YouCan après l’« Authorize ».
    Échange le code contre un access_token puis le stocke.
    """

    @http.route(
        "/youcan/oauth/<int:connector_id>",
        type="http",
        auth="public",
        csrf=False,
    )
    def youcan_callback(self, connector_id, **qs):
        connector = request.env["ecom.connector"].sudo().browse(connector_id)

        if qs.get("error"):
            return f"OAuth error: {qs['error']}"

        code = qs.get("code")
        if not code:
            return "Missing code"

        resp = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": connector.client_id,
                "client_secret": connector.client_secret,
                "redirect_uri": connector._callback_url("youcan"),
                "code": code,
            },
            headers={"Accept": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        tok = resp.json()

        connector.write(
            {
                "access_token": tok["access_token"],
                "refresh_token": tok["refresh_token"],
                "expires_at": time.time() + tok["expires_in"] - 300,
            }
        )

        # retourne sur la fiche connecteur
        return request.redirect(
            f"/web#id={connector.id}&model=ecom.connector&view_type=form"
        )
