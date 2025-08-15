odoo.define('ecommerce_connector.ai_chatbot', [
    'web.Widget',
    'web.ajax',
    'web.core'
], function (require) {
'use strict';

var Widget = require('web.Widget');
var ajax = require('web.ajax');
var core = require('web.core');
var _t = core._t;

// Fallback for missing dependencies
var AbstractField = Widget;
var fieldRegistry = {
    add: function() {}
};
var rpc = {
    query: function(params) {
        return ajax.jsonRpc('/web/dataset/call_kw', 'call', {
            model: params.model,
            method: params.method,
            args: params.args || [],
            kwargs: params.kwargs || {}
        });
    }
};
var Dialog = Widget;

/**
 * AI Chatbot Widget
 * Provides an interactive chat interface for the AI assistant
 */
var AIChatbotWidget = AbstractField.extend({
    template: 'AIChatbotWidget',
    events: {
        'click .send-message-btn': '_onSendMessage',
        'keypress .message-input': '_onKeyPress',
        'change .language-selector': '_onLanguageChange',
        'click .sample-question': '_onSampleQuestionClick',
    },

    /**
     * Initialize the widget
     */
    init: function () {
        this._super.apply(this, arguments);
        this.messages = [];
        this.currentLanguage = 'en';
        this.isTyping = false;
    },

    /**
     * Start the widget
     */
    start: function () {
        var self = this;
        return this._super().then(function () {
            self._initializeChat();
            self._addWelcomeMessage();
            self._addMessageHoverEffects();
            self._addSendButtonEffects();
            self._initializeParticleBackground();
        });
    },

    /**
     * Initialize chat interface
     */
    _initializeChat: function () {
        this.$messageContainer = this.$('.chat-messages');
        this.$messageInput = this.$('.message-input');
        this.$sendButton = this.$('.send-message-btn');
        this.$languageSelector = this.$('.language-selector');
        
        // Auto-resize textarea
        this.$messageInput.on('input', this._autoResizeTextarea.bind(this));
    },

    /**
     * Add welcome message
     */
    _addWelcomeMessage: function () {
        var welcomeMessages = {
            'en': 'Hello! I\'m your AI business assistant. Ask me about your sales, revenue, best products, or customer loyalty. I can help you in English, French, or Darija!',
            'fr': 'Bonjour! Je suis votre assistant commercial IA. Demandez-moi des informations sur vos ventes, revenus, meilleurs produits ou fidélité client. Je peux vous aider en anglais, français ou darija!',
            'ar': 'أهلا وسهلا! أنا مساعدك التجاري الذكي. اسألني عن مبيعاتك، إيراداتك، أفضل منتجاتك، أو ولاء العملاء. يمكنني مساعدتك بالإنجليزية، الفرنسية، أو الدارجة!'
        };
        
        this._addMessage('ai', welcomeMessages[this.currentLanguage] || welcomeMessages['en']);
    },

    /**
     * Handle send message button click
     */
    _onSendMessage: function (event) {
        event.preventDefault();
        this._sendMessage();
    },

    /**
     * Handle enter key press in message input
     */
    _onKeyPress: function (event) {
        if (event.which === 13 && !event.shiftKey) {
            event.preventDefault();
            this._sendMessage();
        }
    },

    /**
     * Handle language change
     */
    _onLanguageChange: function (event) {
        this.currentLanguage = $(event.target).val();
        this._addWelcomeMessage();
    },

    /**
     * Handle sample question click with animation
     */
    _onSampleQuestionClick: function (event) {
        var $target = $(event.target);
        var question = $target.text();
        
        // Add click animation
        $target.addClass('sample-clicked');
        setTimeout(function() {
            $target.removeClass('sample-clicked');
        }, 200);
        
        // Type the question with animation
        this._typeQuestion(question);
    },

    /**
     * Send message to AI
     */
    _sendMessage: function () {
        var message = this.$messageInput.val().trim();
        if (!message) {
            return;
        }

        // Add user message
        this._addMessage('user', message);
        this.$messageInput.val('');
        this._autoResizeTextarea();

        // Show typing indicator
        this._showTypingIndicator();

        // Send to backend
        this._callAI(message);
    },

    /**
     * Call AI backend
     */
    _callAI: function (message) {
        var self = this;
        
        rpc.query({
            model: 'ecom.ai.chat.message',
            method: 'process_message',
            args: [message, this.currentLanguage],
        }).then(function (response) {
            self._hideTypingIndicator();
            self._addMessage('ai', response.response || 'Sorry, I couldn\'t process your request.');
        }).catch(function (error) {
            self._hideTypingIndicator();
            console.error('AI Chat Error:', error);
            
            var errorMessages = {
                'en': 'Sorry, I encountered an error. Please try again.',
                'fr': 'Désolé, j\'ai rencontré une erreur. Veuillez réessayer.',
                'ar': 'عذراً، واجهت خطأ. يرجى المحاولة مرة أخرى.'
            };
            
            self._addMessage('ai', errorMessages[self.currentLanguage] || errorMessages['en']);
        });
    },

    /**
     * Add message to chat with animation
     */
    _addMessage: function (sender, content) {
        var messageHtml = this._renderMessage(sender, content);
        
        // Add with fade-in animation
        messageHtml.css({
            opacity: 0,
            transform: 'translateY(20px)'
        });
        
        this.$messageContainer.append(messageHtml);
        
        // Animate in
        messageHtml.animate({
            opacity: 1
        }, 300).css({
            transform: 'translateY(0)'
        });
        
        this._scrollToBottom();
        
        // Store message
        this.messages.push({
            sender: sender,
            content: content,
            timestamp: new Date()
        });
        
        // Add sound effect for AI messages
        if (sender === 'ai') {
            this._playNotificationSound();
        }
    },

    /**
     * Render message HTML
     */
    _renderMessage: function (sender, content) {
        var avatar = sender === 'user' ? '<i class="fa fa-user"></i>' : '<i class="fa fa-robot"></i>';
        var messageClass = sender === 'user' ? 'user' : 'ai';
        
        return $(`
            <div class="message-bubble ${messageClass}">
                <div class="message-avatar">${avatar}</div>
                <div class="message-content">${this._formatMessage(content)}</div>
            </div>
        `);
    },

    /**
     * Format message content
     */
    _formatMessage: function (content) {
        // Convert newlines to <br>
        content = content.replace(/\n/g, '<br>');
        
        // Make URLs clickable
        content = content.replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank">$1</a>');
        
        // Format numbers with commas
        content = content.replace(/\b(\d{1,3}(?:,\d{3})*)\b/g, '<strong>$1</strong>');
        
        return content;
    },

    /**
     * Show typing indicator with animation
     */
    _showTypingIndicator: function () {
        if (this.isTyping) return;
        
        this.isTyping = true;
        var typingHtml = $(`
            <div class="message-bubble ai typing-indicator" style="opacity: 0; transform: translateY(10px);">
                <div class="message-avatar"><i class="fa fa-robot fa-pulse"></i></div>
                <div class="message-content">
                    <span class="typing-text">AI is thinking</span>
                    <div class="typing-dots">
                        <span></span>
                        <span></span>
                        <span></span>
                    </div>
                </div>
            </div>
        `);
        
        this.$messageContainer.append(typingHtml);
        
        // Animate in
        typingHtml.animate({
            opacity: 1
        }, 200).css({
            transform: 'translateY(0)'
        });
        
        this._scrollToBottom();
        
        // Animate typing text
        this._animateTypingText();
    },

    /**
     * Hide typing indicator
     */
    _hideTypingIndicator: function () {
        this.isTyping = false;
        this.$('.typing-indicator').remove();
    },

    /**
     * Auto-resize textarea
     */
    _autoResizeTextarea: function () {
        var textarea = this.$messageInput[0];
        textarea.style.height = 'auto';
        textarea.style.height = Math.min(textarea.scrollHeight, 120) + 'px';
    },

    /**
     * Scroll to bottom of messages with smooth animation
     */
    _scrollToBottom: function () {
        var container = this.$messageContainer[0];
        $(container).animate({
            scrollTop: container.scrollHeight
        }, 300, 'swing');
    },

    /**
     * Clear chat
     */
    clearChat: function () {
        this.messages = [];
        this.$messageContainer.empty();
        this._addWelcomeMessage();
    },

    /**
     * Export chat history
     */
    exportChat: function () {
        var chatData = {
            messages: this.messages,
            language: this.currentLanguage,
            timestamp: new Date()
        };
        
        var dataStr = JSON.stringify(chatData, null, 2);
        var dataBlob = new Blob([dataStr], {type: 'application/json'});
        var url = URL.createObjectURL(dataBlob);
        
        var link = document.createElement('a');
        link.href = url;
        link.download = 'ai_chat_history.json';
        link.click();
        
        URL.revokeObjectURL(url);
    },
    
    /**
     * Play notification sound for AI responses
     */
    _playNotificationSound: function () {
        try {
            var audio = new Audio('data:audio/wav;base64,UklGRnoGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoGAACBhYqFbF1fdJivrJBhNjVgodDbq2EcBj+a2/LDciUFLIHO8tiJNwgZaLvt559NEAxQp+PwtmMcBjiR1/LMeSwFJHfH8N2QQAoUXrTp66hVFApGn+DyvmwhBSuBzvLZiTYIG2m98OScTgwOUarm7blmGgU7k9n1unEiBC13yO/eizEIHWq+8+OWT');
            audio.volume = 0.1;
            audio.play().catch(function() {});
        } catch (e) {
            // Ignore audio errors
        }
    },
    
    /**
     * Animate typing text
     */
    _animateTypingText: function () {
        var self = this;
        var texts = ['AI is thinking', 'AI is analyzing', 'AI is processing'];
        var currentIndex = 0;
        
        var interval = setInterval(function() {
            if (!self.isTyping) {
                clearInterval(interval);
                return;
            }
            
            currentIndex = (currentIndex + 1) % texts.length;
            self.$('.typing-text').fadeOut(200, function() {
                $(this).text(texts[currentIndex]).fadeIn(200);
            });
        }, 1500);
    },
    
    /**
     * Add hover effects to messages
     */
    _addMessageHoverEffects: function () {
        var self = this;
        
        this.$messageContainer.on('mouseenter', '.message-bubble', function() {
            $(this).addClass('message-hover');
            // Add subtle glow effect
            $(this).css({
                'filter': 'brightness(1.05)',
                'border-left': '4px solid #3b82f6'
            });
        }).on('mouseleave', '.message-bubble', function() {
            $(this).removeClass('message-hover');
            $(this).css({
                'filter': 'brightness(1)',
                'border-left': 'none'
            });
        });
    },
    
    /**
     * Add pulse effect to send button
     */
    _addSendButtonEffects: function () {
        var self = this;
        
        // Enhanced click animation
        this.$sendButton.on('click', function() {
            $(this).addClass('btn-pulse');
            
            // Add success feedback
            var originalText = $(this).text();
            $(this).html('<i class="fa fa-check"></i> Sent!');
            
            setTimeout(function() {
                self.$sendButton.removeClass('btn-pulse');
                self.$sendButton.html(originalText);
            }, 1200);
        });
        
        // Enhanced ripple effect with multiple colors
        this.$sendButton.on('click', function(e) {
            var ripple = $('<span class="ripple"></span>');
            var rect = this.getBoundingClientRect();
            var size = Math.max(rect.width, rect.height);
            var x = e.clientX - rect.left - size / 2;
            var y = e.clientY - rect.top - size / 2;
            
            ripple.css({
                width: size,
                height: size,
                left: x,
                top: y,
                background: 'radial-gradient(circle, rgba(59,130,246,0.6), rgba(59,130,246,0.1))'
            });
            
            $(this).append(ripple);
            
            setTimeout(function() {
                 ripple.remove();
             }, 800);
         });
         
         // Add hover glow effect
         this.$sendButton.hover(
             function() {
                 $(this).css({
                     'box-shadow': '0 0 20px rgba(59,130,246,0.5)',
                     'transform': 'scale(1.05)'
                 });
             },
             function() {
                 $(this).css({
                     'box-shadow': '',
                     'transform': 'scale(1)'
                 });
             }
         );
     },
     
     /**
      * Type question with typewriter effect
      */
     _typeQuestion: function (question) {
         var self = this;
         var i = 0;
         
         this.$messageInput.val('');
         this.$messageInput.focus();
         
         var typeInterval = setInterval(function() {
             if (i < question.length) {
                 self.$messageInput.val(self.$messageInput.val() + question.charAt(i));
                 i++;
                 self._autoResizeTextarea();
             } else {
                 clearInterval(typeInterval);
                 setTimeout(function() {
                     self._sendMessage();
                 }, 500);
             }
         }, 50);
     },
     
     /**
      * Initialize particle background effect
      */
     _initializeParticleBackground: function () {
         var self = this;
         var $chatContainer = this.$('.ai-chatbot-container');
         
         // Create particles container
         var $particlesContainer = $('<div class="particles-container"></div>');
         $chatContainer.prepend($particlesContainer);
         
         // Create enhanced particles with different types
         for (var i = 0; i < 30; i++) {
             var $particle = $('<div class="particle"></div>');
             var particleType = i % 3;
             var size = Math.random() * 4 + 3;
             
             $particle.css({
                 left: Math.random() * 100 + '%',
                 width: size + 'px',
                 height: size + 'px',
                 animationDelay: Math.random() * 8 + 's',
                 animationDuration: (Math.random() * 4 + 6) + 's',
                 opacity: Math.random() * 0.5 + 0.3
             });
             
             // Add different particle effects
             if (particleType === 0) {
                 $particle.addClass('particle-blue');
             } else if (particleType === 1) {
                 $particle.addClass('particle-gold');
             } else {
                 $particle.addClass('particle-green');
             }
             
             $particlesContainer.append($particle);
         }
         
         // Add interactive particle spawning on click
         this.$el.on('click', function(e) {
             var $newParticle = $('<div class="particle particle-click"></div>');
             $newParticle.css({
                 left: (e.pageX - $(this).offset().left) + 'px',
                 top: (e.pageY - $(this).offset().top) + 'px',
                 position: 'absolute',
                 animation: 'floatSlow 2s ease-out forwards'
             });
             
             $particlesContainer.append($newParticle);
             
             setTimeout(function() {
                 $newParticle.remove();
             }, 2000);
         });
     }
});

/**
 * AI Chat Message Field Widget
 */
var AIChatMessageField = AbstractField.extend({
    supportedFieldTypes: ['text'],
    
    init: function () {
        this._super.apply(this, arguments);
        this.chatWidget = null;
    },
    
    start: function () {
        var self = this;
        return this._super().then(function () {
            self.chatWidget = new AIChatbotWidget(self);
            return self.chatWidget.appendTo(self.$el);
        });
    },
    
    destroy: function () {
        if (this.chatWidget) {
            this.chatWidget.destroy();
        }
        this._super();
    }
});

// Register the field widget
fieldRegistry.add('ai_chatbot', AIChatMessageField);

return {
    AIChatbotWidget: AIChatbotWidget,
    AIChatMessageField: AIChatMessageField
};

});