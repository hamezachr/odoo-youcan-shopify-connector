# youcan_connector/models/sync_log.py
from odoo import fields, models


class SyncLog(models.Model):
    _name = "ecom.sync.log"
    _description = "Journal de synchronisation"
    _order = "create_date desc"

    connector_id = fields.Many2one("ecom.connector", ondelete="cascade")
    sync_type = fields.Selection(
        [("product", "Produit"), ("order", "Commande")], required=True
    )
    status = fields.Selection([("success", "Succès"), ("error", "Erreur")], required=True)
    message = fields.Text()
    create_date = fields.Datetime(readonly=True)
