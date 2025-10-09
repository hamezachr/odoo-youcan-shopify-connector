# youcan_connector/models/sale_order.py
from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    ecom_connector_id = fields.Many2one("ecom.connector", index=True)
    youcan_order_id = fields.Char(index=True)
    youcan_status = fields.Char()

    @api.onchange("ecom_connector_id")
    def _reset_lines_on_change_connector(self):
        if self.order_line and self.ecom_connector_id:
            self.order_line = [(5, 0, 0)]
            return {
                "warning": {
                    "title": "Attention",
                    "message": "Les lignes ont été vidées car le connecteur a changé.",
                }
            }
