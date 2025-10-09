# -*- coding: utf-8 -*-
from odoo import models, fields

class EcomIntelWizard(models.TransientModel):
    _name = "ecom.intel.wizard"
    _description = "Analyze Public URL (Jumia)"

    name = fields.Char(string="Label", default="Ad-hoc Source")
    site = fields.Selection([
        ('jumia', 'Jumia'),
        ('ebay', 'eBay'),
        ('aliexpress', 'AliExpress'),
        ('amazon', 'Amazon'),
    ], required=True, default='jumia')
    start_url = fields.Char(required=True, help="Public Jumia category or search URL")
    max_pages = fields.Integer(default=5)

    def action_analyze(self):
        self.ensure_one()
        src = self.env['ecom.market.source'].create({
            'name': self.name or 'Ad-hoc Source',
            'site': self.site,
            'start_url': self.start_url,
            'max_pages': self.max_pages,
            'active': True,
        })
        src.action_run_now()
        action = self.env.ref('ecommerce_connector.action_ecom_market_products').read()[0]
        action['domain'] = [('source_id', '=', src.id)]
        return action
