odoo.define('ecommerce_connector.web_scraper', [
    'web.AbstractAction',
    'web.core',
    'web.rpc',
    'web.Dialog',
    'web.framework',
    'web.session'
], function(require) {
    'use strict';

    var AbstractAction = require('web.AbstractAction');
    var core = require('web.core');
    var rpc = require('web.rpc');
    var Dialog = require('web.Dialog');
    var framework = require('web.framework');
    var session = require('web.session');

var _t = core._t;
var QWeb = core.qweb;

    /**
     * Web Scraper Widget for enhanced scraping interface
     */
    var WebScraperWidget = AbstractAction.extend({
        template: 'WebScraperWidget',
        events: {
            'click .btn-start-scraping': '_onStartScraping',
            'click .btn-reset-scraper': '_onResetScraper',
            'click .btn-validate-url': '_onValidateUrl',
            'click .btn-refresh-status': '_onRefreshStatus',
            'click .btn-view-products': '_onViewProducts',
            'click .btn-create-product': '_onCreateProduct',
            'click .btn-bulk-create': '_onBulkCreate',
            'change input[name="url"]': '_onUrlChange',
            'keyup input[name="url"]': '_onUrlKeyup'
        },

        init: function (parent, action) {
            this._super.apply(this, arguments);
            this.scraper_id = action.context.active_id || false;
            this.polling_interval = null;
            this.scraped_products = [];
        },

        start: function () {
            var self = this;
            return this._super().then(function () {
                if (self.scraper_id) {
                    self._loadScraperData();
                    self._startPolling();
                }
            });
        },

        destroy: function () {
            if (this.polling_interval) {
                clearInterval(this.polling_interval);
            }
            this._super();
        },

        /**
         * Load scraper data from server
         */
        _loadScraperData: function () {
            var self = this;
            return rpc.query({
                route: '/ecommerce_connector/scraper/status',
                params: {
                    scraper_id: this.scraper_id
                }
            }).then(function (result) {
                if (result.success) {
                    self._updateScraperStatus(result);
                } else {
                    self._showError(result.error);
                }
            });
        },

        /**
         * Update scraper status in UI
         */
        _updateScraperStatus: function (data) {
            var $status = this.$('.scraper-status');
            var $progress = this.$('.scraper-progress');
            var $results = this.$('.scraper-results');

            // Update status badge
            $status.removeClass('badge-secondary badge-primary badge-success badge-danger')
                   .addClass(this._getStatusBadgeClass(data.state))
                   .text(this._getStatusText(data.state));

            // Update progress bar
            if (data.state === 'running') {
                $progress.show().find('.progress-bar')
                        .css('width', (data.progress || 0) + '%')
                        .text((data.progress || 0) + '%');
            } else {
                $progress.hide();
            }

            // Update results
            if (data.state === 'done') {
                $results.show();
                this.$('.products-count').text(data.scraped_products_count || 0);
                this.$('.classification').text(data.classification || 'Unknown');
                this.$('.confidence-score').text(((data.confidence_score || 0) * 100).toFixed(1) + '%');
                
                if (data.scraped_products_count > 0) {
                    this.$('.btn-view-products, .btn-bulk-create').show();
                }
            } else {
                $results.hide();
                this.$('.btn-view-products, .btn-bulk-create').hide();
            }

            // Update error message
            if (data.error_message) {
                this.$('.error-message').show().text(data.error_message);
            } else {
                this.$('.error-message').hide();
            }

            // Update timestamps
            if (data.scraping_started_at) {
                this.$('.started-at').text(moment(data.scraping_started_at).format('YYYY-MM-DD HH:mm:ss'));
            }
            if (data.scraping_completed_at) {
                this.$('.completed-at').text(moment(data.scraping_completed_at).format('YYYY-MM-DD HH:mm:ss'));
            }
        },

        /**
         * Get status badge CSS class
         */
        _getStatusBadgeClass: function (state) {
            switch (state) {
                case 'draft': return 'badge-secondary';
                case 'running': return 'badge-primary';
                case 'done': return 'badge-success';
                case 'error': return 'badge-danger';
                default: return 'badge-secondary';
            }
        },

        /**
         * Get status text
         */
        _getStatusText: function (state) {
            switch (state) {
                case 'draft': return _t('Draft');
                case 'running': return _t('Running');
                case 'done': return _t('Completed');
                case 'error': return _t('Error');
                default: return _t('Unknown');
            }
        },

        /**
         * Start polling for status updates
         */
        _startPolling: function () {
            var self = this;
            if (this.polling_interval) {
                clearInterval(this.polling_interval);
            }
            this.polling_interval = setInterval(function () {
                self._loadScraperData();
            }, 3000); // Poll every 3 seconds
        },

        /**
         * Stop polling
         */
        _stopPolling: function () {
            if (this.polling_interval) {
                clearInterval(this.polling_interval);
                this.polling_interval = null;
            }
        },

        /**
         * Handle start scraping button click
         */
        _onStartScraping: function (ev) {
            ev.preventDefault();
            var self = this;
            
            framework.blockUI();
            rpc.query({
                route: '/ecommerce_connector/scraper/start',
                params: {
                    scraper_id: this.scraper_id
                }
            }).then(function (result) {
                framework.unblockUI();
                if (result.success) {
                    self._showSuccess(_t('Scraping started successfully'));
                    self._loadScraperData();
                } else {
                    self._showError(result.error);
                }
            }).catch(function (error) {
                framework.unblockUI();
                self._showError(error.message || _t('Failed to start scraping'));
            });
        },

        /**
         * Handle reset scraper button click
         */
        _onResetScraper: function (ev) {
            ev.preventDefault();
            var self = this;
            
            Dialog.confirm(this, _t('Are you sure you want to reset this scraper? All scraped data will be lost.'), {
                confirm_callback: function () {
                    framework.blockUI();
                    rpc.query({
                        route: '/ecommerce_connector/scraper/reset',
                        params: {
                            scraper_id: self.scraper_id
                        }
                    }).then(function (result) {
                        framework.unblockUI();
                        if (result.success) {
                            self._showSuccess(_t('Scraper reset successfully'));
                            self._loadScraperData();
                        } else {
                            self._showError(result.error);
                        }
                    }).catch(function (error) {
                        framework.unblockUI();
                        self._showError(error.message || _t('Failed to reset scraper'));
                    });
                }
            });
        },

        /**
         * Handle validate URL button click
         */
        _onValidateUrl: function (ev) {
            ev.preventDefault();
            var url = this.$('input[name="url"]').val();
            if (!url) {
                this._showError(_t('Please enter a URL'));
                return;
            }

            var self = this;
            framework.blockUI();
            rpc.query({
                route: '/ecommerce_connector/scraper/validate_url',
                params: {
                    url: url
                }
            }).then(function (result) {
                framework.unblockUI();
                if (result.success) {
                    var message = result.robots_message;
                    if (result.is_allowed) {
                        self._showSuccess(message);
                    } else {
                        self._showWarning(message);
                    }
                } else {
                    self._showError(result.error);
                }
            }).catch(function (error) {
                framework.unblockUI();
                self._showError(error.message || _t('Failed to validate URL'));
            });
        },

        /**
         * Handle refresh status button click
         */
        _onRefreshStatus: function (ev) {
            ev.preventDefault();
            this._loadScraperData();
        },

        /**
         * Handle view products button click
         */
        _onViewProducts: function (ev) {
            ev.preventDefault();
            this._loadScrapedProducts();
        },

        /**
         * Load scraped products
         */
        _loadScrapedProducts: function () {
            var self = this;
            framework.blockUI();
            rpc.query({
                route: '/ecommerce_connector/scraper/products',
                params: {
                    scraper_id: this.scraper_id,
                    limit: 50,
                    offset: 0
                }
            }).then(function (result) {
                framework.unblockUI();
                if (result.success) {
                    self.scraped_products = result.products;
                    self._showProductsDialog(result.products);
                } else {
                    self._showError(result.error);
                }
            }).catch(function (error) {
                framework.unblockUI();
                self._showError(error.message || _t('Failed to load products'));
            });
        },

        /**
         * Show products dialog
         */
        _showProductsDialog: function (products) {
            var self = this;
            var $content = $(QWeb.render('ScrapedProductsDialog', {
                products: products
            }));

            var dialog = new Dialog(this, {
                title: _t('Scraped Products'),
                size: 'large',
                $content: $content,
                buttons: [{
                    text: _t('Close'),
                    close: true
                }]
            });

            dialog.open();

            // Add event handlers for product actions
            $content.on('click', '.btn-create-single', function (ev) {
                var product_id = $(ev.currentTarget).data('product-id');
                self._createSingleProduct(product_id);
            });
        },

        /**
         * Handle create product button click
         */
        _onCreateProduct: function (ev) {
            ev.preventDefault();
            var product_id = $(ev.currentTarget).data('product-id');
            this._createSingleProduct(product_id);
        },

        /**
         * Create single product
         */
        _createSingleProduct: function (product_id) {
            var self = this;
            framework.blockUI();
            rpc.query({
                route: '/ecommerce_connector/scraper/create_product',
                params: {
                    scraped_product_id: product_id
                }
            }).then(function (result) {
                framework.unblockUI();
                if (result.success) {
                    self._showSuccess(_t('Product created: ') + result.product_name);
                } else {
                    self._showError(result.error);
                }
            }).catch(function (error) {
                framework.unblockUI();
                self._showError(error.message || _t('Failed to create product'));
            });
        },

        /**
         * Handle bulk create button click
         */
        _onBulkCreate: function (ev) {
            ev.preventDefault();
            var self = this;
            
            Dialog.confirm(this, _t('Create Odoo products for all scraped items?'), {
                confirm_callback: function () {
                    framework.blockUI();
                    rpc.query({
                        route: '/ecommerce_connector/scraper/bulk_create_products',
                        params: {
                            scraper_id: self.scraper_id
                        }
                    }).then(function (result) {
                        framework.unblockUI();
                        if (result.success) {
                            var message = _t('Created ') + result.created_count + _t(' products');
                            if (result.error_count > 0) {
                                message += _t(', ') + result.error_count + _t(' errors');
                            }
                            self._showSuccess(message);
                        } else {
                            self._showError(result.error);
                        }
                    }).catch(function (error) {
                        framework.unblockUI();
                        self._showError(error.message || _t('Failed to create products'));
                    });
                }
            });
        },

        /**
         * Handle URL change
         */
        _onUrlChange: function (ev) {
            var url = $(ev.currentTarget).val();
            this.$('.btn-validate-url').prop('disabled', !url);
        },

        /**
         * Handle URL keyup
         */
        _onUrlKeyup: function (ev) {
            if (ev.which === 13) { // Enter key
                this._onValidateUrl(ev);
            }
        },

        /**
         * Show success message
         */
        _showSuccess: function (message) {
            this.do_notify(_t('Success'), message, false);
        },

        /**
         * Show error message
         */
        _showError: function (message) {
            this.do_warn(_t('Error'), message, false);
        },

        /**
         * Show warning message
         */
        _showWarning: function (message) {
            this.do_notify(_t('Warning'), message, true);
        }
    });

    // Register the widget
    core.action_registry.add('web_scraper_widget', WebScraperWidget);

    return WebScraperWidget;
});