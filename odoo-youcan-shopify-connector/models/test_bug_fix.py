import unittest
from unittest.mock import MagicMock, patch

# Add addon path to sys.path
import sys
import os

# This is a workaround to import odoo module
sys.path.append('/mnt/extra-addons')

from ecommerce_connector.models.ai_chatbot import AIChatbot

# Mock Odoo environment for standalone testing
class MockEnv:
    def __getitem__(self, key):
        if key == 'ai.chatbot':
            return AIChatbot()
        return MagicMock()

    def __contains__(self, item):
        return True

class TransactionCase(unittest.TestCase):
    def setUp(self):
        self.env = MockEnv()

class TestAIChatbotBugFix(TransactionCase):
    """Test cases for AI Chatbot bug fixes"""

    def setUp(self):
        super(TestAIChatbotBugFix, self).setUp()
        self.chatbot = self.env['ai.chatbot']

    @patch('odoo.addons.ecommerce_connector.models.ai_chatbot.AIChatbot._is_neural_network_available')
    @patch('odoo.addons.ecommerce_connector.models.ai_chatbot.AIChatbot._analyze_intent')
    @patch('odoo.addons.ecommerce_connector.models.ai_chatbot.AIChatbot._generate_response')
    def test_process_message_bug_fix(self, mock_generate_response, mock_analyze_intent, mock_is_nn_available):
        """Test that process_message runs without errors after bug fixes"""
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

if __name__ == '__main__':
    unittest.main()