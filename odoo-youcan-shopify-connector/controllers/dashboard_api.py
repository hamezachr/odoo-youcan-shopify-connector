# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request
import json
import logging

_logger = logging.getLogger(__name__)

class DashboardAPI(http.Controller):
    """
    API Controller for E-commerce Dashboard
    Provides endpoints to fetch real dashboard data from PostgreSQL
    """

    @http.route('/ecommerce/dashboard/data', type='http', auth='user', methods=['GET'], csrf=False)
    def get_dashboard_data(self, **kwargs):
        """
        Get dashboard data including KPIs and chart data
        Returns JSON response with all dashboard information
        """
        try:
            # Get dashboard record
            dashboard_model = request.env['ecom.dashboard']
            dashboard = dashboard_model.search([('display_name', '=', 'E-commerce Dashboard')], limit=1)
            
            if not dashboard:
                # Create default dashboard if not exists
                dashboard = dashboard_model.create({
                    'display_name': 'E-commerce Dashboard',
                    'period_filter': 'this_month'
                })
                _logger.info(f"Created new dashboard record with ID: {dashboard.id}")
            
            # Get date range
            date_from, date_to = dashboard._get_date_range()
            
            # Prepare response data
            response_data = {
                'success': True,
                'dashboard_id': dashboard.id,
                'display_name': dashboard.display_name,
                'period_filter': dashboard.period_filter,
                'date_from': date_from.strftime('%Y-%m-%d') if date_from else None,
                'date_to': date_to.strftime('%Y-%m-%d') if date_to else None,
                'kpis': {
                    'total_orders': dashboard.total_orders,
                    'total_revenue': float(dashboard.total_revenue),
                    'avg_order_value': float(dashboard.avg_order_value),
                    'conversion_rate': float(dashboard.conversion_rate),
                    'orders_growth': float(dashboard.orders_growth),
                    'revenue_growth': float(dashboard.revenue_growth)
                },
                'charts': {
                    'revenue_chart_data': dashboard.revenue_chart_data,
                    'orders_chart_data': dashboard.orders_chart_data,
                    'status_chart_data': dashboard.status_chart_data,
                    'platform_chart_data': dashboard.platform_chart_data
                },
                'metadata': {
                    'last_updated': dashboard.write_date.strftime('%Y-%m-%d %H:%M:%S') if dashboard.write_date else None,
                    'orders_count_in_period': len(request.env['ecom.order'].search([
                        ('date_order', '>=', date_from),
                        ('date_order', '<=', date_to)
                    ])) if date_from and date_to else 0
                }
            }
            
            _logger.info(f"Dashboard data retrieved successfully for period {date_from} to {date_to}")
            
            return request.make_response(
                json.dumps(response_data, indent=2),
                headers=[('Content-Type', 'application/json')]
            )
            
        except Exception as e:
            _logger.error(f"Error retrieving dashboard data: {str(e)}")
            error_response = {
                'success': False,
                'error': str(e),
                'message': 'Failed to retrieve dashboard data'
            }
            return request.make_response(
                json.dumps(error_response, indent=2),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/ecommerce/dashboard/chart/<string:chart_type>', type='http', auth='user', methods=['GET'], csrf=False)
    def get_chart_data(self, chart_type, **kwargs):
        """
        Get specific chart data
        
        Args:
            chart_type: Type of chart (revenue, orders, status, platform)
        """
        try:
            # Validate chart type
            valid_charts = ['revenue', 'orders', 'status', 'platform']
            if chart_type not in valid_charts:
                raise ValueError(f"Invalid chart type. Must be one of: {', '.join(valid_charts)}")
            
            # Get dashboard record
            dashboard_model = request.env['ecom.dashboard']
            dashboard = dashboard_model.search([('display_name', '=', 'E-commerce Dashboard')], limit=1)
            
            if not dashboard:
                dashboard = dashboard_model.create({
                    'display_name': 'E-commerce Dashboard',
                    'period_filter': 'this_month'
                })
            
            # Get chart data based on type
            chart_field = f"{chart_type}_chart_data"
            chart_data = getattr(dashboard, chart_field, '{}')
            
            response_data = {
                'success': True,
                'chart_type': chart_type,
                'data': chart_data,
                'parsed_data': json.loads(chart_data) if chart_data and chart_data != '{}' else None
            }
            
            return request.make_response(
                json.dumps(response_data, indent=2),
                headers=[('Content-Type', 'application/json')]
            )
            
        except Exception as e:
            _logger.error(f"Error retrieving {chart_type} chart data: {str(e)}")
            error_response = {
                'success': False,
                'error': str(e),
                'chart_type': chart_type,
                'message': f'Failed to retrieve {chart_type} chart data'
            }
            return request.make_response(
                json.dumps(error_response, indent=2),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/ecommerce/dashboard/refresh', type='http', auth='user', methods=['POST'], csrf=False)
    def refresh_dashboard(self, **kwargs):
        """
        Refresh dashboard data by recomputing all fields
        """
        try:
            # Get dashboard record
            dashboard_model = request.env['ecom.dashboard']
            dashboard = dashboard_model.search([('display_name', '=', 'E-commerce Dashboard')], limit=1)
            
            if not dashboard:
                dashboard = dashboard_model.create({
                    'display_name': 'E-commerce Dashboard',
                    'period_filter': 'this_month'
                })
            
            # Force recomputation of computed fields
            dashboard._compute_kpis()
            dashboard._compute_chart_data()
            dashboard._compute_table_data()
            
            response_data = {
                'success': True,
                'message': 'Dashboard data refreshed successfully',
                'dashboard_id': dashboard.id,
                'last_updated': dashboard.write_date.strftime('%Y-%m-%d %H:%M:%S') if dashboard.write_date else None
            }
            
            _logger.info(f"Dashboard data refreshed for dashboard ID: {dashboard.id}")
            
            return request.make_response(
                json.dumps(response_data, indent=2),
                headers=[('Content-Type', 'application/json')]
            )
            
        except Exception as e:
            _logger.error(f"Error refreshing dashboard data: {str(e)}")
            error_response = {
                'success': False,
                'error': str(e),
                'message': 'Failed to refresh dashboard data'
            }
            return request.make_response(
                json.dumps(error_response, indent=2),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/ecommerce/dashboard/orders', type='http', auth='user', methods=['GET'], csrf=False)
    def get_orders_summary(self, **kwargs):
        """
        Get orders summary for the current dashboard period
        """
        try:
            # Get dashboard record
            dashboard_model = request.env['ecom.dashboard']
            dashboard = dashboard_model.search([('display_name', '=', 'E-commerce Dashboard')], limit=1)
            
            if not dashboard:
                dashboard = dashboard_model.create({
                    'display_name': 'E-commerce Dashboard',
                    'period_filter': 'this_month'
                })
            
            # Get date range
            date_from, date_to = dashboard._get_date_range()
            
            # Get orders in period
            orders = request.env['ecom.order'].search([
                ('date_order', '>=', date_from),
                ('date_order', '<=', date_to)
            ])
            
            # Prepare orders data
            orders_data = []
            for order in orders[:20]:  # Limit to first 20 orders
                orders_data.append({
                    'id': order.id,
                    'order_id': order.order_id,
                    'customer_name': order.customer_name,
                    'total_amount': float(order.total_amount),
                    'status': order.status,
                    'platform': order.platform,
                    'date_order': order.date_order.strftime('%Y-%m-%d %H:%M:%S') if order.date_order else None
                })
            
            response_data = {
                'success': True,
                'period': {
                    'from': date_from.strftime('%Y-%m-%d') if date_from else None,
                    'to': date_to.strftime('%Y-%m-%d') if date_to else None
                },
                'total_orders': len(orders),
                'orders_shown': len(orders_data),
                'orders': orders_data
            }
            
            return request.make_response(
                json.dumps(response_data, indent=2),
                headers=[('Content-Type', 'application/json')]
            )
            
        except Exception as e:
            _logger.error(f"Error retrieving orders summary: {str(e)}")
            error_response = {
                'success': False,
                'error': str(e),
                'message': 'Failed to retrieve orders summary'
            }
            return request.make_response(
                json.dumps(error_response, indent=2),
                headers=[('Content-Type', 'application/json')],
                status=500
            )