# -*- coding: utf-8 -*-
import hashlib
from odoo import models, fields, api

class EcomMarketSource(models.Model):
    _name = "ecom.market.source"
    _description = "Market Source (public category/search URL)"
    _order = "id desc"

    name = fields.Char(required=True)
    site = fields.Selection([
        ('jumia', 'Jumia'),
        ('ebay', 'eBay'),
        ('aliexpress', 'AliExpress'),
        ('amazon', 'Amazon'),
        ('walmart', 'Walmart'),
        ('other', 'Other'),
    ], default='jumia', required=True)
    start_url = fields.Char(required=True, help="Public search/category URL")
    country = fields.Char()
    category = fields.Char()
    max_pages = fields.Integer(default=5)
    active = fields.Boolean(default=True)
    last_run = fields.Datetime()

    product_ids = fields.One2many("ecom.market.product", "source_id")

    def action_run_now(self):
        for src in self:
            src._run_once()
        return True

    @api.model
    def cron_rescrape_sources(self):
        for src in self.search([('active', '=', True)]):
            src._run_once()

    def _run_once(self):
        """Lazy-import scrapers so model registration never fails on missing libs."""
        self.ensure_one()
        # ✅ تأكد الاسم الصحيح للملف: scraper_service (بدون s)
        from .scraper_service import (
            scrape_jumia_listing,
            scrape_ebay_listing,
            scrape_amazon_listing,
            scrape_aliexpress_listing,
            compute_winner_score,
            fetch_image_as_base64,
        )

        pages = max(1, self.max_pages)
        if self.site == 'jumia':
            items = scrape_jumia_listing(self.start_url, max_pages=pages)
        elif self.site == 'ebay':
            items = scrape_ebay_listing(self.start_url, max_pages=pages)
        elif self.site == 'aliexpress':
            items = scrape_aliexpress_listing(self.start_url, max_pages=pages)
        elif self.site == 'amazon':
            items = scrape_amazon_listing(self.start_url, max_pages=pages)
        else:
            items = []

        Product = self.env["ecom.market.product"].sudo()
        Hist = self.env["ecom.market.history"].sudo()
        allowed = {'jumia','ebay','aliexpress','amazon','walmart','other'}
        mkt = self.site if self.site in allowed else 'other'

        for it in items:
            prod = Product.search([
                ('source_id', '=', self.id),
                ('external_id', '=', it['url'])
            ], limit=1)

            img_b64 = fetch_image_as_base64(it.get('image')) if it.get('image') else None

            vals = {
                'source_id': self.id,
                'marketplace': mkt,
                'external_id': it['url'],
                'url': it['url'],
                'title': it.get('title'),
                'brand': it.get('brand'),
                'image_url': it.get('image'),
                'image_1920': img_b64,
                'category': self.category or 'Unknown',
                'price': it.get('price'),
                'price_compare_at': it.get('old_price'),
                'discount_pct': it.get('discount_pct') or 0.0,
                'rating_avg': it.get('rating'),
                'review_count': it.get('reviews'),
                'availability': 'in',
            }
            vals['winner_score'] = compute_winner_score(
                vals['price'], vals['discount_pct'], vals['rating_avg'], vals['review_count']
            )

            if prod:
                prod.write(vals)
            else:
                prod = Product.create(vals)

            Hist.create({
                'product_id': prod.id,
                'price': prod.price,
                'discount_pct': prod.discount_pct,
                'rating_avg': prod.rating_avg,
                'review_count': prod.review_count,
                'category_rank': False,
                'winner_score': prod.winner_score,
            })

        self.write({'last_run': fields.Datetime.now()})


class EcomMarketProduct(models.Model):
    _name = "ecom.market.product"
    _description = "Discovered Market Product"
    _rec_name = "title"
    _order = "winner_score desc, review_count desc"

    source_id = fields.Many2one("ecom.market.source", index=True, required=True, ondelete='cascade')
    marketplace = fields.Selection([
        ('jumia', 'Jumia'),
        ('ebay', 'eBay'),
        ('aliexpress', 'AliExpress'),
        ('amazon', 'Amazon'),
        ('walmart', 'Walmart'),
        ('other', 'Other'),
    ], index=True)

    external_id = fields.Char(index=True)   # we use URL as external id
    url = fields.Char()
    title = fields.Char()
    brand = fields.Char()
    image_url = fields.Char()
    image_1920 = fields.Image("Image", max_width=1920, max_height=1920)
    image_128  = fields.Image(related="image_1920", max_width=128, max_height=128, store=True)
    category = fields.Char()

    price = fields.Float()
    price_compare_at = fields.Float()
    discount_pct = fields.Float()
    rating_avg = fields.Float()
    review_count = fields.Integer()
    category_rank = fields.Integer()
    availability = fields.Selection([('in', 'In Stock'), ('oos', 'Out of Stock')], default='in')
    badges = fields.Char()
    winner_score = fields.Float()
    last_seen = fields.Datetime(default=lambda self: fields.Datetime.now())

    # NEW: تفاصيل و تعاليق
    description = fields.Text()
    details_last_fetch = fields.Datetime()
    review_ids = fields.One2many("ecom.market.review", "product_id")
    history_ids = fields.One2many("ecom.market.history", "product_id")

    # Connector integration fields
    product_tmpl_id = fields.Many2one('product.template', string='Odoo Product')
    connector_id = fields.Many2one('ecom.connector', string='Last Synced Backend')
    external_pushed_id = fields.Char(string='External Product ID')
    sync_state = fields.Selection([
        ('draft', 'Draft'),
        ('queued', 'Queued'),
        ('done', 'Done'),
        ('fail', 'Failed')
    ], default='draft', string='Sync State')
    sync_message = fields.Text(string='Sync Message')

    _sql_constraints = [
        ('uniq_src_ext', 'unique(source_id, external_id)',
         'This product is already tracked for the selected source.')
    ]

    def action_add_to_connector(self):
        return {
            'name': 'Ajouter au connecteur',
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.add.connector.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_product_ids': [(6, 0, self.ids)],
                'active_ids': self.ids,
                'active_model': 'ecom.market.product',
            }
        }

    def action_view_product_template(self):
        self.ensure_one()
        if not self.product_tmpl_id:
            return
        return {
            'type': 'ir.actions.act_window',
            'name': 'Produit Odoo',
            'res_model': 'product.template',
            'res_id': self.product_tmpl_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    # === زر “Fetch Details & Reviews” ===
    def action_fetch_details(self):
        """Enrich fields (brand/category/description) + scrape reviews."""
        # نستخدم service موحّد حسب الماركيTPLيس
        from .scraper_service import (
            scrape_product_detail,   # new helper
            fetch_image_as_base64,
        )

        Review = self.env['ecom.market.review'].sudo()

        for rec in self:
            # جب التفاصيل/التعاليق
            data = scrape_product_detail(rec.marketplace or 'other', rec.url or rec.external_id or '')
            if not data:
                continue

            vals = {}
            if data.get('brand'):
                vals['brand'] = data['brand']
            if data.get('category'):
                vals['category'] = data['category']
            if data.get('description'):
                vals['description'] = data['description']
            if data.get('image'):
                vals['image_url'] = data['image']
                b64 = fetch_image_as_base64(data['image'])
                if b64:
                    vals['image_1920'] = b64

            if vals:
                vals['details_last_fetch'] = fields.Datetime.now()
                rec.write(vals)

            # Upsert التعاليق
            for rv in (data.get('reviews') or []):
                # هوية فريدة للمراجعة (من المصدر إن وُجد، وإلا hash)
                raw_id = rv.get('source_review_id') or (
                    f"{rec.id}|{rv.get('author') or ''}|{rv.get('date_published') or ''}|{(rv.get('title') or '')[:60]}"
                )
                src_id = hashlib.sha1(raw_id.encode('utf-8')).hexdigest()

                existing = Review.search([
                    ('product_id', '=', rec.id),
                    ('source_review_id', '=', src_id),
                ], limit=1)

                write_vals = {
                    'product_id': rec.id,
                    'source_review_id': src_id,
                    'author': rv.get('author'),
                    'title': rv.get('title'),
                    'body': rv.get('body'),
                    'rating': rv.get('rating'),
                    'date_published': rv.get('date_published'),
                    'verified': bool(rv.get('verified')),
                    'helpful_count': rv.get('helpful_count') or 0,
                }
                if existing:
                    existing.write(write_vals)
                else:
                    Review.create(write_vals)

        return True


class EcomMarketHistory(models.Model):
    _name = "ecom.market.history"
    _description = "Market Product Snapshot"
    _order = "snapshot_at desc"

    product_id = fields.Many2one("ecom.market.product", required=True, ondelete='cascade')
    snapshot_at = fields.Datetime(default=lambda self: fields.Datetime.now())
    price = fields.Float()
    discount_pct = fields.Float()
    rating_avg = fields.Float()
    review_count = fields.Integer()
    category_rank = fields.Integer()
    winner_score = fields.Float()


# === موديل جديد: التعاليق ===
class EcomMarketReview(models.Model):
    _name = "ecom.market.review"
    _description = "Market Product Review"
    _order = "date_published desc, id desc"

    product_id = fields.Many2one("ecom.market.product", required=True, ondelete='cascade', index=True)
    source_review_id = fields.Char(index=True)  # hashed key / source id
    author = fields.Char()
    rating = fields.Float()
    title = fields.Char()
    body = fields.Text()
    date_published = fields.Datetime()
    verified = fields.Boolean()
    helpful_count = fields.Integer()

    _sql_constraints = [
        ('uniq_review_src', 'unique(product_id, source_review_id)',
         'Review already stored for this product.')
    ]
