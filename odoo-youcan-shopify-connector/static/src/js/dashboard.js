odoo.define('ecommerce_connector.dashboard', [
    'web.core',
    'web.AbstractAction',
    'web.rpc'
], function (require) {
    "use strict";

    var core = require('web.core');
    var AbstractAction = require('web.AbstractAction');
    var rpc = require('web.rpc');
    var QWeb = core.qweb;

    var EcomDashboard = AbstractAction.extend({
        template: 'EcomDashboard',
        events: {
            'click .refresh_dashboard': '_onRefreshDashboard',
        },

        init: function(parent, action) {
            this._super.apply(this, arguments);
            this.dashboardData = {};
        },

        willStart: function() {
            var self = this;
            return this._super.apply(this, arguments).then(function() {
                return self._fetchDashboardData();
            });
        },

        start: function() {
            var self = this;
            return this._super.apply(this, arguments).then(function() {
                self._renderDashboard();
            });
        },

        _fetchDashboardData: function() {
            var self = this;
            return rpc.query({
                model: 'ecom.order',
                method: 'get_dashboard_data',
                args: [],
            }).then(function(result) {
                self.dashboardData = result;
            }).catch(function(error) {
                console.error('Dashboard data fetch error:', error);
                self.dashboardData = {};
            });
        },

        _renderDashboard: function() {
            this.$('.o_ecom_dashboard').html(QWeb.render('EcomDashboardContent', {
                widget: this,
                data: this.dashboardData,
            }));
        },

        _onRefreshDashboard: function(ev) {
            ev.preventDefault();
            this._fetchDashboardData().then(this._renderDashboard.bind(this)).catch(function(error) {
                console.error('Dashboard refresh error:', error);
            });
        },
    });

    core.action_registry.add('ecom_dashboard', EcomDashboard);

    return EcomDashboard;
});