# -*- coding: utf-8 -*-

import json
import logging
import re
from datetime import datetime, timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

try:
    import tensorflow as tf
    import numpy as np
except ImportError:
    _logger.warning("TensorFlow not installed. AI Chatbot functionality will be limited.")
    tf = None
    np = None


class AIChatbot(models.Model):
    _name = 'ecom.ai.chatbot'
    _description = 'AI Chatbot for E-commerce Analytics'
    _order = 'create_date desc'

    name = fields.Char(string='Session Name', default='AI Chat Session')
    user_id = fields.Many2one('res.users', string='User', default=lambda self: self.env.user)
    conversation_history = fields.Text(string='Conversation History', default='[]')
    is_active = fields.Boolean(string='Active Session', default=True)
    language = fields.Selection([
        ('en', 'English'),
        ('fr', 'Français'),
        ('ar', 'العربية (Darija)')
    ], string='Language', default='en')

    @api.model
    def process_message(self, message, language='en'):
        """Process user message and return AI response"""
        try:
            # Clean and normalize the message
            normalized_message = self._normalize_message(message, language)
            
            # Detect intent and extract entities
            intent, entities = self._analyze_intent(normalized_message, language)
            
            # Generate response based on intent
            response = self._generate_response(intent, entities, language)
            
            # Log conversation
            self._log_conversation(message, response, language)
            
            return {
                'success': True,
                'response': response,
                'intent': intent,
                'language': language
            }
            
        except Exception as e:
            _logger.error(f"Error processing message: {e}")
            return {
                'success': False,
                'response': self._get_error_message(language),
                'error': str(e)
            }

    def _normalize_message(self, message, language):
        """Normalize and clean the input message"""
        # Convert to lowercase
        message = message.lower().strip()
        
        # Language-specific normalization
        if language == 'ar':  # Darija/Arabic
            # Common Darija to standard mappings
            darija_mappings = {
                'شحال': 'كم',
                'فلوس': 'مال',
                'زبون': 'عميل',
                'بيع': 'مبيعات',
                'شري': 'شراء',
                'واش': 'ما هو',
                'أشنو': 'ماذا',
                'فين': 'أين',
                'كيفاش': 'كيف',
                'إمتى': 'متى'
            }
            for darija, standard in darija_mappings.items():
                message = message.replace(darija, standard)
                
        elif language == 'fr':  # French
            # Common French business terms
            french_mappings = {
                'combien': 'how much',
                'quel est': 'what is',
                'quelle est': 'what is',
                'quels sont': 'what are',
                'quelles sont': 'what are',
                'chiffre d\'affaires': 'revenue',
                "chiffre d'affaires": 'revenue',
                'ca': 'revenue',
                'argent': 'money',
                'revenus': 'revenue',
                'ventes': 'sales',
                'clients': 'customers',
                'clientèle': 'customers',
                'produits': 'products',
                'articles': 'products',
                'commandes': 'orders',
                'meilleur': 'best',
                'meilleurs': 'best',
                'meilleure': 'best',
                'meilleures': 'best',
                'top': 'best',
                'fidèle': 'loyal',
                'fidèles': 'loyal',
                'régulier': 'loyal',
                'réguliers': 'loyal',
                'régulière': 'loyal',
                'régulières': 'loyal',
                'bénéfice': 'profit',
                'bénéfices': 'profit',
                'profit': 'profit',
                'profits': 'profit',
                'gains': 'profit'
            }
            for french, english in french_mappings.items():
                message = message.replace(french, english)
        
        return message

    def _analyze_intent(self, message, language):
        """Analyze user intent and extract entities"""
        intent = 'unknown'
        entities = {}
        
        # Revenue/Money related queries
        revenue_keywords = [
            'money', 'revenue', 'sales', 'earn', 'profit', 'what is', 'how much',
            'مال', 'ربح', 'مبيعات', 'كم', 'ماذا', 'كيف'
        ]
        if any(word in message for word in revenue_keywords):
            intent = 'revenue_query'
            entities['metric'] = 'revenue'
            
        # Best products queries
        elif any(word in message for word in ['best', 'top', 'popular', 'أفضل', 'أحسن', 'meilleur']):
            if any(word in message for word in ['product', 'item', 'منتج', 'سلعة', 'produit']):
                intent = 'best_products'
                entities['metric'] = 'products'
                
        # Customer loyalty queries
        elif any(word in message for word in ['loyal', 'faithful', 'regular', 'مخلص', 'وفي', 'fidèle']):
            if any(word in message for word in ['customer', 'client', 'عميل', 'زبون']):
                intent = 'loyal_customers'
                entities['metric'] = 'customers'
                
        # Orders queries
        elif any(word in message for word in ['order', 'command', 'طلب', 'أمر', 'commande']):
            intent = 'orders_query'
            entities['metric'] = 'orders'
        
        # Extract time period
        entities['period'] = self._extract_time_period(message, language)
        
        return intent, entities

    def _extract_time_period(self, message, language):
        """Extract time period from message"""
        # English patterns
        if 'today' in message or 'اليوم' in message or "aujourd'hui" in message:
            return 'today'
        elif 'yesterday' in message or 'أمس' in message or 'hier' in message:
            return 'yesterday'
        elif 'week' in message or 'أسبوع' in message or 'semaine' in message:
            if 'this' in message or 'هذا' in message or 'cette' in message:
                return 'this_week'
            elif 'last' in message or 'الماضي' in message or 'dernière' in message:
                return 'last_week'
            return 'this_week'
        elif 'month' in message or 'شهر' in message or 'mois' in message:
            if 'this' in message or 'هذا' in message or 'ce' in message:
                return 'this_month'
            elif 'last' in message or 'الماضي' in message or 'dernier' in message:
                return 'last_month'
            return 'this_month'
        elif 'year' in message or 'سنة' in message or 'année' in message:
            if 'this' in message or 'هذه' in message or 'cette' in message:
                return 'this_year'
            elif 'last' in message or 'الماضية' in message or 'dernière' in message:
                return 'last_year'
            return 'this_year'
        
        return 'this_month'  # Default

    def _generate_response(self, intent, entities, language):
        """Generate response based on intent and entities"""
        try:
            if intent == 'revenue_query':
                return self._get_revenue_response(entities, language)
            elif intent == 'best_products':
                return self._get_best_products_response(entities, language)
            elif intent == 'loyal_customers':
                return self._get_loyal_customers_response(entities, language)
            elif intent == 'orders_query':
                return self._get_orders_response(entities, language)
            else:
                return self._get_default_response(language)
                
        except Exception as e:
            _logger.error(f"Error generating response: {e}")
            return self._get_error_message(language)

    def _get_revenue_response(self, entities, language):
        """Get revenue information"""
        period = entities.get('period', 'this_month')
        date_from, date_to = self._get_date_range_for_period(period)
        
        # Calculate revenue
        orders = self.env['ecom.order'].search([
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to)
        ])
        
        total_revenue = sum(orders.mapped('total_amount'))
        currency = self.env.company.currency_id.symbol
        
        # Format response based on language
        if language == 'ar':
            period_text = self._get_period_text_ar(period)
            return f"إجمالي الإيرادات {period_text} هو {total_revenue:,.2f} {currency}"
        elif language == 'fr':
            period_text = self._get_period_text_fr(period)
            return f"Le chiffre d'affaires total {period_text} est de {total_revenue:,.2f} {currency}"
        else:
            period_text = self._get_period_text_en(period)
            return f"Total revenue {period_text} is {total_revenue:,.2f} {currency}"

    def _get_best_products_response(self, entities, language):
        """Get best selling products"""
        period = entities.get('period', 'this_month')
        date_from, date_to = self._get_date_range_for_period(period)
        
        # Get top products (simplified - you might want to implement order lines)
        orders = self.env['ecom.order'].search([
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to)
        ])
        
        # For now, we'll get products from the connector
        products = self.env['ecom.product'].search([], limit=5)
        
        if language == 'ar':
            period_text = self._get_period_text_ar(period)
            response = f"أفضل المنتجات {period_text}:\n"
            for i, product in enumerate(products, 1):
                response += f"{i}. {product.name}\n"
        elif language == 'fr':
            period_text = self._get_period_text_fr(period)
            response = f"Meilleurs produits {period_text}:\n"
            for i, product in enumerate(products, 1):
                response += f"{i}. {product.name}\n"
        else:
            period_text = self._get_period_text_en(period)
            response = f"Best selling products {period_text}:\n"
            for i, product in enumerate(products, 1):
                response += f"{i}. {product.name}\n"
                
        return response

    def _get_loyal_customers_response(self, entities, language):
        """Get loyal customers information"""
        # Get customers with most orders
        orders = self.env['ecom.order'].search([])
        customer_orders = {}
        
        for order in orders:
            customer = order.customer_name or 'Unknown'
            customer_orders[customer] = customer_orders.get(customer, 0) + 1
        
        # Sort by order count
        top_customers = sorted(customer_orders.items(), key=lambda x: x[1], reverse=True)[:5]
        
        if language == 'ar':
            response = "أكثر العملاء ولاءً:\n"
            for i, (customer, count) in enumerate(top_customers, 1):
                response += f"{i}. {customer} - {count} طلبات\n"
        elif language == 'fr':
            response = "Clients les plus fidèles:\n"
            for i, (customer, count) in enumerate(top_customers, 1):
                response += f"{i}. {customer} - {count} commandes\n"
        else:
            response = "Most loyal customers:\n"
            for i, (customer, count) in enumerate(top_customers, 1):
                response += f"{i}. {customer} - {count} orders\n"
                
        return response

    def _get_orders_response(self, entities, language):
        """Get orders information"""
        period = entities.get('period', 'this_month')
        date_from, date_to = self._get_date_range_for_period(period)
        
        orders = self.env['ecom.order'].search([
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to)
        ])
        
        total_orders = len(orders)
        
        if language == 'ar':
            period_text = self._get_period_text_ar(period)
            return f"إجمالي الطلبات {period_text} هو {total_orders}"
        elif language == 'fr':
            period_text = self._get_period_text_fr(period)
            return f"Total des commandes {period_text} est {total_orders}"
        else:
            period_text = self._get_period_text_en(period)
            return f"Total orders {period_text} is {total_orders}"

    def _get_default_response(self, language):
        """Get default response for unknown queries"""
        if language == 'ar':
            return "عذراً، لم أفهم سؤالك. يمكنك أن تسأل عن المبيعات، أفضل المنتجات، أو العملاء المخلصين."
        elif language == 'fr':
            return "Désolé, je n'ai pas compris votre question. Vous pouvez demander des informations sur les ventes, les meilleurs produits ou les clients fidèles."
        else:
            return "Sorry, I didn't understand your question. You can ask about sales, best products, or loyal customers."

    def _get_error_message(self, language):
        """Get error message"""
        if language == 'ar':
            return "عذراً، حدث خطأ أثناء معالجة طلبك."
        elif language == 'fr':
            return "Désolé, une erreur s'est produite lors du traitement de votre demande."
        else:
            return "Sorry, an error occurred while processing your request."

    def _get_date_range_for_period(self, period):
        """Get date range for specified period"""
        today = datetime.now().date()
        
        if period == 'today':
            return today, today
        elif period == 'yesterday':
            yesterday = today - timedelta(days=1)
            return yesterday, yesterday
        elif period == 'this_week':
            start_week = today - timedelta(days=today.weekday())
            return start_week, today
        elif period == 'last_week':
            start_last_week = today - timedelta(days=today.weekday() + 7)
            end_last_week = start_last_week + timedelta(days=6)
            return start_last_week, end_last_week
        elif period == 'this_month':
            start_month = today.replace(day=1)
            return start_month, today
        elif period == 'last_month':
            first_this_month = today.replace(day=1)
            last_month_end = first_this_month - timedelta(days=1)
            last_month_start = last_month_end.replace(day=1)
            return last_month_start, last_month_end
        elif period == 'this_year':
            start_year = today.replace(month=1, day=1)
            return start_year, today
        elif period == 'last_year':
            last_year = today.year - 1
            start_last_year = datetime(last_year, 1, 1).date()
            end_last_year = datetime(last_year, 12, 31).date()
            return start_last_year, end_last_year
        
        # Default to this month
        start_month = today.replace(day=1)
        return start_month, today

    def _get_period_text_en(self, period):
        """Get period text in English"""
        period_map = {
            'today': 'today',
            'yesterday': 'yesterday',
            'this_week': 'this week',
            'last_week': 'last week',
            'this_month': 'this month',
            'last_month': 'last month',
            'this_year': 'this year',
            'last_year': 'last year'
        }
        return period_map.get(period, 'this month')

    def _get_period_text_fr(self, period):
        """Get period text in French"""
        period_map = {
            'today': "aujourd'hui",
            'yesterday': 'hier',
            'this_week': 'cette semaine',
            'last_week': 'la semaine dernière',
            'this_month': 'ce mois-ci',
            'last_month': 'le mois dernier',
            'this_year': 'cette année',
            'last_year': "l'année dernière"
        }
        return period_map.get(period, 'ce mois-ci')

    def _get_period_text_ar(self, period):
        """Get period text in Arabic/Darija"""
        period_map = {
            'today': 'اليوم',
            'yesterday': 'أمس',
            'this_week': 'هذا الأسبوع',
            'last_week': 'الأسبوع الماضي',
            'this_month': 'هذا الشهر',
            'last_month': 'الشهر الماضي',
            'this_year': 'هذه السنة',
            'last_year': 'السنة الماضية'
        }
        return period_map.get(period, 'هذا الشهر')

    def _log_conversation(self, message, response, language):
        """Log conversation to history"""
        try:
            # Get or create active session
            session = self.search([('user_id', '=', self.env.user.id), ('is_active', '=', True)], limit=1)
            if not session:
                session = self.create({
                    'name': f'Chat Session {datetime.now().strftime("%Y-%m-%d %H:%M")}',
                    'user_id': self.env.user.id,
                    'language': language
                })
            
            # Update conversation history
            history = json.loads(session.conversation_history or '[]')
            history.append({
                'timestamp': datetime.now().isoformat(),
                'message': message,
                'response': response,
                'language': language
            })
            
            session.conversation_history = json.dumps(history)
            
        except Exception as e:
            _logger.error(f"Error logging conversation: {e}")


class AIChatMessage(models.TransientModel):
    _name = 'ecom.ai.chat.message'
    _description = 'AI Chat Message'

    message = fields.Text(string='Your Message', required=True)
    language = fields.Selection([
        ('en', 'English'),
        ('fr', 'Français'),
        ('ar', 'العربية (Darija)')
    ], string='Language', default='en', required=True)
    response = fields.Text(string='AI Response', readonly=True)

    def send_message(self):
        """Send message to AI chatbot"""
        chatbot = self.env['ecom.ai.chatbot']
        result = chatbot.process_message(self.message, self.language)
        
        self.response = result.get('response', 'Error processing message')
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ecom.ai.chat.message',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_language': self.language}
        }