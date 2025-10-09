import unittest
from unittest.mock import MagicMock, patch

from odoo.tests.common import TransactionCase

class TestAIChatbotBugFixOdoo(TransactionCase):
    """Test cases for AI Chatbot bug fixes within Odoo environment"""

    def setUp(self):
        super(TestAIChatbotBugFixOdoo, self).setUp()
        self.chatbot = self.env['ai.chatbot']

    @patch('odoo.addons.ecommerce_connector.models.ai_chatbot.AIChatbot._is_neural_network_available')
    @patch('odoo.addons.ecommerce_connector.models.ai_chatbot.AIChatbot._analyze_intent')
    @patch('odoo.addons.ecommerce_connector.models.ai_chatbot.AIChatbot._generate_response')
    def test_process_message_bug_fix_odoo(self, mock_generate_response, mock_analyze_intent, mock_is_nn_available):
        """Test that process_message runs without errors after bug fixes in Odoo"""
        # Mock the return values of dependencies
        mock_is_nn_available.return_value = False  # Test fallback logic
        mock_analyze_intent.return_value = ('greeting', {})
        mock_generate_response.return_value = "Hello! How can I help you?"

        # The message to test
        message = "Hello, how are you?"
        language = 'en'

        # Call the method to be tested
        result = self.chatbot.process_message(message, language)

        # Assertions
        self.assertTrue(result['success'])
        self.assertEqual(result['intent'], 'greeting')
        self.assertEqual(result['response'], "Hello! How can I help you?")
        
        # Verify that the mocked methods were called with the correct arguments
        mock_analyze_intent.assert_called_once_with('hello, how are you?', language)
        mock_generate_response.assert_called_once_with('greeting', {}, language)


# To run this test:
# odoo-bin shell -d <database_name> --test-file=/mnt/extra-addons/ecommerce_connector/models/test_bug_fix_odoo.py