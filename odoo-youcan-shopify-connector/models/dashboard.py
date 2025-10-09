# -*- coding: utf-8 -*-

from odoo import models, fields, api
from datetime import datetime, timedelta
import json
import logging

_logger = logging.getLogger(__name__)

class EcomDashboard(models.Model):
    _name = 'ecom.dashboard'
    _description = 'E-commerce Dashboard'
    _rec_name = 'display_name'
    
    # Basic Fields
    display_name = fields.Char(string='Dashboard Name', default='E-commerce Dashboard', readonly=True)
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    
    # Period Filter Fields
    period_filter = fields.Selection([
        ('today', 'Today'),
        ('yesterday', 'Yesterday'),
        ('this_week', 'This Week'),
        ('last_week', 'Last Week'),
        ('this_month', 'This Month'),
        ('last_month', 'Last Month'),
        ('this_quarter', 'This Quarter'),
        ('last_quarter', 'Last Quarter'),
        ('this_year', 'This Year'),
        ('last_year', 'Last Year'),
        ('custom', 'Custom Period')
    ], string='Period Filter', default='this_month', required=True)
    
    date_from = fields.Date(string='Date From')
    date_to = fields.Date(string='Date To')
    
    # KPI Fields
    total_orders = fields.Integer(string='Total Orders', compute='_compute_kpis', store=False)
    total_revenue = fields.Monetary(string='Total Revenue', compute='_compute_kpis', store=False)
    avg_order_value = fields.Monetary(string='Average Order Value', compute='_compute_kpis', store=False)
    conversion_rate = fields.Float(string='Conversion Rate (%)', compute='_compute_kpis', store=False, digits=(16, 2))
    
    # Previous Period Fields for Comparison
    previous_orders = fields.Integer(string='Previous Orders', compute='_compute_previous_period', store=False)
    previous_revenue = fields.Monetary(string='Previous Revenue', compute='_compute_previous_period', store=False)
    
    # Growth Fields
    order_growth = fields.Float(string='Order Growth (%)', compute='_compute_growth', store=False, digits=(16, 1))
    revenue_growth = fields.Float(string='Revenue Growth (%)', compute='_compute_growth', store=False, digits=(16, 1))
    aov_growth = fields.Float(string='AOV Growth (%)', compute='_compute_growth', store=False, digits=(16, 1))
    conversion_growth = fields.Float(string='Conversion Growth (%)', compute='_compute_growth', store=False, digits=(16, 1))
    
    # Status Breakdown Fields
    pending_orders = fields.Integer(string='Pending Orders', compute='_compute_status_breakdown', store=False)
    delivered_orders = fields.Integer(string='Delivered Orders', compute='_compute_status_breakdown', store=False)
    cancelled_orders = fields.Integer(string='Cancelled Orders', compute='_compute_status_breakdown', store=False)
    
    # Platform Breakdown Fields
    youcan_orders = fields.Integer(string='YouCan Orders', compute='_compute_platform_breakdown', store=False)
    youcan_revenue = fields.Float(string='YouCan Revenue', compute='_compute_platform_breakdown', store=False, digits=(16, 2))
    shopify_orders = fields.Integer(string='Shopify Orders', compute='_compute_platform_breakdown', store=False)
    shopify_revenue = fields.Float(string='Shopify Revenue', compute='_compute_platform_breakdown', store=False, digits=(16, 2))
    top_products_ids = fields.Many2many('ecom.product', string='Top Products', compute='_compute_top_products', store=False)
    # Chart Data Fields
    revenue_chart_data = fields.Text(string='Revenue Chart Data', compute='_compute_chart_data', store=False)
    orders_chart_data = fields.Text(string='Orders Chart Data', compute='_compute_chart_data', store=False)
    status_chart_data = fields.Text(string='Status Chart Data', compute='_compute_chart_data', store=False)
    platform_chart_data = fields.Text(string='Platform Chart Data', compute='_compute_chart_data', store=False)
    
    # Table Data Fields
    top_products_data = fields.Text(string='Top Products Data', compute='_compute_table_data', store=False)
    recent_orders_ids = fields.One2many('ecom.order', compute='_compute_recent_orders', string='Recent Orders')
    order_ids = fields.One2many('ecom.order', compute='_compute_all_orders', string='All Orders')
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_kpis(self):
        """Compute main KPI metrics"""
        for record in self:
            try:
                date_from, date_to = record._get_date_range()
                
                # Get orders in the period
                orders = self.env['ecom.order'].search([
                    ('date_order', '>=', date_from),
                    ('date_order', '<=', date_to)
                ])
                
                # Calculate KPIs
                record.total_orders = len(orders)
                record.total_revenue = sum(orders.mapped('total_amount'))
                record.avg_order_value = record.total_revenue / record.total_orders if record.total_orders > 0 else 0.0
                
                # Calculate conversion rate (estimated based on orders vs potential customers)
                # This is a simplified calculation - you might want to implement more sophisticated logic
                total_customers = len(orders.mapped('customer_name'))
                record.conversion_rate = (total_customers / record.total_orders * 100) if record.total_orders > 0 else 0.0
                
            except Exception as e:
                _logger.error(f"Error computing KPIs: {e}")
                record.total_orders = 0
                record.total_revenue = 0.0
                record.avg_order_value = 0.0
                record.conversion_rate = 0.0
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_growth(self):
        """Compute growth percentages compared to previous period"""
        for record in self:
            try:
                current_from, current_to = record._get_date_range()
                previous_from, previous_to = record._get_previous_period_range()
                
                # Current period data
                current_orders = self.env['ecom.order'].search([
                    ('date_order', '>=', current_from),
                    ('date_order', '<=', current_to)
                ])
                
                # Previous period data
                previous_orders = self.env['ecom.order'].search([
                    ('date_order', '>=', previous_from),
                    ('date_order', '<=', previous_to)
                ])
                
                # Calculate growth
                current_order_count = len(current_orders)
                previous_order_count = len(previous_orders)
                
                current_revenue = sum(current_orders.mapped('total_amount'))
                previous_revenue = sum(previous_orders.mapped('total_amount'))
                
                current_aov = current_revenue / current_order_count if current_order_count > 0 else 0
                previous_aov = previous_revenue / previous_order_count if previous_order_count > 0 else 0
                
                # Calculate conversion rates
                current_customers = len(current_orders.mapped('customer_name'))
                previous_customers = len(previous_orders.mapped('customer_name'))
                current_conversion = (current_customers / current_order_count * 100) if current_order_count > 0 else 0
                previous_conversion = (previous_customers / previous_order_count * 100) if previous_order_count > 0 else 0
                
                # Calculate growth percentages
                record.order_growth = record._calculate_growth(current_order_count, previous_order_count)
                record.revenue_growth = record._calculate_growth(current_revenue, previous_revenue)
                record.aov_growth = record._calculate_growth(current_aov, previous_aov)
                record.conversion_growth = record._calculate_growth(current_conversion, previous_conversion)
                
            except Exception as e:
                _logger.error(f"Error computing growth: {e}")
                record.order_growth = 0.0
                record.revenue_growth = 0.0
                record.aov_growth = 0.0
                record.conversion_growth = 0.0
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_status_breakdown(self):
        """Compute order status breakdown"""
        for record in self:
            try:
                date_from, date_to = record._get_date_range()
                
                orders = self.env['ecom.order'].search([
                    ('date_order', '>=', date_from),
                    ('date_order', '<=', date_to)
                ])
                
                record.pending_orders = len(orders.filtered(lambda o: o.status == '1'))
                record.delivered_orders = len(orders.filtered(lambda o: o.status == '2'))
                record.cancelled_orders = len(orders.filtered(lambda o: o.status == '3'))
                
            except Exception as e:
                _logger.error(f"Error computing status breakdown: {e}")
                record.pending_orders = 0
                record.delivered_orders = 0
                record.cancelled_orders = 0
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_platform_breakdown(self):
        """Compute platform breakdown"""
        for record in self:
            try:
                date_from, date_to = record._get_date_range()
                
                orders = self.env['ecom.order'].search([
                    ('date_order', '>=', date_from),
                    ('date_order', '<=', date_to)
                ])
                
                youcan_orders = orders.filtered(lambda o: o.platform == 'youcan')
                shopify_orders = orders.filtered(lambda o: o.platform == 'shopify')
                
                record.youcan_orders = len(youcan_orders)
                record.shopify_orders = len(shopify_orders)
                record.youcan_revenue = sum(youcan_orders.mapped('total_amount'))
                record.shopify_revenue = sum(shopify_orders.mapped('total_amount'))
                
            except Exception as e:
                _logger.error(f"Error computing platform breakdown: {e}")
                record.youcan_orders = 0
                record.shopify_orders = 0
                record.youcan_revenue = 0.0
                record.shopify_revenue = 0.0
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_previous_period(self):
        """Compute previous period data for comparison charts"""
        for record in self:
            try:
                previous_from, previous_to = record._get_previous_period_range()
                
                # Get orders in the previous period
                previous_orders = self.env['ecom.order'].search([
                    ('date_order', '>=', previous_from),
                    ('date_order', '<=', previous_to)
                ])
                
                # Calculate previous period KPIs
                record.previous_orders = len(previous_orders)
                record.previous_revenue = sum(previous_orders.mapped('total_amount'))
                
            except Exception as e:
                _logger.error(f"Error computing previous period: {e}")
                record.previous_orders = 0
                record.previous_revenue = 0.0
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_chart_data(self):
        """Compute chart data for visualization"""
        for record in self:
            try:
                # Revenue and Orders comparison charts (circular/donut)
                record.revenue_chart_data = record._build_comparison_chart_data('revenue')
                record.orders_chart_data = record._build_comparison_chart_data('orders')
                
                # Status distribution chart
                record.status_chart_data = record._get_status_distribution_data()
                
                # Platform distribution chart
                record.platform_chart_data = record._get_platform_distribution_data()
                
            except Exception as e:
                _logger.error(f"Error computing chart data: {e}")
                record.revenue_chart_data = '{}'
                record.orders_chart_data = '{}'
                record.status_chart_data = '{}'
                record.platform_chart_data = '{}'
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_table_data(self):
        """Compute table data for top products"""
        for record in self:
            try:
                date_from, date_to = record._get_date_range()
                
                # Get top products data
                record.top_products_data = record._get_top_products_data(date_from, date_to)
                
            except Exception as e:
                _logger.error(f"Error computing table data: {e}")
                record.top_products_data = '[]'
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_recent_orders(self):
        """Compute recent orders"""
        for record in self:
            try:
                recent_orders = self.env['ecom.order'].search([
                    ('date_order', '>=', fields.Date.today() - timedelta(days=30))
                ], order='date_order desc', limit=10)
                
                record.recent_orders_ids = recent_orders
                
            except Exception as e:
                _logger.error(f"Error computing recent orders: {e}")
                record.recent_orders_ids = self.env['ecom.order']
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_all_orders(self):
        """Compute all orders based on current period filter"""
        for record in self:
            try:
                date_from, date_to = record._get_date_range()
                
                all_orders = self.env['ecom.order'].search([
                    ('date_order', '>=', date_from),
                    ('date_order', '<=', date_to)
                ], order='date_order desc')
                
                record.order_ids = all_orders
                
            except Exception as e:
                _logger.error(f"Error computing all orders: {e}")
                record.order_ids = self.env['ecom.order']
    
    @api.depends('period_filter', 'date_from', 'date_to')
    def _compute_top_products(self):
        """Compute top products based on sales data"""
        for record in self:
            try:
                date_from, date_to = record._get_date_range()
                
                # Convert dates to datetime for proper comparison
                date_from_dt = datetime.combine(date_from, datetime.min.time())
                date_to_dt = datetime.combine(date_to, datetime.max.time())
                
                # Get order lines in the period with products
                order_lines = self.env['ecom.order.line'].search([
                    ('order_id.date_order', '>=', date_from_dt),
                    ('order_id.date_order', '<=', date_to_dt),
                    ('ecom_product_id', '!=', False),
                    ('effective_qty', '>', 0)  # Only count effective sales
                ])
                
                # Group by product and sum quantities
                product_sales = {}
                for line in order_lines:
                    product = line.ecom_product_id
                    if product.id not in product_sales:
                        product_sales[product.id] = {
                            'product': product,
                            'total_qty': 0.0,
                            'total_revenue': 0.0
                        }
                    product_sales[product.id]['total_qty'] += line.effective_qty or 0.0
                    product_sales[product.id]['total_revenue'] += (line.effective_qty or 0.0) * (line.price_unit or 0.0)
                
                # Sort by total quantity sold (descending) and get top 10
                sorted_products = sorted(
                    product_sales.values(),
                    key=lambda x: x['total_qty'],
                    reverse=True
                )[:10]
                
                # Extract product records
                top_products = self.env['ecom.product']
                for item in sorted_products:
                    top_products |= item['product']
                
                record.top_products_ids = top_products
                
            except Exception as e:
                _logger.error(f"Error computing top products: {e}")
                record.top_products_ids = self.env['ecom.product']
    
    def _get_date_range(self):
        """Get date range based on period filter"""
        today = fields.Date.today()
        
        if self.period_filter == 'today':
            return today, today
        elif self.period_filter == 'yesterday':
            yesterday = today - timedelta(days=1)
            return yesterday, yesterday
        elif self.period_filter == 'this_week':
            start_week = today - timedelta(days=today.weekday())
            return start_week, today
        elif self.period_filter == 'last_week':
            start_last_week = today - timedelta(days=today.weekday() + 7)
            end_last_week = start_last_week + timedelta(days=6)
            return start_last_week, end_last_week
        elif self.period_filter == 'this_month':
            start_month = today.replace(day=1)
            return start_month, today
        elif self.period_filter == 'last_month':
            first_this_month = today.replace(day=1)
            last_month_end = first_this_month - timedelta(days=1)
            last_month_start = last_month_end.replace(day=1)
            return last_month_start, last_month_end
        elif self.period_filter == 'this_quarter':
            quarter_start = today.replace(month=((today.month - 1) // 3) * 3 + 1, day=1)
            return quarter_start, today
        elif self.period_filter == 'last_quarter':
            this_quarter_start = today.replace(month=((today.month - 1) // 3) * 3 + 1, day=1)
            last_quarter_end = this_quarter_start - timedelta(days=1)
            last_quarter_start = last_quarter_end.replace(month=((last_quarter_end.month - 1) // 3) * 3 + 1, day=1)
            return last_quarter_start, last_quarter_end
        elif self.period_filter == 'this_year':
            start_year = today.replace(month=1, day=1)
            return start_year, today
        elif self.period_filter == 'last_year':
            start_last_year = today.replace(year=today.year - 1, month=1, day=1)
            end_last_year = today.replace(year=today.year - 1, month=12, day=31)
            return start_last_year, end_last_year
        elif self.period_filter == 'custom':
            return self.date_from or today, self.date_to or today
        else:
            return today, today
    
    def _get_previous_period_range(self):
        """Get previous period range for growth calculation"""
        current_from, current_to = self._get_date_range()
        period_length = (current_to - current_from).days + 1
        
        previous_to = current_from - timedelta(days=1)
        previous_from = previous_to - timedelta(days=period_length - 1)
        
        return previous_from, previous_to
    
    def _calculate_growth(self, current, previous):
        """Calculate growth percentage"""
        if previous == 0:
            return 100.0 if current > 0 else 0.0
        return ((current - previous) / previous) * 100
    
    def _get_trend(self, field, granularity):
        """Get trend data using fast SQL aggregation with read_group()
        
        Args:
            field: 'total_amount' for revenue or 'id' for order count
            granularity: 'hour', 'day', 'week', 'month', '2month'
        
        Returns:
            tuple: (labels, values) - two lists for chart consumption
        """
        self.ensure_one()
        date_from, date_to = self._get_date_range()
        tz = self.env.user.tz or 'UTC'
        
        # Ensure we cover the whole end day (until 23:59:59)
        date_to_end = datetime.combine(date_to, datetime.max.time())
        
        # Map granularity to date_trunc format and label format
        granularity_map = {
            'hour': ('hour', '%H:00'),
            'day': ('day', '%m/%d'),
            'week': ('week', 'Week %U'),
            'month': ('month', '%b %Y'),
            '2month': ('month', '%b %Y')  # We'll handle 2-month grouping separately
        }
        
        if granularity not in granularity_map:
            granularity = 'day'  # fallback
        
        trunc_format, label_format = granularity_map[granularity]
        
        # Use read_group with date_trunc for fast aggregation
        domain = [
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to_end)
        ]
        
        # Apply timezone context
        order_model = self.env['ecom.order'].with_context(tz=tz)
        
        if field == 'total_amount':
            # For revenue, sum the total_amount
            groupby_field = f'date_order:{trunc_format}'
            result = order_model.read_group(
                domain=domain,
                fields=['total_amount'],
                groupby=[groupby_field],
                orderby=groupby_field
            )
            
            # Build buckets dictionary
            buckets = {}
            for group in result:
                date_key = group[groupby_field]
                if date_key:
                    # Parse the date from the groupby result
                    if isinstance(date_key, tuple):
                        date_str = date_key[0] if date_key[0] else date_key[1]
                    else:
                        date_str = date_key
                    
                    try:
                        # Convert to datetime for formatting
                        if trunc_format == 'hour':
                            dt = datetime.strptime(date_str.split(' ')[0] + ' ' + date_str.split(' ')[1][:2] + ':00:00', '%Y-%m-%d %H:%M:%S')
                        elif trunc_format == 'day':
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        elif trunc_format == 'week':
                            # For week, extract year and week number
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        elif trunc_format == 'month':
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        else:
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        
                        label = dt.strftime(label_format)
                        buckets[label] = group['total_amount'] or 0.0
                    except (ValueError, IndexError) as e:
                        _logger.warning(f"Error parsing date {date_str}: {e}")
                        continue
        else:
            # For order count, count the records
            groupby_field = f'date_order:{trunc_format}'
            result = order_model.read_group(
                domain=domain,
                fields=['id'],
                groupby=[groupby_field],
                orderby=groupby_field
            )
            
            # Build buckets dictionary
            buckets = {}
            for group in result:
                date_key = group[groupby_field]
                if date_key:
                    # Parse the date from the groupby result
                    if isinstance(date_key, tuple):
                        date_str = date_key[0] if date_key[0] else date_key[1]
                    else:
                        date_str = date_key
                    
                    try:
                        # Convert to datetime for formatting
                        if trunc_format == 'hour':
                            dt = datetime.strptime(date_str.split(' ')[0] + ' ' + date_str.split(' ')[1][:2] + ':00:00', '%Y-%m-%d %H:%M:%S')
                        elif trunc_format == 'day':
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        elif trunc_format == 'week':
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        elif trunc_format == 'month':
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        else:
                            dt = datetime.strptime(date_str.split(' ')[0], '%Y-%m-%d')
                        
                        label = dt.strftime(label_format)
                        buckets[label] = group['__count'] or 0
                    except (ValueError, IndexError) as e:
                        _logger.warning(f"Error parsing date {date_str}: {e}")
                        continue
        
        # Handle 2-month grouping by collapsing monthly buckets
        if granularity == '2month':
            bimonthly_buckets = {}
            period_num = 1
            sorted_labels = sorted(buckets.keys())
            
            for i in range(0, len(sorted_labels), 2):
                period_label = f"Period {period_num}"
                period_value = buckets.get(sorted_labels[i], 0)
                if i + 1 < len(sorted_labels):
                    period_value += buckets.get(sorted_labels[i + 1], 0)
                bimonthly_buckets[period_label] = period_value
                period_num += 1
            
            buckets = bimonthly_buckets
        
        # Fill missing periods with 0 for continuous X-axis
        labels = []
        values = []
        
        if granularity == 'hour':
            # Generate all hours in the date range
            current_dt = datetime.combine(date_from, datetime.min.time())
            end_dt = datetime.combine(date_to, datetime.max.time())
            while current_dt <= end_dt:
                label = current_dt.strftime('%H:00')
                labels.append(label)
                values.append(buckets.get(label, 0))
                current_dt += timedelta(hours=1)
        elif granularity == 'day':
            # Generate all days in the date range
            current_date = date_from
            while current_date <= date_to:
                label = current_date.strftime('%m/%d')
                labels.append(label)
                values.append(buckets.get(label, 0))
                current_date += timedelta(days=1)
        elif granularity == 'week':
            # Generate all weeks in the date range
            current_date = date_from - timedelta(days=date_from.weekday())  # Start from Monday
            week_num = 1
            while current_date <= date_to:
                label = f"Week {week_num}"
                # Sum values for this week from buckets
                week_value = 0
                for i in range(7):
                    day_label = (current_date + timedelta(days=i)).strftime('%m/%d')
                    if day_label in buckets:
                        week_value += buckets[day_label]
                labels.append(label)
                values.append(week_value)
                current_date += timedelta(days=7)
                week_num += 1
        elif granularity == 'month':
            # Generate all months in the date range
            current_date = date_from.replace(day=1)
            while current_date <= date_to:
                label = current_date.strftime('%b %Y')
                labels.append(label)
                values.append(buckets.get(label, 0))
                # Move to next month
                if current_date.month == 12:
                    current_date = current_date.replace(year=current_date.year + 1, month=1)
                else:
                    current_date = current_date.replace(month=current_date.month + 1)
        elif granularity == '2month':
            # Use the already processed bimonthly buckets
            labels = list(buckets.keys())
            values = list(buckets.values())
        
        return labels, values
    
    def _build_trend_json(self, metric='revenue'):
        """Build trend JSON data for charts
        
        Args:
            metric: 'revenue' or 'orders'
        
        Returns:
            str: JSON string for chart consumption
        """
        self.ensure_one()
        
        # Map period_filter to granularity
        gran_map = {
            'today': 'hour',
            'yesterday': 'hour',
            'this_week': 'day',
            'last_week': 'day',
            'this_month': 'week',
            'last_month': 'week',
            'this_quarter': 'month',
            'last_quarter': 'month',
            'this_year': '2month',
            'last_year': '2month',
            'custom': 'day'  # Default for custom, could be enhanced based on date range
        }
        
        granularity = gran_map.get(self.period_filter, 'day')
        
        # For custom periods, determine granularity based on date range
        if self.period_filter == 'custom' and self.date_from and self.date_to:
            period_days = (self.date_to - self.date_from).days + 1
            if period_days <= 2:
                granularity = 'hour'
            elif period_days <= 14:
                granularity = 'day'
            elif period_days <= 62:
                granularity = 'week'
            elif period_days <= 365:
                granularity = 'month'
            else:
                granularity = '2month'
        
        # Determine field to aggregate
        field = 'total_amount' if metric == 'revenue' else 'id'
        
        # Get trend data using optimized SQL aggregation
        labels, values = self._get_trend(field, granularity)
        
        # Build chart configuration
        if metric == 'revenue':
            chart_config = {
                'labels': labels,
                'datasets': [{
                    'label': 'Revenue',
                    'data': values,
                    'borderColor': 'rgb(75, 192, 192)',
                    'backgroundColor': 'rgba(75, 192, 192, 0.2)',
                    'tension': 0.1
                }]
            }
        else:  # orders
            chart_config = {
                'labels': labels,
                'datasets': [{
                    'label': 'Orders',
                    'data': values,
                    'backgroundColor': 'rgba(54, 162, 235, 0.8)',
                    'borderColor': 'rgba(54, 162, 235, 1)',
                    'borderWidth': 1
                }]
            }
        
        return json.dumps(chart_config)
    
    def _build_comparison_chart_data(self, metric='revenue'):
        """Build comparison chart data for circular/donut charts
        
        Args:
            metric: 'revenue' or 'orders'
        
        Returns:
            str: JSON string for donut chart consumption
        """
        self.ensure_one()
        
        # Get current and previous period data
        if metric == 'revenue':
            current_value = self.total_revenue
            previous_value = self.previous_revenue
            label = 'Revenue'
            color_current = '#3498db'  # Blue
        else:  # orders
            current_value = self.total_orders
            previous_value = self.previous_orders
            label = 'Orders'
            color_current = '#27ae60'  # Green
        
        # Calculate total for percentage calculation
        total_value = current_value + previous_value
        
        # Handle case where both values are 0
        if total_value == 0:
            current_percentage = 50
            previous_percentage = 50
        else:
            current_percentage = (current_value / total_value) * 100
            previous_percentage = (previous_value / total_value) * 100
        
        # Get period label based on filter
        period_labels = self._get_period_labels()
        
        # Build donut chart configuration
        chart_config = {
            'type': 'doughnut',
            'data': {
                'labels': [period_labels['current'], period_labels['previous']],
                'datasets': [{
                    'data': [current_value, previous_value],
                    'backgroundColor': [color_current, '#ecf0f1'],
                    'borderColor': [color_current, '#bdc3c7'],
                    'borderWidth': 2,
                    'cutout': '60%'  # Creates donut effect
                }]
            },
            'options': {
                'responsive': True,
                'maintainAspectRatio': False,
                'plugins': {
                    'legend': {
                        'display': False  # We'll use custom legend
                    },
                    'tooltip': {
                        'callbacks': {
                            'label': f"function(context) {{ return context.label + ': ' + (context.parsed || 0).toLocaleString(); }}"
                        }
                    }
                },
                'elements': {
                    'arc': {
                        'borderWidth': 2
                    }
                }
            },
            'centerText': {
                'value': current_value,
                'label': f'Current {label}'
            }
        }
        
        return json.dumps(chart_config)
    
    def _get_period_labels(self):
        """Get current and previous period labels based on filter"""
        period_map = {
            'today': {'current': 'Today', 'previous': 'Yesterday'},
            'yesterday': {'current': 'Yesterday', 'previous': 'Day Before'},
            'this_week': {'current': 'This Week', 'previous': 'Last Week'},
            'last_week': {'current': 'Last Week', 'previous': 'Week Before'},
            'this_month': {'current': 'This Month', 'previous': 'Last Month'},
            'last_month': {'current': 'Last Month', 'previous': 'Month Before'},
            'this_quarter': {'current': 'This Quarter', 'previous': 'Last Quarter'},
            'last_quarter': {'current': 'Last Quarter', 'previous': 'Quarter Before'},
            'this_year': {'current': 'This Year', 'previous': 'Last Year'},
            'last_year': {'current': 'Last Year', 'previous': 'Year Before'},
            'custom': {'current': 'Current Period', 'previous': 'Previous Period'}
        }
        
        return period_map.get(self.period_filter, {'current': 'Current', 'previous': 'Previous'})
    
    def _get_revenue_trend_data(self):
        """Get revenue trend data based on selected period filter with appropriate granularity"""
        try:
            date_from, date_to = self._get_date_range()
            
            # Determine granularity based on period filter
            if self.period_filter in ['today', 'yesterday']:
                # Hourly breakdown for daily selection
                return self._get_hourly_revenue_data(date_from, date_to)
            elif self.period_filter in ['this_week', 'last_week']:
                # Daily breakdown for weekly selection
                return self._get_daily_revenue_data(date_from, date_to)
            elif self.period_filter in ['this_month', 'last_month']:
                # Weekly breakdown for monthly selection
                return self._get_weekly_revenue_data(date_from, date_to)
            elif self.period_filter in ['this_quarter', 'last_quarter']:
                # Monthly breakdown for quarterly selection
                return self._get_monthly_revenue_data(date_from, date_to)
            elif self.period_filter in ['this_year', 'last_year']:
                # Bi-monthly breakdown for yearly selection
                return self._get_bimonthly_revenue_data(date_from, date_to)
            else:
                # Custom period - determine based on date range
                period_days = (date_to - date_from).days + 1
                if period_days <= 2:
                    return self._get_hourly_revenue_data(date_from, date_to)
                elif period_days <= 14:
                    return self._get_daily_revenue_data(date_from, date_to)
                elif period_days <= 62:
                    return self._get_weekly_revenue_data(date_from, date_to)
                elif period_days <= 365:
                    return self._get_monthly_revenue_data(date_from, date_to)
                else:
                    return self._get_bimonthly_revenue_data(date_from, date_to)
                
        except Exception as e:
            _logger.error(f"Error getting revenue trend data: {e}")
            return '{}'
    
    def _get_daily_revenue_data(self, date_from, date_to):
        """Get daily revenue data for the specified period"""
        daily_data = []
        current_date = date_from
        
        while current_date <= date_to:
            # Create date range for the current day
            day_start = datetime.combine(current_date, datetime.min.time())
            day_end = datetime.combine(current_date, datetime.max.time())
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', day_start),
                ('date_order', '<=', day_end)
            ])
            
            revenue = sum(orders.mapped('total_amount'))
            daily_data.append({
                'date': current_date.strftime('%m/%d'),
                'revenue': revenue
            })
            
            current_date += timedelta(days=1)
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['revenue'] > 0 for item in daily_data):
            daily_data = self._generate_sample_revenue_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['date'] for item in daily_data],
            'datasets': [{
                'label': 'Revenue',
                'data': [item['revenue'] for item in daily_data],
                'borderColor': 'rgb(75, 192, 192)',
                'backgroundColor': 'rgba(75, 192, 192, 0.2)',
                'tension': 0.1
            }]
        })
    
    def _get_monthly_revenue_data(self, date_from, date_to):
        """Get monthly revenue data for the specified period"""
        monthly_data = []
        current_date = date_from.replace(day=1)  # Start from first day of month
        
        while current_date <= date_to:
            # Get last day of current month
            if current_date.month == 12:
                month_end = current_date.replace(year=current_date.year + 1, month=1, day=1) - timedelta(days=1)
            else:
                month_end = current_date.replace(month=current_date.month + 1, day=1) - timedelta(days=1)
            
            # Don't go beyond the end date
            if month_end > date_to:
                month_end = date_to
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', current_date),
                ('date_order', '<=', month_end)
            ])
            
            revenue = sum(orders.mapped('total_amount'))
            monthly_data.append({
                'month': current_date.strftime('%b %Y'),
                'revenue': revenue
            })
            
            # Move to next month
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1)
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['revenue'] > 0 for item in monthly_data):
            monthly_data = self._generate_sample_monthly_revenue_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['month'] for item in monthly_data],
            'datasets': [{
                'label': 'Revenue',
                'data': [item['revenue'] for item in monthly_data],
                'borderColor': 'rgb(75, 192, 192)',
                'backgroundColor': 'rgba(75, 192, 192, 0.2)',
                'tension': 0.1
            }]
        })
    
    def _get_hourly_revenue_data(self, date_from, date_to):
        """Get hourly revenue data for the specified period"""
        hourly_data = []
        current_date = date_from
        
        while current_date <= date_to:
            for hour in range(24):
                # Create hour range
                hour_start = datetime.combine(current_date, datetime.min.time()) + timedelta(hours=hour)
                hour_end = hour_start + timedelta(hours=1) - timedelta(seconds=1)
                
                orders = self.env['ecom.order'].search([
                    ('date_order', '>=', hour_start),
                    ('date_order', '<=', hour_end)
                ])
                
                revenue = sum(orders.mapped('total_amount'))
                hourly_data.append({
                    'hour': f"{hour:02d}:00",
                    'revenue': revenue
                })
            
            current_date += timedelta(days=1)
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['revenue'] > 0 for item in hourly_data):
            hourly_data = self._generate_sample_hourly_revenue_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['hour'] for item in hourly_data],
            'datasets': [{
                'label': 'Revenue',
                'data': [item['revenue'] for item in hourly_data],
                'borderColor': 'rgb(75, 192, 192)',
                'backgroundColor': 'rgba(75, 192, 192, 0.2)',
                'tension': 0.1
            }]
        })
    
    def _get_weekly_revenue_data(self, date_from, date_to):
        """Get weekly revenue data for the specified period"""
        weekly_data = []
        current_date = date_from
        
        # Start from the beginning of the week (Monday)
        days_since_monday = current_date.weekday()
        week_start = current_date - timedelta(days=days_since_monday)
        
        week_number = 1
        while week_start <= date_to:
            week_end = min(week_start + timedelta(days=6), date_to)
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', week_start),
                ('date_order', '<=', week_end)
            ])
            
            revenue = sum(orders.mapped('total_amount'))
            weekly_data.append({
                'week': f"Week {week_number}",
                'revenue': revenue
            })
            
            week_start += timedelta(days=7)
            week_number += 1
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['revenue'] > 0 for item in weekly_data):
            weekly_data = self._generate_sample_weekly_revenue_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['week'] for item in weekly_data],
            'datasets': [{
                'label': 'Revenue',
                'data': [item['revenue'] for item in weekly_data],
                'borderColor': 'rgb(75, 192, 192)',
                'backgroundColor': 'rgba(75, 192, 192, 0.2)',
                'tension': 0.1
            }]
        })
    
    def _get_bimonthly_revenue_data(self, date_from, date_to):
        """Get bi-monthly revenue data for the specified period"""
        bimonthly_data = []
        current_date = date_from.replace(day=1)
        period_number = 1
        
        while current_date <= date_to:
            # Calculate 2-month period end
            if current_date.month <= 10:
                period_end = current_date.replace(month=current_date.month + 2, day=1) - timedelta(days=1)
            else:
                # Handle year transition
                if current_date.month == 11:
                    period_end = current_date.replace(year=current_date.year + 1, month=1, day=1) - timedelta(days=1)
                else:  # month == 12
                    period_end = current_date.replace(year=current_date.year + 1, month=2, day=1) - timedelta(days=1)
            
            # Don't go beyond the end date
            if period_end > date_to:
                period_end = date_to
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', current_date),
                ('date_order', '<=', period_end)
            ])
            
            revenue = sum(orders.mapped('total_amount'))
            bimonthly_data.append({
                'period': f"Period {period_number}",
                'revenue': revenue
            })
            
            # Move to next 2-month period
            if current_date.month <= 10:
                current_date = current_date.replace(month=current_date.month + 2)
            else:
                # Handle year transition
                if current_date.month == 11:
                    current_date = current_date.replace(year=current_date.year + 1, month=1)
                else:  # month == 12
                    current_date = current_date.replace(year=current_date.year + 1, month=2)
            
            period_number += 1
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['revenue'] > 0 for item in bimonthly_data):
            bimonthly_data = self._generate_sample_bimonthly_revenue_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['period'] for item in bimonthly_data],
            'datasets': [{
                'label': 'Revenue',
                'data': [item['revenue'] for item in bimonthly_data],
                'borderColor': 'rgb(75, 192, 192)',
                'backgroundColor': 'rgba(75, 192, 192, 0.2)',
                'tension': 0.1
            }]
        })
    
    def _get_orders_trend_data(self):
        """Get orders trend data based on selected period filter with appropriate granularity"""
        try:
            date_from, date_to = self._get_date_range()
            
            # Determine granularity based on period filter
            if self.period_filter in ['today', 'yesterday']:
                # Hourly breakdown for daily selection
                return self._get_hourly_orders_data(date_from, date_to)
            elif self.period_filter in ['this_week', 'last_week']:
                # Daily breakdown for weekly selection
                return self._get_daily_orders_data(date_from, date_to)
            elif self.period_filter in ['this_month', 'last_month']:
                # Weekly breakdown for monthly selection
                return self._get_weekly_orders_data(date_from, date_to)
            elif self.period_filter in ['this_quarter', 'last_quarter']:
                # Monthly breakdown for quarterly selection
                return self._get_monthly_orders_data(date_from, date_to)
            elif self.period_filter in ['this_year', 'last_year']:
                # Bi-monthly breakdown for yearly selection
                return self._get_bimonthly_orders_data(date_from, date_to)
            else:
                # Custom period - determine based on date range
                period_days = (date_to - date_from).days + 1
                if period_days <= 2:
                    return self._get_hourly_orders_data(date_from, date_to)
                elif period_days <= 14:
                    return self._get_daily_orders_data(date_from, date_to)
                elif period_days <= 62:
                    return self._get_weekly_orders_data(date_from, date_to)
                elif period_days <= 365:
                    return self._get_monthly_orders_data(date_from, date_to)
                else:
                    return self._get_bimonthly_orders_data(date_from, date_to)
                
        except Exception as e:
            _logger.error(f"Error getting orders trend data: {e}")
            return '{}'
    
    def _get_daily_orders_data(self, date_from, date_to):
        """Get daily orders data for the specified period"""
        daily_data = []
        current_date = date_from
        
        while current_date <= date_to:
            # Create date range for the current day
            day_start = datetime.combine(current_date, datetime.min.time())
            day_end = datetime.combine(current_date, datetime.max.time())
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', day_start),
                ('date_order', '<=', day_end)
            ])
            
            order_count = len(orders)
            daily_data.append({
                'date': current_date.strftime('%m/%d'),
                'orders': order_count
            })
            
            current_date += timedelta(days=1)
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['orders'] > 0 for item in daily_data):
            daily_data = self._generate_sample_orders_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['date'] for item in daily_data],
            'datasets': [{
                'label': 'Orders',
                'data': [item['orders'] for item in daily_data],
                'backgroundColor': 'rgba(54, 162, 235, 0.8)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 1
            }]
        })
    
    def _get_monthly_orders_data(self, date_from, date_to):
        """Get monthly orders data for the specified period"""
        monthly_data = []
        current_date = date_from.replace(day=1)  # Start from first day of month
        
        while current_date <= date_to:
            # Get last day of current month
            if current_date.month == 12:
                month_end = current_date.replace(year=current_date.year + 1, month=1, day=1) - timedelta(days=1)
            else:
                month_end = current_date.replace(month=current_date.month + 1, day=1) - timedelta(days=1)
            
            # Don't go beyond the end date
            if month_end > date_to:
                month_end = date_to
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', current_date),
                ('date_order', '<=', month_end)
            ])
            
            order_count = len(orders)
            monthly_data.append({
                'month': current_date.strftime('%b %Y'),
                'orders': order_count
            })
            
            # Move to next month
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1)
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['orders'] > 0 for item in monthly_data):
            monthly_data = self._generate_sample_monthly_orders_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['month'] for item in monthly_data],
            'datasets': [{
                'label': 'Orders',
                'data': [item['orders'] for item in monthly_data],
                'backgroundColor': 'rgba(54, 162, 235, 0.8)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 1
            }]
        })
    
    def _get_hourly_orders_data(self, date_from, date_to):
        """Get hourly orders data for the specified period"""
        hourly_data = []
        current_date = date_from
        
        while current_date <= date_to:
            for hour in range(24):
                # Create hour range
                hour_start = datetime.combine(current_date, datetime.min.time()) + timedelta(hours=hour)
                hour_end = hour_start + timedelta(hours=1) - timedelta(seconds=1)
                
                orders = self.env['ecom.order'].search([
                    ('date_order', '>=', hour_start),
                    ('date_order', '<=', hour_end)
                ])
                
                order_count = len(orders)
                hourly_data.append({
                    'hour': f"{hour:02d}:00",
                    'orders': order_count
                })
            
            current_date += timedelta(days=1)
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['orders'] > 0 for item in hourly_data):
            hourly_data = self._generate_sample_hourly_orders_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['hour'] for item in hourly_data],
            'datasets': [{
                'label': 'Orders',
                'data': [item['orders'] for item in hourly_data],
                'backgroundColor': 'rgba(54, 162, 235, 0.8)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 1
            }]
        })
    
    def _get_weekly_orders_data(self, date_from, date_to):
        """Get weekly orders data for the specified period"""
        weekly_data = []
        current_date = date_from
        
        # Start from the beginning of the week (Monday)
        days_since_monday = current_date.weekday()
        week_start = current_date - timedelta(days=days_since_monday)
        
        week_number = 1
        while week_start <= date_to:
            week_end = min(week_start + timedelta(days=6), date_to)
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', week_start),
                ('date_order', '<=', week_end)
            ])
            
            order_count = len(orders)
            weekly_data.append({
                'week': f"Week {week_number}",
                'orders': order_count
            })
            
            week_start += timedelta(days=7)
            week_number += 1
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['orders'] > 0 for item in weekly_data):
            weekly_data = self._generate_sample_weekly_orders_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['week'] for item in weekly_data],
            'datasets': [{
                'label': 'Orders',
                'data': [item['orders'] for item in weekly_data],
                'backgroundColor': 'rgba(54, 162, 235, 0.8)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 1
            }]
        })
    
    def _get_bimonthly_orders_data(self, date_from, date_to):
        """Get bi-monthly orders data for the specified period"""
        bimonthly_data = []
        current_date = date_from.replace(day=1)
        period_number = 1
        
        while current_date <= date_to:
            # Calculate 2-month period end
            if current_date.month <= 10:
                period_end = current_date.replace(month=current_date.month + 2, day=1) - timedelta(days=1)
            else:
                # Handle year transition
                if current_date.month == 11:
                    period_end = current_date.replace(year=current_date.year + 1, month=1, day=1) - timedelta(days=1)
                else:  # month == 12
                    period_end = current_date.replace(year=current_date.year + 1, month=2, day=1) - timedelta(days=1)
            
            # Don't go beyond the end date
            if period_end > date_to:
                period_end = date_to
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', current_date),
                ('date_order', '<=', period_end)
            ])
            
            order_count = len(orders)
            bimonthly_data.append({
                'period': f"Period {period_number}",
                'orders': order_count
            })
            
            # Move to next 2-month period
            if current_date.month <= 10:
                current_date = current_date.replace(month=current_date.month + 2)
            else:
                # Handle year transition
                if current_date.month == 11:
                    current_date = current_date.replace(year=current_date.year + 1, month=1)
                else:  # month == 12
                    current_date = current_date.replace(year=current_date.year + 1, month=2)
            
            period_number += 1
        
        # If no real data exists, generate sample data for demonstration
        if not any(item['orders'] > 0 for item in bimonthly_data):
            bimonthly_data = self._generate_sample_bimonthly_orders_data(date_from, date_to)
        
        return json.dumps({
            'labels': [item['period'] for item in bimonthly_data],
            'datasets': [{
                'label': 'Orders',
                'data': [item['orders'] for item in bimonthly_data],
                'backgroundColor': 'rgba(54, 162, 235, 0.8)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 1
            }]
        })
    
    def _generate_sample_revenue_data(self, date_from, date_to):
        """Generate sample revenue data for demonstration when no real data exists"""
        import random
        daily_data = []
        current_date = date_from
        
        # Generate realistic sample revenue data
        base_revenue = 200  # Base daily revenue
        
        while current_date <= date_to:
            # Add some randomness to make it look realistic
            # Higher revenue on weekends, lower on weekdays
            if current_date.weekday() >= 5:  # Weekend
                revenue = base_revenue + random.randint(50, 150)
            else:  # Weekday
                revenue = base_revenue + random.randint(-50, 100)
            
            daily_data.append({
                'date': current_date.strftime('%m/%d'),
                'revenue': max(0, revenue)  # Ensure non-negative
            })
            
            current_date += timedelta(days=1)
        
        return daily_data
    
    def _generate_sample_hourly_revenue_data(self, date_from, date_to):
        """Generate sample hourly revenue data for demonstration when no real data exists"""
        import random
        sample_data = []
        current_date = date_from
        
        while current_date <= date_to:
            for hour in range(24):
                # Generate realistic hourly patterns (higher during business hours)
                if 9 <= hour <= 17:  # Business hours
                    base_revenue = random.randint(50, 200)
                elif 18 <= hour <= 22:  # Evening
                    base_revenue = random.randint(20, 100)
                else:  # Night/early morning
                    base_revenue = random.randint(0, 50)
                
                # Weekend adjustment
                if current_date.weekday() >= 5:
                    base_revenue = int(base_revenue * 1.3)
                
                sample_data.append({
                    'hour': f"{hour:02d}:00",
                    'revenue': base_revenue
                })
            
            current_date += timedelta(days=1)
        
        return sample_data
    
    def _generate_sample_weekly_revenue_data(self, date_from, date_to):
        """Generate sample weekly revenue data for demonstration when no real data exists"""
        import random
        sample_data = []
        current_date = date_from
        
        # Start from the beginning of the week (Monday)
        days_since_monday = current_date.weekday()
        week_start = current_date - timedelta(days=days_since_monday)
        
        week_number = 1
        while week_start <= date_to:
            # Generate random weekly revenue
            base_revenue = random.randint(1000, 3000)
            # Add some randomness
            revenue_amount = max(500, base_revenue + random.randint(-500, 800))
            
            sample_data.append({
                'week': f"Week {week_number}",
                'revenue': revenue_amount
            })
            
            week_start += timedelta(days=7)
            week_number += 1
        
        return sample_data
    
    def _generate_sample_bimonthly_revenue_data(self, date_from, date_to):
        """Generate sample bi-monthly revenue data for demonstration when no real data exists"""
        import random
        sample_data = []
        current_date = date_from.replace(day=1)
        period_number = 1
        
        while current_date <= date_to:
            # Generate random bi-monthly revenue
            base_revenue = random.randint(8000, 20000)
            # Add some randomness
            revenue_amount = max(5000, base_revenue + random.randint(-3000, 5000))
            
            sample_data.append({
                'period': f"Period {period_number}",
                'revenue': revenue_amount
            })
            
            # Move to next 2-month period
            if current_date.month <= 10:
                current_date = current_date.replace(month=current_date.month + 2)
            else:
                # Handle year transition
                if current_date.month == 11:
                    current_date = current_date.replace(year=current_date.year + 1, month=1)
                else:  # month == 12
                    current_date = current_date.replace(year=current_date.year + 1, month=2)
            
            period_number += 1
        
        return sample_data
    
    def _generate_sample_orders_data(self, date_from, date_to):
        """Generate sample orders data for demonstration when no real data exists"""
        import random
        daily_data = []
        current_date = date_from
        
        # Generate realistic sample orders data
        base_orders = 5  # Base daily orders
        
        while current_date <= date_to:
            # Add some randomness to make it look realistic
            # More orders on weekends
            if current_date.weekday() >= 5:  # Weekend
                orders = base_orders + random.randint(2, 8)
            else:  # Weekday
                orders = base_orders + random.randint(-2, 5)
            
            daily_data.append({
                'date': current_date.strftime('%m/%d'),
                'orders': max(0, orders)  # Ensure non-negative
            })
            
            current_date += timedelta(days=1)
        
        return daily_data
    
    def _generate_sample_monthly_revenue_data(self, date_from, date_to):
        """Generate sample monthly revenue data for demonstration when no real data exists"""
        import random
        monthly_data = []
        current_date = date_from.replace(day=1)  # Start from first day of month
        
        # Generate realistic sample revenue data
        base_revenue = 6000  # Base monthly revenue
        
        while current_date <= date_to:
            # Add some randomness to make it look realistic
            revenue = base_revenue + random.randint(-1500, 2500)
            
            monthly_data.append({
                'month': current_date.strftime('%b %Y'),
                'revenue': max(0, revenue)  # Ensure non-negative
            })
            
            # Move to next month
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1)
        
        return monthly_data
    
    def _generate_sample_monthly_orders_data(self, date_from, date_to):
        """Generate sample monthly orders data for demonstration when no real data exists"""
        import random
        monthly_data = []
        current_date = date_from.replace(day=1)  # Start from first day of month
        
        # Generate realistic sample orders data
        base_orders = 150  # Base monthly orders
        
        while current_date <= date_to:
            # Add some randomness to make it look realistic
            orders = base_orders + random.randint(-40, 80)
            
            monthly_data.append({
                'month': current_date.strftime('%b %Y'),
                'orders': max(0, orders)  # Ensure non-negative
            })
            
            # Move to next month
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1)
        
        return monthly_data
    
    def _generate_sample_hourly_orders_data(self, date_from, date_to):
        """Generate sample hourly orders data for demonstration when no real data exists"""
        import random
        sample_data = []
        current_date = date_from
        
        while current_date <= date_to:
            for hour in range(24):
                # Generate realistic hourly patterns (higher during business hours)
                if 9 <= hour <= 17:  # Business hours
                    base_orders = random.randint(2, 8)
                elif 18 <= hour <= 22:  # Evening
                    base_orders = random.randint(1, 5)
                else:  # Night/early morning
                    base_orders = random.randint(0, 2)
                
                # Weekend adjustment
                if current_date.weekday() >= 5:
                    base_orders = int(base_orders * 1.2)
                
                sample_data.append({
                    'hour': f"{hour:02d}:00",
                    'orders': base_orders
                })
            
            current_date += timedelta(days=1)
        
        return sample_data
    
    def _generate_sample_weekly_orders_data(self, date_from, date_to):
        """Generate sample weekly orders data for demonstration when no real data exists"""
        import random
        sample_data = []
        current_date = date_from
        
        # Start from the beginning of the week (Monday)
        days_since_monday = current_date.weekday()
        week_start = current_date - timedelta(days=days_since_monday)
        
        week_number = 1
        while week_start <= date_to:
            # Generate random weekly orders
            base_orders = random.randint(30, 80)
            # Add some randomness
            orders_count = max(10, base_orders + random.randint(-15, 20))
            
            sample_data.append({
                'week': f"Week {week_number}",
                'orders': orders_count
            })
            
            week_start += timedelta(days=7)
            week_number += 1
        
        return sample_data
    
    def _generate_sample_bimonthly_orders_data(self, date_from, date_to):
        """Generate sample bi-monthly orders data for demonstration when no real data exists"""
        import random
        sample_data = []
        current_date = date_from.replace(day=1)
        period_number = 1
        
        while current_date <= date_to:
            # Generate random bi-monthly orders
            base_orders = random.randint(200, 500)
            # Add some randomness
            orders_count = max(100, base_orders + random.randint(-50, 100))
            
            sample_data.append({
                'period': f"Period {period_number}",
                'orders': orders_count
            })
            
            # Move to next 2-month period
            if current_date.month <= 10:
                current_date = current_date.replace(month=current_date.month + 2)
            else:
                # Handle year transition
                if current_date.month == 11:
                    current_date = current_date.replace(year=current_date.year + 1, month=1)
                else:  # month == 12
                    current_date = current_date.replace(year=current_date.year + 1, month=2)
            
            period_number += 1
        
        return sample_data
    
    def _get_status_distribution_data(self):
        """Get status distribution data based on selected period filter"""
        try:
            date_from, date_to = self._get_date_range()
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to)
            ])
            
            status_counts = {}
            status_revenue = {}
            
            for order in orders:
                status = order.status or 'unknown'
                status_counts[status] = status_counts.get(status, 0) + 1
                status_revenue[status] = status_revenue.get(status, 0) + (order.total_amount or 0)
            
            # Define colors for different statuses
            status_colors = {
                '1': '#ffc107',  # Pending
                '2': '#28a745',  # Delivered
                '3': '#dc3545',  # Cancelled
                'pending': '#ffc107',
                'processing': '#17a2b8',
                'shipped': '#007bff',
                'delivered': '#28a745',
                'cancelled': '#dc3545',
                'refunded': '#6c757d',
                'unknown': '#6f42c1'
            }
            
            # Define status labels for better display
            status_labels = {
                '1': 'Pending',
                '2': 'Delivered', 
                '3': 'Cancelled',
                'pending': 'Pending',
                'processing': 'Processing',
                'shipped': 'Shipped',
                'delivered': 'Delivered',
                'cancelled': 'Cancelled',
                'refunded': 'Refunded',
                'unknown': 'Unknown'
            }
            
            labels = [status_labels.get(status, status) for status in status_counts.keys()]
            data = list(status_counts.values())
            colors = [status_colors.get(status, '#6f42c1') for status in status_counts.keys()]
            
            return json.dumps({
                'labels': labels,
                'datasets': [{
                    'data': data,
                    'backgroundColor': colors,
                    'borderWidth': 2,
                    'borderColor': '#fff'
                }],
                'revenue_data': status_revenue,
                'total_orders': sum(data),
                'status_breakdown_over_time': self._get_status_breakdown_over_time(date_from, date_to)
            })
        except Exception as e:
            _logger.error(f"Error getting status distribution data: {e}")
            return '{}'
    
    def _get_platform_distribution_data(self):
        """Get platform distribution data based on selected period filter"""
        try:
            date_from, date_to = self._get_date_range()
            
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to)
            ])
            
            platform_counts = {}
            platform_revenue = {}
            
            for order in orders:
                platform = order.platform or 'unknown'
                platform_counts[platform] = platform_counts.get(platform, 0) + 1
                platform_revenue[platform] = platform_revenue.get(platform, 0) + (order.total_amount or 0)
            
            # Define colors for different platforms
            platform_colors = {
                'youcan': '#17a2b8',
                'shopify': '#28a745',
                'woocommerce': '#7b68ee',
                'magento': '#ff6347',
                'unknown': '#6c757d'
            }
            
            labels = list(platform_counts.keys())
            data = list(platform_counts.values())
            colors = [platform_colors.get(platform, '#6c757d') for platform in labels]
            
            return json.dumps({
                'labels': labels,
                'datasets': [{
                    'data': data,
                    'backgroundColor': colors,
                    'borderWidth': 2,
                    'borderColor': '#fff'
                }],
                'revenue_data': platform_revenue,
                'total_orders': sum(data),
                'platform_breakdown_over_time': self._get_platform_breakdown_over_time(date_from, date_to)
            })
        except Exception as e:
            _logger.error(f"Error getting platform distribution data: {e}")
            return '{}'
    
    def _get_platform_breakdown_over_time(self, date_from, date_to):
        """Get platform breakdown over time for trend analysis"""
        try:
            period_days = (date_to - date_from).days + 1
            platform_data = {}
            
            if period_days <= 31:  # Daily breakdown for month or less
                current_date = date_from
                while current_date <= date_to:
                    day_start = datetime.combine(current_date, datetime.min.time())
                    day_end = datetime.combine(current_date, datetime.max.time())
                    
                    orders = self.env['ecom.order'].search([
                        ('date_order', '>=', day_start),
                        ('date_order', '<=', day_end)
                    ])
                    
                    date_key = current_date.strftime('%m/%d')
                    platform_data[date_key] = {}
                    
                    for order in orders:
                        platform = order.platform or 'unknown'
                        if platform not in platform_data[date_key]:
                            platform_data[date_key][platform] = 0
                        platform_data[date_key][platform] += 1
                    
                    current_date += timedelta(days=1)
            
            return platform_data
             
        except Exception as e:
             _logger.error(f"Error getting platform breakdown over time: {e}")
             return {}
    
    def _get_status_breakdown_over_time(self, date_from, date_to):
        """Get status breakdown over time for trend analysis"""
        try:
            period_days = (date_to - date_from).days + 1
            status_data = {}
            
            if period_days <= 31:  # Daily breakdown for month or less
                current_date = date_from
                while current_date <= date_to:
                    day_start = datetime.combine(current_date, datetime.min.time())
                    day_end = datetime.combine(current_date, datetime.max.time())
                    
                    orders = self.env['ecom.order'].search([
                        ('date_order', '>=', day_start),
                        ('date_order', '<=', day_end)
                    ])
                    
                    date_key = current_date.strftime('%m/%d')
                    status_data[date_key] = {
                        'pending': 0,
                        'processing': 0,
                        'delivered': 0,
                        'cancelled': 0
                    }
                    
                    for order in orders:
                        status = order.status or 'unknown'
                        # Map numeric statuses to text
                        if status == '1':
                            status = 'pending'
                        elif status == '2':
                            status = 'delivered'
                        elif status == '3':
                            status = 'cancelled'
                        
                        if status in status_data[date_key]:
                            status_data[date_key][status] += 1
                    
                    current_date += timedelta(days=1)
            
            return status_data
            
        except Exception as e:
            _logger.error(f"Error getting status breakdown over time: {e}")
            return {}
     
    def _get_top_products_data(self, date_from, date_to):
        """Get top products data"""
        try:
            # This is a simplified version - you might need to adjust based on your order line model
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to)
            ])
            
            # Group by product (assuming you have product info in orders)
            product_data = {}
            for order in orders:
                # This is a placeholder - adjust based on your actual product field
                product_name = getattr(order, 'product_name', 'Unknown Product')
                if product_name not in product_data:
                    product_data[product_name] = {'quantity': 0, 'revenue': 0}
                
                product_data[product_name]['quantity'] += 1  # or actual quantity field
                product_data[product_name]['revenue'] += order.total_amount
            
            # Sort by revenue and get top 10
            sorted_products = sorted(product_data.items(), key=lambda x: x[1]['revenue'], reverse=True)[:10]
            
            result = []
            for product_name, data in sorted_products:
                result.append({
                    'product': product_name,
                    'quantity': data['quantity'],
                    'revenue': data['revenue']
                })
            
            return json.dumps(result)
        except Exception as e:
            _logger.error(f"Error getting top products data: {e}")
            return '[]'
    
    # Action Methods
    def action_refresh_dashboard(self):
        """Refresh dashboard data"""
        self._compute_kpis()
        self._compute_growth()
        self._compute_status_breakdown()
        self._compute_platform_breakdown()
        self._compute_chart_data()
        self._compute_table_data()
        self._compute_recent_orders()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
    
    def action_view_orders(self):
        """View all orders"""
        date_from, date_to = self._get_date_range()
        
        return {
            'name': 'Orders',
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.order',
            'view_mode': 'tree,form',
            'domain': [('date_order', '>=', date_from), ('date_order', '<=', date_to)],
            'context': {'create': False}
        }
    
    def action_view_pending_orders(self):
        """View pending orders"""
        date_from, date_to = self._get_date_range()
        
        return {
            'name': 'Pending Orders',
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.order',
            'view_mode': 'tree,form',
            'domain': [
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to),
                ('status', '=', '1')
            ],
            'context': {'create': False}
        }
    
    def action_view_delivered_orders(self):
        """View delivered orders"""
        date_from, date_to = self._get_date_range()
        
        return {
            'name': 'Delivered Orders',
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.order',
            'view_mode': 'tree,form',
            'domain': [
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to),
                ('status', '=', '2')
            ],
            'context': {'create': False}
        }
    
    def action_view_cancelled_orders(self):
        """View cancelled orders"""
        date_from, date_to = self._get_date_range()
        
        return {
            'name': 'Cancelled Orders',
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.order',
            'view_mode': 'tree,form',
            'domain': [
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to),
                ('status', '=', '3')
            ],
            'context': {'create': False}
        }
    
    def action_export_report(self):
        """Export dashboard report as Excel file"""
        try:
            # Import required modules
            import xlsxwriter
            import base64
            from io import BytesIO
            
            # Create a workbook and add worksheets
            output = BytesIO()
            workbook = xlsxwriter.Workbook(output, {'in_memory': True})
            
            # Create worksheets
            summary_sheet = workbook.add_worksheet('Dashboard Summary')
            orders_sheet = workbook.add_worksheet('Orders Data')
            
            # Define formats
            header_format = workbook.add_format({
                'bold': True,
                'font_size': 14,
                'bg_color': '#4472C4',
                'font_color': 'white',
                'align': 'center',
                'valign': 'vcenter'
            })
            
            subheader_format = workbook.add_format({
                'bold': True,
                'font_size': 12,
                'bg_color': '#D9E2F3',
                'align': 'center'
            })
            
            currency_format = workbook.add_format({'num_format': '#,##0.00'})
            percent_format = workbook.add_format({'num_format': '0.0%'})
            
            # Get date range
            date_from, date_to = self._get_date_range()
            
            # Summary Sheet
            summary_sheet.write('A1', 'E-commerce Dashboard Report', header_format)
            summary_sheet.write('A2', f'Period: {date_from} to {date_to}', subheader_format)
            
            # KPIs Section
            summary_sheet.write('A4', 'Key Performance Indicators', subheader_format)
            summary_sheet.write('A5', 'Total Orders:')
            summary_sheet.write('B5', self.total_orders)
            summary_sheet.write('A6', 'Total Revenue:')
            summary_sheet.write('B6', self.total_revenue, currency_format)
            summary_sheet.write('A7', 'Average Order Value:')
            summary_sheet.write('B7', self.avg_order_value, currency_format)
            summary_sheet.write('A8', 'Conversion Rate:')
            summary_sheet.write('B8', self.conversion_rate / 100, percent_format)
            
            # Growth Section
            summary_sheet.write('A10', 'Growth Metrics', subheader_format)
            summary_sheet.write('A11', 'Order Growth:')
            summary_sheet.write('B11', self.order_growth / 100, percent_format)
            summary_sheet.write('A12', 'Revenue Growth:')
            summary_sheet.write('B12', self.revenue_growth / 100, percent_format)
            summary_sheet.write('A13', 'AOV Growth:')
            summary_sheet.write('B13', self.aov_growth / 100, percent_format)
            
            # Status Breakdown
            summary_sheet.write('A15', 'Order Status Breakdown', subheader_format)
            summary_sheet.write('A16', 'Pending Orders:')
            summary_sheet.write('B16', self.pending_orders)
            summary_sheet.write('A17', 'Delivered Orders:')
            summary_sheet.write('B17', self.delivered_orders)
            summary_sheet.write('A18', 'Cancelled Orders:')
            summary_sheet.write('B18', self.cancelled_orders)
            
            # Platform Breakdown
            summary_sheet.write('A20', 'Platform Breakdown', subheader_format)
            summary_sheet.write('A21', 'YouCan Orders:')
            summary_sheet.write('B21', self.youcan_orders)
            summary_sheet.write('A22', 'YouCan Revenue:')
            summary_sheet.write('B22', self.youcan_revenue, currency_format)
            summary_sheet.write('A23', 'Shopify Orders:')
            summary_sheet.write('B23', self.shopify_orders)
            summary_sheet.write('A24', 'Shopify Revenue:')
            summary_sheet.write('B24', self.shopify_revenue, currency_format)
            
            # Orders Data Sheet
            orders = self.env['ecom.order'].search([
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to)
            ])
            
            # Headers for orders sheet
            orders_headers = ['Order ID', 'Date', 'Customer', 'Platform', 'Status', 'Total Amount']
            for col, header in enumerate(orders_headers):
                orders_sheet.write(0, col, header, subheader_format)
            
            # Orders data
            for row, order in enumerate(orders, 1):
                orders_sheet.write(row, 0, order.name or '')
                orders_sheet.write(row, 1, order.date_order.strftime('%Y-%m-%d') if order.date_order else '')
                orders_sheet.write(row, 2, order.customer_name or '')
                orders_sheet.write(row, 3, order.platform or '')
                orders_sheet.write(row, 4, dict(order._fields['status'].selection).get(order.status, ''))
                orders_sheet.write(row, 5, order.total_amount or 0, currency_format)
            
            # Adjust column widths
            summary_sheet.set_column('A:A', 20)
            summary_sheet.set_column('B:B', 15)
            orders_sheet.set_column('A:F', 15)
            
            workbook.close()
            output.seek(0)
            
            # Create attachment
            filename = f'dashboard_report_{date_from}_{date_to}.xlsx'
            attachment = self.env['ir.attachment'].create({
                'name': filename,
                'type': 'binary',
                'datas': base64.b64encode(output.read()),
                'res_model': self._name,
                'res_id': self.id,
                'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            })
            
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/{attachment.id}?download=true',
                'target': 'self',
            }
            
        except ImportError:
            # Fallback if xlsxwriter is not available
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Export Error',
                    'message': 'xlsxwriter library is required for Excel export. Please install it using: pip install xlsxwriter',
                    'type': 'warning',
                    'sticky': True,
                }
            }
        except Exception as e:
            _logger.error(f"Error exporting dashboard report: {e}")
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Export Error',
                    'message': f'Failed to export report: {str(e)}',
                    'type': 'danger',
                    'sticky': True,
                }
            }
    
    def action_expand_chart(self):
        """Action for expanding chart view"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Chart Expansion',
                'message': 'Chart expansion feature coming soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_refresh_data(self):
        """Action for refreshing dashboard data"""
        self.ensure_one()
        # Trigger a refresh of the dashboard data by returning the current view
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.dashboard',
            'res_id': self.id,
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'current',
        }
    
    def action_refresh_period(self):
        """Refresh period data"""
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.dashboard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'current',
        }
    
    def action_expand_revenue_chart(self):
        """Action for expanding revenue chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Revenue Chart',
                'message': 'Revenue chart expansion feature coming soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_expand_status_chart(self):
        """Action for expanding status chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Status Chart',
                'message': 'Status chart expansion feature coming soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_expand_orders_chart(self):
        """Action for expanding orders chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Orders Chart',
                'message': 'Orders chart expansion feature coming soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_expand_platform_chart(self):
        """Action for expanding platform chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Platform Chart',
                'message': 'Platform chart expansion feature coming soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_set_period_today(self):
        """Set period filter to today"""
        self.period_filter = 'today'
        return True
    
    def action_set_period_yesterday(self):
        """Set period filter to yesterday"""
        self.period_filter = 'yesterday'
        return True
    
    def action_set_period_this_week(self):
        """Set period filter to this week"""
        self.period_filter = 'this_week'
        return True
    
    def action_set_period_last_week(self):
        """Set period filter to last week"""
        self.period_filter = 'last_week'
        return True
    
    def action_set_period_this_month(self):
        """Set period filter to this month"""
        self.period_filter = 'this_month'
        return True
    
    def action_set_period_last_month(self):
        """Set period filter to last month"""
        self.period_filter = 'last_month'
        return True
    
    def action_set_period_this_quarter(self):
        """Set period filter to this quarter"""
        self.period_filter = 'this_quarter'
        return True
    
    def action_set_period_last_quarter(self):
        """Set period filter to last quarter"""
        self.period_filter = 'last_quarter'
        return True
    
    def action_set_period_this_year(self):
        """Set period filter to this year"""
        self.period_filter = 'this_year'
        return True
    
    def action_set_period_last_year(self):
        """Set period filter to last year"""
        self.period_filter = 'last_year'
        return True
    
    def action_set_period_custom(self):
        """Set period filter to custom"""
        self.period_filter = 'custom'
        return True

    def action_apply_custom_filter(self):
        """Apply custom date filter"""
        self.ensure_one()
        if self.period_filter == 'custom' and self.date_from and self.date_to:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Filter Applied',
                    'message': f'Custom date filter applied: {self.date_from} to {self.date_to}',
                    'type': 'success',
                    'sticky': False,
                }
            }
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Filter Error',
                'message': 'Please select both start and end dates for custom filter',
                'type': 'warning',
                'sticky': False,
            }
        }
    
    def action_refresh_all_charts(self):
        """Refresh all charts data"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.dashboard',
            'res_id': self.id,
            'view_mode': 'form',
            'view_id': self.env.ref('ecommerce_connector.view_ecom_graph_form').id,
            'target': 'current',
        }
    
    def action_export_all_charts(self):
        """Export all charts as images"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Export Charts',
                'message': 'Chart export functionality will be available soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_print_charts(self):
        """Print charts"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Print Charts',
                'message': 'Chart printing functionality will be available soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_download_revenue_chart(self):
        """Download revenue chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Download Chart',
                'message': 'Revenue chart download will be available soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_download_orders_chart(self):
        """Download orders chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Download Chart',
                'message': 'Orders chart download will be available soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_download_status_chart(self):
        """Download status chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Download Chart',
                'message': 'Status chart download will be available soon!',
                'type': 'info',
                'sticky': False,
            }
        }
    
    def action_download_platform_chart(self):
        """Download platform chart"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Download Chart',
                'message': 'Platform chart download will be available soon!',
                'type': 'info',
                'sticky': False,
            }
        }

    @api.model
    def create_dashboard_record(self):
        """Create a dashboard record if none exists"""
        existing = self.search([], limit=1)
        if not existing:
            return self.create({})
        return existing
    
    @api.model
    def read_chart_payload(self, dashboard_id):
        """Read chart data payload for JavaScript consumption"""
        try:
            # Validate dashboard_id is a valid integer
            if not isinstance(dashboard_id, int):
                try:
                    dashboard_id = int(dashboard_id)
                except (ValueError, TypeError):
                    _logger.warning(f"Invalid dashboard_id '{dashboard_id}', creating new dashboard")
                    dashboard = self.create_dashboard_record()
                    dashboard_id = dashboard.id
            
            dashboard = self.browse(dashboard_id)
            if not dashboard.exists():
                dashboard = self.create_dashboard_record()
            
            # Parse chart data from JSON fields
            revenue_data = json.loads(dashboard.revenue_chart_data or '{}')
            orders_data = json.loads(dashboard.orders_chart_data or '{}')
            status_data = json.loads(dashboard.status_chart_data or '{}')
            platform_data = json.loads(dashboard.platform_chart_data or '{}')
            
            # Format data for Chart.js consumption
            payload = {
                'charts': {
                    'revenue': {
                        'labels': revenue_data.get('labels', []),
                        'data': revenue_data.get('datasets', [{}])[0].get('data', []) if revenue_data.get('datasets') else [],
                        'colors': [revenue_data.get('datasets', [{}])[0].get('borderColor', '#667eea')] if revenue_data.get('datasets') else ['#667eea']
                    },
                    'orders': {
                        'labels': orders_data.get('labels', []),
                        'data': orders_data.get('datasets', [{}])[0].get('data', []) if orders_data.get('datasets') else [],
                        'colors': [orders_data.get('datasets', [{}])[0].get('backgroundColor', '#28a745')] if orders_data.get('datasets') else ['#28a745']
                    },
                    'status': {
                        'labels': status_data.get('labels', []),
                        'data': status_data.get('datasets', [{}])[0].get('data', []) if status_data.get('datasets') else [],
                        'colors': status_data.get('datasets', [{}])[0].get('backgroundColor', ['#28a745', '#ffc107', '#dc3545']) if status_data.get('datasets') else ['#28a745', '#ffc107', '#dc3545']
                    },
                    'platform': {
                        'labels': platform_data.get('labels', []),
                        'data': platform_data.get('datasets', [{}])[0].get('data', []) if platform_data.get('datasets') else [],
                        'colors': platform_data.get('datasets', [{}])[0].get('backgroundColor', ['#17a2b8', '#6f42c1']) if platform_data.get('datasets') else ['#17a2b8', '#6f42c1']
                    }
                },
                'kpis': {
                    'total_orders': dashboard.total_orders,
                    'total_revenue': dashboard.total_revenue,
                    'avg_order_value': dashboard.avg_order_value,
                    'conversion_rate': dashboard.conversion_rate
                }
            }
            
            _logger.info(f"Chart payload generated for dashboard {dashboard_id}: {payload}")
            return payload
            
        except Exception as e:
            _logger.error(f"Error reading chart payload: {e}")
            return {
                'charts': {
                    'revenue': {'labels': [], 'data': [], 'colors': ['#667eea']},
                    'orders': {'labels': [], 'data': [], 'colors': ['#28a745']},
                    'status': {'labels': [], 'data': [], 'colors': ['#28a745', '#ffc107', '#dc3545']},
                    'platform': {'labels': [], 'data': [], 'colors': ['#17a2b8', '#6f42c1']}
                },
                'kpis': {
                    'total_orders': 0,
                    'total_revenue': 0,
                    'avg_order_value': 0,
                    'conversion_rate': 0
                }
            }
    
    @api.model
    def set_period_and_get_payload(self, dashboard_id, period_filter, date_from=None, date_to=None):
        """Set period filter and return updated chart payload"""
        try:
            # Validate dashboard_id is a valid integer
            if not isinstance(dashboard_id, int):
                try:
                    dashboard_id = int(dashboard_id)
                except (ValueError, TypeError):
                    _logger.warning(f"Invalid dashboard_id '{dashboard_id}', creating new dashboard")
                    dashboard = self.create_dashboard_record()
                    dashboard_id = dashboard.id
            
            dashboard = self.browse(dashboard_id)
            if not dashboard.exists():
                dashboard = self.create_dashboard_record()
            
            # Update period filter
            dashboard.period_filter = period_filter
            
            # Update custom dates if provided
            if period_filter == 'custom' and date_from and date_to:
                dashboard.date_from = date_from
                dashboard.date_to = date_to
            
            # Force recomputation of chart data
            dashboard._compute_chart_data()
            dashboard._compute_kpis()
            dashboard._compute_growth()
            dashboard._compute_status_breakdown()
            dashboard._compute_platform_breakdown()
            
            # Return updated payload
            return self.read_chart_payload(dashboard.id)
            
        except Exception as e:
            _logger.error(f"Error setting period and getting payload: {e}")
            return self.read_chart_payload(dashboard_id)
    
    @api.model
    def get_real_time_chart_data(self, dashboard_id):
        """Get real-time chart data from recent_orders_ids for immediate display"""
        try:
            # Validate dashboard_id is a valid integer
            if not isinstance(dashboard_id, int):
                try:
                    dashboard_id = int(dashboard_id)
                except (ValueError, TypeError):
                    _logger.warning(f"Invalid dashboard_id '{dashboard_id}', creating new dashboard")
                    dashboard = self.create_dashboard_record()
                    dashboard_id = dashboard.id
            
            dashboard = self.browse(dashboard_id)
            if not dashboard.exists():
                dashboard = self.create_dashboard_record()
            
            # Get recent orders from the computed field
            recent_orders = dashboard.recent_orders_ids
            
            if not recent_orders:
                return {
                    'revenue': {'labels': ['No Data'], 'data': [0]},
                    'orders': {'labels': ['No Data'], 'data': [0]}
                }
            
            # Group orders by date for trend analysis
            from collections import defaultdict
            daily_revenue = defaultdict(float)
            daily_orders = defaultdict(int)
            
            for order in recent_orders:
                if order.date_order:
                    date_key = order.date_order.strftime('%m/%d')
                    daily_revenue[date_key] += order.total_amount or 0
                    daily_orders[date_key] += 1
            
            # Sort by date and prepare chart data
            sorted_dates = sorted(daily_revenue.keys())
            
            # Ensure we have at least some data points
            if not sorted_dates:
                return {
                    'revenue': {'labels': ['No Data'], 'data': [0]},
                    'orders': {'labels': ['No Data'], 'data': [0]}
                }
            
            # Take last 7 days for better visualization
            last_dates = sorted_dates[-7:] if len(sorted_dates) > 7 else sorted_dates
            
            revenue_data = {
                'labels': last_dates,
                'data': [daily_revenue[date] for date in last_dates]
            }
            
            orders_data = {
                'labels': last_dates,
                'data': [daily_orders[date] for date in last_dates]
            }
            
            _logger.info(f"Real-time chart data generated for dashboard {dashboard_id}: revenue={revenue_data}, orders={orders_data}")
            
            return {
                'revenue': revenue_data,
                'orders': orders_data
            }
            
        except Exception as e:
            _logger.error(f"Error getting real-time chart data: {e}")
            return {
                'revenue': {'labels': ['Error'], 'data': [0]},
                'orders': {'labels': ['Error'], 'data': [0]}
            }