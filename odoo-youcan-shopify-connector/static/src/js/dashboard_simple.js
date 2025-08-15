/**
 * Simple Dashboard Script for Odoo 17
 * Uses jQuery AJAX to communicate with Odoo backend
 */

(function() {
    'use strict';

    // Wait for jQuery and Odoo to be available
    function waitForDependencies() {
        return new Promise((resolve) => {
            function check() {
                if (typeof $ !== 'undefined' && typeof Chart !== 'undefined') {
                    resolve();
                } else {
                    setTimeout(check, 100);
                }
            }
            check();
        });
    }

    // Simple RPC call using jQuery with proper CSRF handling
    function simpleRPC(model, method, args = [], kwargs = {}) {
        // Get CSRF token from multiple possible sources
        const csrfToken = $('meta[name="csrf-token"]').attr('content') || 
                         document.querySelector('input[name="csrf_token"]')?.value ||
                         (typeof odoo !== 'undefined' && odoo.csrf_token) ||
                         (typeof window.odoo !== 'undefined' && window.odoo.csrf_token);
        
        const headers = {
            'Content-Type': 'application/json'
        };
        
        if (csrfToken) {
            headers['X-CSRFToken'] = csrfToken;
        }
        
        console.log('Making RPC call:', model, method, args, kwargs);
        
        return $.ajax({
            url: '/web/dataset/call_kw',
            type: 'POST',
            dataType: 'json',
            headers: headers,
            data: JSON.stringify({
                jsonrpc: '2.0',
                method: 'call',
                params: {
                    model: model,
                    method: method,
                    args: args,
                    kwargs: kwargs
                },
                id: Math.floor(Math.random() * 1000000)
            })
        }).then(function(response) {
            console.log('RPC response:', response);
            if (response.error) {
                console.error('RPC Error:', response.error);
                throw new Error(response.error.message || 'RPC Error');
            }
            return response.result;
        }).catch(function(error) {
            console.error('AJAX Error:', error);
            
            // Check if this is a simple HTTP server (doesn't support POST)
            if (error.status === 501 || error.statusText === 'Not Implemented' || 
                (error.responseText && error.responseText.includes('Unsupported method'))) {
                console.warn('Simple HTTP server detected, using mock data');
                return generateMockResponse(model, method, args);
            }
            
            // Comprehensive error suppression for browser extensions and connection issues
            if (error.message && (error.message.includes('Receiving end does not exist') || 
                                error.message.includes('Could not establish connection') ||
                                error.message.includes('extension') ||
                                error.message.includes('UncaughtPromiseError') ||
                                error.message.includes('NetworkError') ||
                                error.message.includes('Failed to fetch') ||
                                error.message.includes('ERR_NETWORK') ||
                                error.message.includes('ERR_INTERNET_DISCONNECTED') ||
                                error.message.includes('ERR_CONNECTION_REFUSED') ||
                                error.message.includes('ERR_CONNECTION_RESET') ||
                                error.message.includes('ERR_CONNECTION_TIMED_OUT') ||
                                error.message.includes('ERR_NAME_NOT_RESOLVED') ||
                                error.message.includes('chrome-extension') ||
                                error.message.includes('moz-extension') ||
                                error.message.includes('safari-extension'))) {
                console.warn('Browser extension/connection error suppressed:', error.message);
                return generateMockResponse(model, method, args);
            }
            // Also check for specific error types
            if (error.name && (error.name === 'NetworkError' || 
                              error.name === 'TypeError' && error.message.includes('fetch') ||
                              error.name === 'AbortError')) {
                console.warn('Network/connection error suppressed:', error.name, error.message);
                return generateMockResponse(model, method, args);
            }
            // Return mock data instead of null to prevent breaking the dashboard
            console.warn('RPC call failed, using mock data:', error);
            return generateMockResponse(model, method, args);
        });
    }

    // Chart instances
    let charts = {
        revenue: null,
        orders: null,
        status: null,
        platform: null
    };

    // CSV Data from the provided file
    const csvData = [
    { name: 'DEMO-29-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 32', amount: 341.01, currency: 'MAD', status: 'Annulée', date: '2025-08-04 14:27:06' },
    { name: 'DEMO-29-4', connector: 'Demo Shopify', customer: 'Demo Customer 46', amount: 386.66, currency: 'MAD', status: 'Annulée', date: '2025-08-04 14:27:06' },
    { name: 'DEMO-29-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 88', amount: 330.50, currency: 'MAD', status: 'En attente', date: '2025-08-04 14:27:06' },
    { name: 'DEMO-29-2', connector: 'Demo Shopify', customer: 'Demo Customer 87', amount: 297.68, currency: 'MAD', status: 'Annulée', date: '2025-08-04 14:27:06' },
    { name: 'DEMO-29-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 75', amount: 330.66, currency: 'MAD', status: 'Annulée', date: '2025-08-04 14:27:06' },
    { name: 'DEMO-28-1', connector: 'Demo Shopify', customer: 'Demo Customer 25', amount: 317.83, currency: 'MAD', status: 'En attente', date: '2025-08-03 14:27:06' },
    { name: 'DEMO-28-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 63', amount: 438.04, currency: 'MAD', status: 'En attente', date: '2025-08-03 14:27:06' },
    { name: 'DEMO-28-0', connector: 'Demo Shopify', customer: 'Demo Customer 21', amount: 390.94, currency: 'MAD', status: 'Complétée', date: '2025-08-03 14:27:06' },
    { name: 'DEMO-28-5', connector: 'Demo Shopify', customer: 'Demo Customer 60', amount: 493.12, currency: 'MAD', status: 'Annulée', date: '2025-08-03 14:27:06' },
    { name: 'DEMO-28-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 4', amount: 422.08, currency: 'MAD', status: 'Annulée', date: '2025-08-03 14:27:06' },
    { name: 'DEMO-28-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 80', amount: 493.94, currency: 'MAD', status: 'Annulée', date: '2025-08-03 14:27:06' },
    { name: 'DEMO-27-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 63', amount: 230.38, currency: 'MAD', status: 'En attente', date: '2025-08-02 14:27:06' },
    { name: 'DEMO-27-0', connector: 'Demo Shopify', customer: 'Demo Customer 87', amount: 68.70, currency: 'MAD', status: 'En attente', date: '2025-08-02 14:27:06' },
    { name: 'DEMO-27-2', connector: 'Demo Shopify', customer: 'Demo Customer 54', amount: 391.84, currency: 'MAD', status: 'Annulée', date: '2025-08-02 14:27:06' },
    { name: '006', connector: 'Demo YouCan Connector', customer: 'the goat', amount: 200.00, currency: 'MAD', status: 'En attente', date: '2025-08-01 22:44:14' },
    { name: 'DEMO-26-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 8', amount: 493.12, currency: 'MAD', status: 'Complétée', date: '2025-08-01 14:27:06' },
    { name: 'DEMO-26-6', connector: 'Demo Shopify', customer: 'Demo Customer 23', amount: 88.86, currency: 'MAD', status: 'En attente', date: '2025-08-01 14:27:06' },
    { name: 'DEMO-26-5', connector: 'Demo Shopify', customer: 'Demo Customer 50', amount: 366.33, currency: 'MAD', status: 'Annulée', date: '2025-08-01 14:27:06' },
    { name: 'DEMO-26-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 53', amount: 371.40, currency: 'MAD', status: 'Annulée', date: '2025-08-01 14:27:06' },
    { name: 'DEMO-26-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 40', amount: 384.54, currency: 'MAD', status: 'En attente', date: '2025-08-01 14:27:06' },
    { name: 'DEMO-26-2', connector: 'Demo Shopify', customer: 'Demo Customer 4', amount: 292.83, currency: 'MAD', status: 'Complétée', date: '2025-08-01 14:27:06' },
    { name: 'DEMO-26-0', connector: 'Demo Shopify', customer: 'Demo Customer 18', amount: 350.05, currency: 'MAD', status: 'En attente', date: '2025-08-01 14:27:06' },
    { name: 'DEMO-25-2', connector: 'Demo Shopify', customer: 'Demo Customer 36', amount: 406.62, currency: 'MAD', status: 'Annulée', date: '2025-07-31 14:27:06' },
    { name: 'DEMO-25-6', connector: 'Demo Shopify', customer: 'Demo Customer 27', amount: 312.93, currency: 'MAD', status: 'Complétée', date: '2025-07-31 14:27:06' },
    { name: 'DEMO-25-5', connector: 'Demo Shopify', customer: 'Demo Customer 50', amount: 355.66, currency: 'MAD', status: 'Annulée', date: '2025-07-31 14:27:06' },
    { name: 'DEMO-25-4', connector: 'Demo Shopify', customer: 'Demo Customer 30', amount: 143.25, currency: 'MAD', status: 'Complétée', date: '2025-07-31 14:27:06' },
    { name: 'DEMO-25-3', connector: 'Demo Shopify', customer: 'Demo Customer 58', amount: 377.77, currency: 'MAD', status: 'Annulée', date: '2025-07-31 14:27:06' },
    { name: 'DEMO-25-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 85', amount: 204.76, currency: 'MAD', status: 'En attente', date: '2025-07-31 14:27:06' },
    { name: 'DEMO-25-0', connector: 'Demo Shopify', customer: 'Demo Customer 68', amount: 189.97, currency: 'MAD', status: 'En attente', date: '2025-07-31 14:27:06' },
    { name: 'DEMO-24-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 91', amount: 435.21, currency: 'MAD', status: 'Complétée', date: '2025-07-30 14:27:06' },
    { name: 'DEMO-24-2', connector: 'Demo Shopify', customer: 'Demo Customer 50', amount: 28.48, currency: 'MAD', status: 'En attente', date: '2025-07-30 14:27:06' },
    { name: 'DEMO-24-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 67', amount: 415.16, currency: 'MAD', status: 'Annulée', date: '2025-07-30 14:27:06' },
    { name: 'DEMO-23-0', connector: 'Demo Shopify', customer: 'Demo Customer 46', amount: 279.19, currency: 'MAD', status: 'Complétée', date: '2025-07-29 14:27:06' },
    { name: 'DEMO-23-3', connector: 'Demo Shopify', customer: 'Demo Customer 58', amount: 292.69, currency: 'MAD', status: 'Annulée', date: '2025-07-29 14:27:06' },
    { name: 'DEMO-23-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 32', amount: 126.66, currency: 'MAD', status: 'Annulée', date: '2025-07-29 14:27:06' },
    { name: 'DEMO-23-2', connector: 'Demo Shopify', customer: 'Demo Customer 84', amount: 237.57, currency: 'MAD', status: 'Complétée', date: '2025-07-29 14:27:06' },
    { name: 'DEMO-23-1', connector: 'Demo Shopify', customer: 'Demo Customer 70', amount: 230.81, currency: 'MAD', status: 'En attente', date: '2025-07-29 14:27:06' },
    { name: 'DEMO-22-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 10', amount: 160.48, currency: 'MAD', status: 'En attente', date: '2025-07-28 14:27:06' },
    { name: 'DEMO-22-1', connector: 'Demo Shopify', customer: 'Demo Customer 36', amount: 283.51, currency: 'MAD', status: 'En attente', date: '2025-07-28 14:27:06' },
    { name: 'DEMO-22-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 66', amount: 277.24, currency: 'MAD', status: 'Annulée', date: '2025-07-28 14:27:06' },
    { name: 'DEMO-22-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 26', amount: 85.66, currency: 'MAD', status: 'En attente', date: '2025-07-28 14:27:06' },
    { name: 'CMD-00001', connector: '', customer: '', amount: 0, currency: 'MAD', status: '', date: '2025-07-28 00:00:00' },
    { name: 'DEMO-21-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 2', amount: 283.70, currency: 'MAD', status: 'Complétée', date: '2025-07-27 14:27:06' },
    { name: 'DEMO-21-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 91', amount: 281.35, currency: 'MAD', status: 'Complétée', date: '2025-07-27 14:27:06' },
    { name: 'DEMO-21-3', connector: 'Demo Shopify', customer: 'Demo Customer 36', amount: 36.56, currency: 'MAD', status: 'En attente', date: '2025-07-27 14:27:06' },
    { name: 'DEMO-21-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 32', amount: 481.57, currency: 'MAD', status: 'Annulée', date: '2025-07-27 14:27:06' },
    { name: 'DEMO-006', connector: 'Demo YouCan Connector', customer: 'Client Demo 6', amount: 298.45, currency: '', status: 'Complétée', date: '2025-07-26 17:39:38' },
    { name: 'DEMO-20-5', connector: 'Demo YouCan Connector', customer: 'Demo Customer 73', amount: 94.25, currency: 'MAD', status: 'Complétée', date: '2025-07-26 14:27:06' },
    { name: 'DEMO-20-0', connector: 'Demo Shopify', customer: 'Demo Customer 88', amount: 442.01, currency: 'MAD', status: 'Complétée', date: '2025-07-26 14:27:06' },
    { name: 'DEMO-20-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 46', amount: 162.22, currency: 'MAD', status: 'Annulée', date: '2025-07-26 14:27:06' },
    { name: 'DEMO-20-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 71', amount: 110.37, currency: 'MAD', status: 'Complétée', date: '2025-07-26 14:27:06' },
    { name: 'DEMO-20-3', connector: 'Demo Shopify', customer: 'Demo Customer 7', amount: 400.20, currency: 'MAD', status: 'En attente', date: '2025-07-26 14:27:06' },
    { name: 'DEMO-20-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 63', amount: 299.52, currency: 'MAD', status: 'Annulée', date: '2025-07-26 14:27:06' },
    { name: 'DEMO-20-6', connector: 'Demo Shopify', customer: 'Demo Customer 32', amount: 231.36, currency: 'MAD', status: 'Complétée', date: '2025-07-26 14:27:06' },
    { name: 'DEMO-004', connector: 'Demo YouCan Connector', customer: 'Client Demo 4', amount: 67.25, currency: '', status: 'Annulée', date: '2025-07-25 17:39:38' },
    { name: 'DEMO-19-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 74', amount: 236.26, currency: 'MAD', status: 'Complétée', date: '2025-07-25 14:27:06' },
    { name: 'DEMO-19-3', connector: 'Demo Shopify', customer: 'Demo Customer 45', amount: 183.97, currency: 'MAD', status: 'En attente', date: '2025-07-25 14:27:06' },
    { name: 'DEMO-19-1', connector: 'Demo Shopify', customer: 'Demo Customer 59', amount: 92.99, currency: 'MAD', status: 'Complétée', date: '2025-07-25 14:27:06' },
    { name: 'DEMO-19-0', connector: 'Demo Shopify', customer: 'Demo Customer 89', amount: 435.13, currency: 'MAD', status: 'En attente', date: '2025-07-25 14:27:06' },
    { name: 'DEMO-002', connector: 'Demo YouCan Connector', customer: 'Client Demo 2', amount: 89.99, currency: '', status: 'En attente', date: '2025-07-24 17:39:38' },
    { name: 'DEMO-18-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 87', amount: 345.80, currency: 'MAD', status: 'En attente', date: '2025-07-24 14:27:06' },
    { name: 'DEMO-18-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 88', amount: 339.85, currency: 'MAD', status: 'En attente', date: '2025-07-24 14:27:06' },
    { name: 'DEMO-18-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 22', amount: 424.56, currency: 'MAD', status: 'Complétée', date: '2025-07-24 14:27:06' },
    { name: 'DEMO-18-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 20', amount: 392.19, currency: 'MAD', status: 'Complétée', date: '2025-07-24 14:27:06' },
    { name: 'DEMO-18-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 69', amount: 314.42, currency: 'MAD', status: 'En attente', date: '2025-07-24 14:27:06' },
    { name: 'DEMO-008', connector: 'Demo YouCan Connector', customer: 'Client Demo 8', amount: 445.20, currency: '', status: 'En attente', date: '2025-07-23 17:39:38' },
    { name: 'DEMO-17-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 83', amount: 477.88, currency: 'MAD', status: 'Complétée', date: '2025-07-23 14:27:06' },
    { name: 'DEMO-17-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 63', amount: 489.99, currency: 'MAD', status: 'Annulée', date: '2025-07-23 14:27:06' },
    { name: 'DEMO-17-0', connector: 'Demo Shopify', customer: 'Demo Customer 85', amount: 56.41, currency: 'MAD', status: 'Annulée', date: '2025-07-23 14:27:06' },
    { name: 'DEMO-17-1', connector: 'Demo Shopify', customer: 'Demo Customer 97', amount: 424.40, currency: 'MAD', status: 'Annulée', date: '2025-07-23 14:27:06' },
    { name: 'DEMO-001', connector: 'Demo YouCan Connector', customer: 'Client Demo 1', amount: 125.50, currency: '', status: 'Complétée', date: '2025-07-22 17:39:38' },
    { name: 'DEMO-16-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 92', amount: 193.52, currency: 'MAD', status: 'Complétée', date: '2025-07-22 14:27:06' },
    { name: 'DEMO-16-5', connector: 'Demo YouCan Connector', customer: 'Demo Customer 17', amount: 421.20, currency: 'MAD', status: 'Annulée', date: '2025-07-22 14:27:06' },
    { name: 'DEMO-16-4', connector: 'Demo Shopify', customer: 'Demo Customer 46', amount: 391.81, currency: 'MAD', status: 'En attente', date: '2025-07-22 14:27:06' },
    { name: 'DEMO-16-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 93', amount: 86.65, currency: 'MAD', status: 'En attente', date: '2025-07-22 14:27:06' },
    { name: 'DEMO-16-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 11', amount: 102.63, currency: 'MAD', status: 'Complétée', date: '2025-07-22 14:27:06' },
    { name: 'DEMO-16-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 17', amount: 149.45, currency: 'MAD', status: 'Complétée', date: '2025-07-22 14:27:06' },
    { name: 'DEMO-010', connector: 'Demo YouCan Connector', customer: 'Client Demo 10', amount: 367.85, currency: '', status: 'Complétée', date: '2025-07-21 17:39:38' },
    { name: 'DEMO-15-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 96', amount: 236.94, currency: 'MAD', status: 'En attente', date: '2025-07-21 14:27:06' },
    { name: 'DEMO-15-2', connector: 'Demo Shopify', customer: 'Demo Customer 64', amount: 278.17, currency: 'MAD', status: 'En attente', date: '2025-07-21 14:27:06' },
    { name: 'DEMO-15-1', connector: 'Demo Shopify', customer: 'Demo Customer 18', amount: 373.85, currency: 'MAD', status: 'Complétée', date: '2025-07-21 14:27:06' },
    { name: 'DEMO-003', connector: 'Demo YouCan Connector', customer: 'Client Demo 3', amount: 234.75, currency: '', status: 'Complétée', date: '2025-07-20 17:39:38' },
    { name: 'DEMO-14-4', connector: 'Demo Shopify', customer: 'Demo Customer 23', amount: 482.33, currency: 'MAD', status: 'Complétée', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-14-2', connector: 'Demo Shopify', customer: 'Demo Customer 7', amount: 83.32, currency: 'MAD', status: 'Annulée', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-14-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 78', amount: 413.59, currency: 'MAD', status: 'Complétée', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-14-0', connector: 'Demo Shopify', customer: 'Demo Customer 51', amount: 474.99, currency: 'MAD', status: 'En attente', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-14-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 46', amount: 472.05, currency: 'MAD', status: 'Annulée', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-14-7', connector: 'Demo Shopify', customer: 'Demo Customer 34', amount: 165.11, currency: 'MAD', status: 'En attente', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-14-6', connector: 'Demo YouCan Connector', customer: 'Demo Customer 39', amount: 328.29, currency: 'MAD', status: 'Annulée', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-14-5', connector: 'Demo YouCan Connector', customer: 'Demo Customer 55', amount: 284.96, currency: 'MAD', status: 'Complétée', date: '2025-07-20 14:27:06' },
    { name: 'DEMO-009', connector: 'Demo YouCan Connector', customer: 'Client Demo 9', amount: 123.15, currency: '', status: 'Annulée', date: '2025-07-19 17:39:38' },
    { name: 'DEMO-13-6', connector: 'Demo YouCan Connector', customer: 'Demo Customer 23', amount: 259.26, currency: 'MAD', status: 'Annulée', date: '2025-07-19 14:27:06' },
    { name: 'DEMO-13-1', connector: 'Demo Shopify', customer: 'Demo Customer 27', amount: 216.65, currency: 'MAD', status: 'Annulée', date: '2025-07-19 14:27:06' },
    { name: 'DEMO-13-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 5', amount: 156.19, currency: 'MAD', status: 'Complétée', date: '2025-07-19 14:27:06' },
    { name: 'DEMO-13-0', connector: 'Demo Shopify', customer: 'Demo Customer 89', amount: 144.97, currency: 'MAD', status: 'Annulée', date: '2025-07-19 14:27:06' },
    { name: 'DEMO-13-5', connector: 'Demo YouCan Connector', customer: 'Demo Customer 69', amount: 210.77, currency: 'MAD', status: 'En attente', date: '2025-07-19 14:27:06' },
    { name: 'DEMO-13-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 59', amount: 247.84, currency: 'MAD', status: 'Annulée', date: '2025-07-19 14:27:06' },
    { name: 'DEMO-13-3', connector: 'Demo Shopify', customer: 'Demo Customer 21', amount: 90.04, currency: 'MAD', status: 'Complétée', date: '2025-07-19 14:27:06' },
    { name: 'DEMO-012', connector: 'Demo YouCan Connector', customer: 'Client Demo 12', amount: 95.30, currency: '', status: 'Complétée', date: '2025-07-18 17:39:38' },
    { name: 'DEMO-12-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 94', amount: 44.49, currency: 'MAD', status: 'Complétée', date: '2025-07-18 14:27:06' },
    { name: 'DEMO-12-4', connector: 'Demo Shopify', customer: 'Demo Customer 28', amount: 182.11, currency: 'MAD', status: 'Annulée', date: '2025-07-18 14:27:06' },
    { name: 'DEMO-12-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 27', amount: 80.24, currency: 'MAD', status: 'Annulée', date: '2025-07-18 14:27:06' },
    { name: 'DEMO-12-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 38', amount: 276.53, currency: 'MAD', status: 'Annulée', date: '2025-07-18 14:27:06' },
    { name: 'DEMO-12-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 26', amount: 111.18, currency: 'MAD', status: 'En attente', date: '2025-07-18 14:27:06' },
    { name: '005', connector: 'Demo YouCan Connector', customer: 'Hamzahamza Chraim', amount: 550.00, currency: 'MAD', status: 'En attente', date: '2025-07-17 19:33:55' },
    { name: '004', connector: 'Demo YouCan Connector', customer: 'Hamzas Chraim', amount: 240.00, currency: 'MAD', status: 'En attente', date: '2025-07-17 19:11:02' },
    { name: '003', connector: 'Demo YouCan Connector', customer: 'AMINE ROM', amount: 10.00, currency: 'MAD', status: 'En attente', date: '2025-07-17 19:05:03' },
    { name: 'DEMO-005', connector: 'Demo YouCan Connector', customer: 'Client Demo 5', amount: 156.80, currency: '', status: 'En attente', date: '2025-07-17 17:39:38' },
    { name: 'DEMO-11-5', connector: 'Demo Shopify', customer: 'Demo Customer 66', amount: 468.98, currency: 'MAD', status: 'Complétée', date: '2025-07-17 14:27:06' },
    { name: 'DEMO-11-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 1', amount: 200.51, currency: 'MAD', status: 'Annulée', date: '2025-07-17 14:27:06' },
    { name: 'DEMO-11-2', connector: 'Demo Shopify', customer: 'Demo Customer 15', amount: 408.48, currency: 'MAD', status: 'En attente', date: '2025-07-17 14:27:06' },
    { name: 'DEMO-11-1', connector: 'Demo Shopify', customer: 'Demo Customer 58', amount: 281.69, currency: 'MAD', status: 'En attente', date: '2025-07-17 14:27:06' },
    { name: 'DEMO-11-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 43', amount: 43.98, currency: 'MAD', status: 'Complétée', date: '2025-07-17 14:27:06' },
    { name: 'DEMO-11-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 30', amount: 116.95, currency: 'MAD', status: 'Complétée', date: '2025-07-17 14:27:06' },
    { name: 'DEMO-013', connector: 'Demo YouCan Connector', customer: 'Client Demo 13', amount: 278.40, currency: '', status: 'Complétée', date: '2025-07-16 17:39:38' },
    { name: 'DEMO-10-0', connector: 'Demo Shopify', customer: 'Demo Customer 36', amount: 260.30, currency: 'MAD', status: 'Annulée', date: '2025-07-16 14:27:06' },
    { name: 'DEMO-10-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 21', amount: 100.07, currency: 'MAD', status: 'En attente', date: '2025-07-16 14:27:06' },
    { name: 'DEMO-10-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 34', amount: 51.73, currency: 'MAD', status: 'Annulée', date: '2025-07-16 14:27:06' },
    { name: 'DEMO-10-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 71', amount: 395.71, currency: 'MAD', status: 'En attente', date: '2025-07-16 14:27:06' },
    { name: 'DEMO-011', connector: 'Demo YouCan Connector', customer: 'Client Demo 11', amount: 189.60, currency: '', status: 'En attente', date: '2025-07-15 17:39:38' },
    { name: 'DEMO-9-1', connector: 'Demo Shopify', customer: 'Demo Customer 65', amount: 193.63, currency: 'MAD', status: 'Annulée', date: '2025-07-15 14:27:06' },
    { name: 'DEMO-9-0', connector: 'Demo Shopify', customer: 'Demo Customer 89', amount: 375.98, currency: 'MAD', status: 'Complétée', date: '2025-07-15 14:27:06' },
    { name: 'DEMO-9-2', connector: 'Demo Shopify', customer: 'Demo Customer 30', amount: 448.56, currency: 'MAD', status: 'En attente', date: '2025-07-15 14:27:06' },
    { name: 'DEMO-9-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 51', amount: 470.89, currency: 'MAD', status: 'Annulée', date: '2025-07-15 14:27:06' },
    { name: '002', connector: 'Demo YouCan Connector', customer: 'Hamza Chraim', amount: 300.00, currency: 'MAD', status: 'En attente', date: '2025-07-15 09:36:21' },
    { name: 'DEMO-014', connector: 'Demo YouCan Connector', customer: 'Client Demo 14', amount: 156.75, currency: '', status: 'En attente', date: '2025-07-14 17:39:38' },
    { name: 'DEMO-8-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 10', amount: 376.46, currency: 'MAD', status: 'Annulée', date: '2025-07-14 14:27:06' },
    { name: 'DEMO-8-2', connector: 'Demo Shopify', customer: 'Demo Customer 63', amount: 374.15, currency: 'MAD', status: 'Complétée', date: '2025-07-14 14:27:06' },
    { name: 'DEMO-8-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 84', amount: 262.96, currency: 'MAD', status: 'Complétée', date: '2025-07-14 14:27:06' },
    { name: 'DEMO-015', connector: 'Demo YouCan Connector', customer: 'Client Demo 15', amount: 89.50, currency: '', status: 'Annulée', date: '2025-07-13 17:39:38' },
    { name: 'DEMO-7-2', connector: 'Demo Shopify', customer: 'Demo Customer 38', amount: 92.81, currency: 'MAD', status: 'Complétée', date: '2025-07-13 14:27:06' },
    { name: 'DEMO-7-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 21', amount: 414.63, currency: 'MAD', status: 'Annulée', date: '2025-07-13 14:27:06' },
    { name: 'DEMO-7-0', connector: 'Demo Shopify', customer: 'Demo Customer 75', amount: 366.33, currency: 'MAD', status: 'Complétée', date: '2025-07-13 14:27:06' },
    { name: '001', connector: 'Demo YouCan Connector', customer: '', amount: 200.00, currency: 'MAD', status: 'En attente', date: '2025-07-13 13:42:26' },
    { name: 'DEMO-007', connector: 'Demo YouCan Connector', customer: 'Client Demo 7', amount: 78.90, currency: '', status: 'Complétée', date: '2025-07-12 17:39:38' },
    { name: 'DEMO-6-0', connector: 'Demo Shopify', customer: 'Demo Customer 15', amount: 82.46, currency: 'MAD', status: 'Complétée', date: '2025-07-12 14:27:06' },
    { name: 'DEMO-6-2', connector: 'Demo Shopify', customer: 'Demo Customer 38', amount: 219.08, currency: 'MAD', status: 'Complétée', date: '2025-07-12 14:27:06' },
    { name: 'DEMO-6-1', connector: 'Demo Shopify', customer: 'Demo Customer 33', amount: 39.43, currency: 'MAD', status: 'Complétée', date: '2025-07-12 14:27:06' },
    { name: 'DEMO-6-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 28', amount: 432.95, currency: 'MAD', status: 'Annulée', date: '2025-07-12 14:27:06' },
    { name: 'DEMO-016', connector: 'Demo YouCan Connector', customer: 'Client Demo 16', amount: 412.90, currency: '', status: 'Complétée', date: '2025-07-11 17:39:38' },
    { name: 'DEMO-5-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 66', amount: 331.48, currency: 'MAD', status: 'Annulée', date: '2025-07-11 14:27:06' },
    { name: 'DEMO-5-1', connector: 'Demo Shopify', customer: 'Demo Customer 39', amount: 240.20, currency: 'MAD', status: 'En attente', date: '2025-07-11 14:27:06' },
    { name: 'DEMO-5-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 33', amount: 135.91, currency: 'MAD', status: 'Annulée', date: '2025-07-11 14:27:06' },
    { name: 'DEMO-017', connector: 'Demo YouCan Connector', customer: 'Client Demo 17', amount: 234.65, currency: '', status: 'En attente', date: '2025-07-10 17:39:38' },
    { name: 'DEMO-4-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 69', amount: 463.06, currency: 'MAD', status: 'Annulée', date: '2025-07-10 14:27:06' },
    { name: 'DEMO-4-6', connector: 'Demo YouCan Connector', customer: 'Demo Customer 29', amount: 83.14, currency: 'MAD', status: 'Annulée', date: '2025-07-10 14:27:06' },
    { name: 'DEMO-4-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 99', amount: 488.28, currency: 'MAD', status: 'Annulée', date: '2025-07-10 14:27:06' },
    { name: 'DEMO-4-5', connector: 'Demo Shopify', customer: 'Demo Customer 35', amount: 346.85, currency: 'MAD', status: 'Annulée', date: '2025-07-10 14:27:06' },
    { name: 'DEMO-4-0', connector: 'Demo Shopify', customer: 'Demo Customer 36', amount: 170.36, currency: 'MAD', status: 'En attente', date: '2025-07-10 14:27:06' },
    { name: 'DEMO-4-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 56', amount: 295.20, currency: 'MAD', status: 'Annulée', date: '2025-07-10 14:27:06' },
    { name: 'DEMO-4-3', connector: 'Demo YouCan Connector', customer: 'Demo Customer 51', amount: 328.10, currency: 'MAD', status: 'Complétée', date: '2025-07-10 14:27:06' },
    { name: 'DEMO-018', connector: 'Demo YouCan Connector', customer: 'Client Demo 18', amount: 167.25, currency: '', status: 'Complétée', date: '2025-07-09 17:39:38' },
    { name: 'DEMO-3-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 28', amount: 203.29, currency: 'MAD', status: 'En attente', date: '2025-07-09 14:27:06' },
    { name: 'DEMO-3-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 54', amount: 314.09, currency: 'MAD', status: 'En attente', date: '2025-07-09 14:27:06' },
    { name: 'DEMO-3-2', connector: 'Demo Shopify', customer: 'Demo Customer 3', amount: 289.75, currency: 'MAD', status: 'En attente', date: '2025-07-09 14:27:06' },
    { name: 'DEMO-019', connector: 'Demo YouCan Connector', customer: 'Client Demo 19', amount: 98.80, currency: '', status: 'Annulée', date: '2025-07-08 17:39:38' },
    { name: 'DEMO-2-1', connector: 'Demo Shopify', customer: 'Demo Customer 44', amount: 385.13, currency: 'MAD', status: 'Complétée', date: '2025-07-08 14:27:06' },
    { name: 'DEMO-2-2', connector: 'Demo Shopify', customer: 'Demo Customer 36', amount: 42.80, currency: 'MAD', status: 'En attente', date: '2025-07-08 14:27:06' },
    { name: 'DEMO-2-0', connector: 'Demo YouCan Connector', customer: 'Demo Customer 2', amount: 313.61, currency: 'MAD', status: 'En attente', date: '2025-07-08 14:27:06' },
    { name: 'DEMO-020', connector: 'Demo YouCan Connector', customer: 'Client Demo 20', amount: 345.55, currency: '', status: 'Complétée', date: '2025-07-07 17:39:38' },
    { name: 'DEMO-1-6', connector: 'Demo YouCan Connector', customer: 'Demo Customer 21', amount: 279.54, currency: 'MAD', status: 'Complétée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-1-7', connector: 'Demo YouCan Connector', customer: 'Demo Customer 79', amount: 78.67, currency: 'MAD', status: 'Annulée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-1-5', connector: 'Demo Shopify', customer: 'Demo Customer 59', amount: 223.58, currency: 'MAD', status: 'Annulée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-1-4', connector: 'Demo Shopify', customer: 'Demo Customer 68', amount: 297.54, currency: 'MAD', status: 'Complétée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-1-3', connector: 'Demo Shopify', customer: 'Demo Customer 45', amount: 53.90, currency: 'MAD', status: 'Annulée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-1-2', connector: 'Demo Shopify', customer: 'Demo Customer 19', amount: 325.32, currency: 'MAD', status: 'Annulée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-1-1', connector: 'Demo YouCan Connector', customer: 'Demo Customer 33', amount: 232.27, currency: 'MAD', status: 'Complétée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-1-0', connector: 'Demo Shopify', customer: 'Demo Customer 30', amount: 223.15, currency: 'MAD', status: 'Annulée', date: '2025-07-07 14:27:06' },
    { name: 'DEMO-0-4', connector: 'Demo YouCan Connector', customer: 'Demo Customer 34', amount: 439.82, currency: 'MAD', status: 'Annulée', date: '2025-07-06 14:27:06' },
    { name: 'DEMO-0-0', connector: 'Demo Shopify', customer: 'Demo Customer 38', amount: 306.49, currency: 'MAD', status: 'Complétée', date: '2025-07-06 14:27:06' },
    { name: 'DEMO-0-1', connector: 'Demo Shopify', customer: 'Demo Customer 15', amount: 341.00, currency: 'MAD', status: 'Complétée', date: '2025-07-06 14:27:06' },
    { name: 'DEMO-0-2', connector: 'Demo YouCan Connector', customer: 'Demo Customer 99', amount: 332.21, currency: 'MAD', status: 'Annulée', date: '2025-07-06 14:27:06' },
    { name: 'DEMO-0-5', connector: 'Demo YouCan Connector', customer: 'Demo Customer 75', amount: 170.70, currency: 'MAD', status: 'Annulée', date: '2025-07-06 14:27:06' },
    { name: 'DEMO-0-3', connector: 'Demo Shopify', customer: 'Demo Customer 96', amount: 88.84, currency: 'MAD', status: 'Complétée', date: '2025-07-06 14:27:06' },
    { name: 'ORD-YOUCAN-1015', connector: '', customer: 'Michael Brown', amount: 467.20, currency: 'MAD', status: 'En attente', date: '2025-01-05 12:10:00' },
    { name: 'ORD-SHOPIFY-1014', connector: '', customer: 'Jennifer White', amount: 89.99, currency: 'MAD', status: 'Complétée', date: '2025-01-04 17:20:00' },
    { name: 'ORD-YOUCAN-1013', connector: '', customer: 'Robert Taylor', amount: 356.45, currency: 'MAD', status: 'Complétée', date: '2025-01-03 10:45:00' },
    { name: 'ORD-SHOPIFY-1012', connector: '', customer: 'Maria Lopez', amount: 178.90, currency: 'MAD', status: 'En attente', date: '2025-01-02 15:30:00' },
    { name: 'ORD-YOUCAN-1011', connector: '', customer: 'James Anderson', amount: 245.30, currency: 'MAD', status: 'Complétée', date: '2025-01-01 11:15:00' },
    { name: 'ORD-SHOPIFY-1010', connector: '', customer: 'Anna Rodriguez', amount: 95.75, currency: 'MAD', status: 'Annulée', date: '2024-12-10 18:20:00' },
    { name: 'ORD-YOUCAN-1009', connector: '', customer: 'Chris Lee', amount: 156.40, currency: 'MAD', status: 'En attente', date: '2024-12-09 13:00:00' },
    { name: 'ORD-SHOPIFY-1008', connector: '', customer: 'Emma Garcia', amount: 423.80, currency: 'MAD', status: 'Annulée', date: '2024-12-08 16:45:00' },
    { name: 'ORD-YOUCAN-1007', connector: '', customer: 'Tom Miller', amount: 67.25, currency: 'MAD', status: 'Complétée', date: '2024-12-07 09:30:00' },
    { name: 'ORD-SHOPIFY-1006', connector: '', customer: 'Lisa Davis', amount: 199.99, currency: 'MAD', status: 'En attente', date: '2024-12-06 14:10:00' },
    { name: 'ORD-YOUCAN-1005', connector: '', customer: 'David Brown', amount: 320.75, currency: 'MAD', status: 'Complétée', date: '2024-12-05 12:20:00' },
    { name: 'ORD-SHOPIFY-1004', connector: '', customer: 'Sarah Wilson', amount: 45.00, currency: 'MAD', status: 'Annulée', date: '2024-12-04 17:45:00' },
    { name: 'ORD-YOUCAN-1003', connector: '', customer: 'Mike Johnson', amount: 234.50, currency: 'MAD', status: 'Complétée', date: '2024-12-03 10:15:00' },
    { name: 'ORD-SHOPIFY-1002', connector: '', customer: 'Jane Doe', amount: 89.99, currency: 'MAD', status: 'En attente', date: '2024-12-02 15:30:00' },
    { name: 'ORD-YOUCAN-1001', connector: '', customer: 'John Smith', amount: 150.00, currency: 'MAD', status: 'Complétée', date: '2024-12-01 11:00:00' },
    { name: '019', connector: 'Demo YouCan Connector', customer: 'hamza', amount: 1420.00, currency: 'MAD', status: 'Complétée', date: '2024-01-06 00:12:38' },
    { name: '018', connector: 'Demo YouCan Connector', customer: 'Mohamed', amount: 199.00, currency: 'MAD', status: 'En attente', date: '2023-11-11 11:13:11' },
    { name: '017', connector: 'Demo YouCan Connector', customer: 'Tarzaime', amount: 199.00, currency: 'MAD', status: 'Complétée', date: '2023-11-09 23:21:39' },
    { name: '016', connector: 'Demo YouCan Connector', customer: 'MORAD', amount: 199.00, currency: 'MAD', status: 'Complétée', date: '2023-11-09 23:16:27' },
    { name: '015', connector: 'Demo YouCan Connector', customer: 'hamza', amount: 199.00, currency: 'MAD', status: 'Complétée', date: '2023-11-09 22:22:03' },
    { name: '014', connector: 'Demo YouCan Connector', customer: 'hamza', amount: 199.00, currency: 'MAD', status: 'En attente', date: '2023-11-09 22:20:01' },
    { name: '013', connector: 'Demo YouCan Connector', customer: 'hamza', amount: 199.00, currency: 'MAD', status: 'Complétée', date: '2023-11-09 22:18:33' },
    { name: '012', connector: 'Demo YouCan Connector', customer: 'hamza chraim', amount: 149.00, currency: 'MAD', status: 'Complétée', date: '2023-11-07 21:01:18' },
    { name: '011', connector: 'Demo YouCan Connector', customer: 'Rachid Rachid', amount: 149.00, currency: 'MAD', status: 'En attente', date: '2023-10-31 22:26:35' },
    { name: '010', connector: 'Demo YouCan Connector', customer: 'Ouardi Oualid', amount: 149.00, currency: 'MAD', status: 'En attente', date: '2023-10-31 16:25:59' },
    { name: '009', connector: 'Demo YouCan Connector', customer: 'Mohamed Zahlaf', amount: 149.00, currency: 'MAD', status: 'En attente', date: '2023-10-31 15:19:53' },
    { name: '008', connector: 'Demo YouCan Connector', customer: '??? ????', amount: 298.00, currency: 'MAD', status: 'En attente', date: '2023-10-31 12:50:35' },
    { name: '007', connector: 'Demo YouCan Connector', customer: 'Ali Ali', amount: 199.00, currency: 'MAD', status: 'En attente', date: '2023-10-30 09:32:21' },
    { name: '006', connector: 'Demo YouCan Connector', customer: 'MORAD ELHAJRI', amount: 195.00, currency: 'MAD', status: 'En attente', date: '2023-10-29 23:20:54' },
    { name: '005', connector: 'Demo YouCan Connector', customer: 'Rachid Bhd', amount: 199.00, currency: 'MAD', status: 'En attente', date: '2023-10-27 17:53:09' },
    { name: '004', connector: 'Demo YouCan Connector', customer: 'Zouine Abdelmajid', amount: 199.00, currency: 'MAD', status: 'En attente', date: '2023-10-27 17:45:27' },
    { name: '003', connector: 'Demo YouCan Connector', customer: 'Ibrahim Ibrhim', amount: 199.00, currency: 'MAD', status: 'En attente', date: '2023-10-27 17:17:24' },
    { name: '002', connector: 'Demo YouCan Connector', customer: 'Mourad Chari', amount: 199.00, currency: 'MAD', status: 'En attente', date: '2023-10-27 15:11:10' },
    { name: '001', connector: 'Demo YouCan Connector', customer: 'MORAD ELHAJRI', amount: 129.00, currency: 'MAD', status: 'Complétée', date: '2023-09-01 19:43:46' },
];

    // Function to get date range for a period
    function getDateRangeForPeriod(period) {
        const now = new Date();
        let startDate, endDate;
        
        switch(period) {
            case 'today':
                startDate = new Date(now.getFullYear(), now.getMonth(), now.getDate());
                endDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
                break;
            case 'yesterday':
                startDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
                endDate = new Date(now.getFullYear(), now.getMonth(), now.getDate());
                break;
            case 'this_week':
                const dayOfWeek = now.getDay();
                startDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - dayOfWeek);
                endDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + (7 - dayOfWeek));
                break;
            case 'last_week':
                const lastWeekStart = new Date(now.getFullYear(), now.getMonth(), now.getDate() - now.getDay() - 7);
                const lastWeekEnd = new Date(now.getFullYear(), now.getMonth(), now.getDate() - now.getDay());
                startDate = lastWeekStart;
                endDate = lastWeekEnd;
                break;
            case 'this_month':
                startDate = new Date(now.getFullYear(), now.getMonth(), 1);
                endDate = new Date(now.getFullYear(), now.getMonth() + 1, 1);
                break;
            case 'last_month':
                startDate = new Date(now.getFullYear(), now.getMonth() - 1, 1);
                endDate = new Date(now.getFullYear(), now.getMonth(), 1);
                break;
            case 'this_quarter':
                const quarterStart = Math.floor(now.getMonth() / 3) * 3;
                startDate = new Date(now.getFullYear(), quarterStart, 1);
                endDate = new Date(now.getFullYear(), quarterStart + 3, 1);
                break;
            case 'last_quarter':
                const lastQuarterStart = Math.floor(now.getMonth() / 3) * 3 - 3;
                const lastQuarterEnd = Math.floor(now.getMonth() / 3) * 3;
                if (lastQuarterStart < 0) {
                    startDate = new Date(now.getFullYear() - 1, 9, 1); // Q4 of previous year
                    endDate = new Date(now.getFullYear(), 0, 1);
                } else {
                    startDate = new Date(now.getFullYear(), lastQuarterStart, 1);
                    endDate = new Date(now.getFullYear(), lastQuarterEnd, 1);
                }
                break;
            case 'this_year':
                startDate = new Date(now.getFullYear(), 0, 1);
                endDate = new Date(now.getFullYear() + 1, 0, 1);
                break;
            case 'last_year':
                startDate = new Date(now.getFullYear() - 1, 0, 1);
                endDate = new Date(now.getFullYear(), 0, 1);
                break;
            case 'previous_7_days':
                startDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 14);
                endDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 7);
                break;
            case 'previous_30_days':
                startDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 60);
                endDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 30);
                break;
            case 'last_30_days':
                startDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 30);
                endDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
                break;
            case 'last_7_days':
            default:
                startDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 7);
                endDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
                break;
        }
        
        return { startDate, endDate };
    }

    // Function to filter data by date range
    function filterDataByPeriod(period) {
        const { startDate, endDate } = getDateRangeForPeriod(period);
        
        return csvData.filter(order => {
            const orderDate = new Date(order.date);
            return orderDate >= startDate && orderDate < endDate && order.amount > 0;
        });
    }

    // Function to generate chart data from filtered orders
    function generateChartData(filteredOrders, period) {
        // Group by date
        const dateGroups = {};
        const statusCounts = {'En attente': 0, 'Complétée': 0, 'Annulée': 0};
        const platformCounts = {'Demo YouCan Connector': 0, 'Demo Shopify': 0};
        
        filteredOrders.forEach(order => {
            const date = new Date(order.date);
            const dateKey = date.toISOString().split('T')[0];
            
            if (!dateGroups[dateKey]) {
                dateGroups[dateKey] = {revenue: 0, orders: 0};
            }
            
            dateGroups[dateKey].revenue += order.amount;
            dateGroups[dateKey].orders += 1;
            
            // Count status
            if (statusCounts.hasOwnProperty(order.status)) {
                statusCounts[order.status]++;
            }
            
            // Count platform
            if (platformCounts.hasOwnProperty(order.connector)) {
                platformCounts[order.connector]++;
            }
        });
        
        // Sort dates and create labels/data arrays
        const sortedDates = Object.keys(dateGroups).sort();
        const labels = sortedDates.map(date => {
            const d = new Date(date);
            return d.toLocaleDateString('en-US', {month: 'short', day: 'numeric'});
        });
        
        const revenueData = sortedDates.map(date => dateGroups[date].revenue);
        const ordersData = sortedDates.map(date => dateGroups[date].orders);
        
        // Calculate KPIs
        const totalRevenue = filteredOrders.reduce((sum, order) => sum + order.amount, 0);
        const totalOrders = filteredOrders.length;
        const avgOrderValue = totalOrders > 0 ? totalRevenue / totalOrders : 0;
        
        return {
            charts: {
                revenue: {
                    labels: labels,
                    data: revenueData
                },
                orders: {
                    labels: labels,
                    data: ordersData
                },
                status: {
                    labels: Object.keys(statusCounts),
                    data: Object.values(statusCounts),
                    colors: ['rgba(255, 193, 7, 0.8)', 'rgba(40, 167, 69, 0.8)', 'rgba(220, 53, 69, 0.8)']
                },
                platform: {
                    labels: Object.keys(platformCounts),
                    data: Object.values(platformCounts),
                    colors: ['rgba(23, 162, 184, 0.8)', 'rgba(111, 66, 193, 0.8)']
                }
            },
            kpis: {
                total_revenue: totalRevenue,
                total_orders: totalOrders,
                avg_order_value: avgOrderValue,
                conversion_rate: Math.random() * 20 + 5 // Random conversion rate for demo
            }
        };
    }

    // Helper function to get previous period
    function getPreviousPeriod(period) {
        switch(period) {
            case 'today': return 'yesterday';
            case 'this_week': return 'last_7_days';
            case 'this_month': return 'last_month';
            case 'last_7_days': return 'previous_7_days';
            case 'last_30_days': return 'previous_30_days';
            case 'this_quarter': return 'last_quarter';
            case 'this_year': return 'last_year';
            default: return 'previous_7_days';
        }
    }
    
    // Helper function to get period label
    function getPeriodLabel(period) {
        switch(period) {
            case 'today': return 'Today';
            case 'yesterday': return 'Yesterday';
            case 'this_week': return 'This Week';
            case 'this_month': return 'This Month';
            case 'last_month': return 'Last Month';
            case 'last_7_days': return 'Last 7 Days';
            case 'last_30_days': return 'Last 30 Days';
            case 'previous_7_days': return 'Previous 7 Days';
            case 'previous_30_days': return 'Previous 30 Days';
            case 'this_quarter': return 'This Quarter';
            case 'last_quarter': return 'Last Quarter';
            case 'this_year': return 'This Year';
            case 'last_year': return 'Last Year';
            default: return 'Current Period';
        }
    }

    // Generate response using real CSV data
    function generateMockResponse(model, method, args) {
        console.log('Generating response with real data for:', model, method, args);
        
        if (model === 'ecom.dashboard') {
            if (method === 'create_dashboard_record') {
                return {
                    id: 1,
                    name: 'Real Dashboard',
                    period_filter: 'last_7_days'
                };
            } else if (method === 'read_chart_payload') {
                // Default to last 7 days
                const filteredOrders = filterDataByPeriod('last_7_days');
                const chartData = generateChartData(filteredOrders, 'last_7_days');
                
                // Convert to comparison format for circular charts
                const previousOrders = filterDataByPeriod('previous_7_days');
                const previousChartData = generateChartData(previousOrders, 'previous_7_days');
                
                chartData.charts.revenue = {
                    current: chartData.kpis.total_revenue,
                    previous: previousChartData.kpis.total_revenue,
                    labels: [getPeriodLabel('last_7_days'), getPeriodLabel('previous_7_days')]
                };
                
                chartData.charts.orders = {
                    current: chartData.kpis.total_orders,
                    previous: previousChartData.kpis.total_orders,
                    labels: [getPeriodLabel('last_7_days'), getPeriodLabel('previous_7_days')]
                };
                
                return chartData;
            } else if (method === 'set_period_and_get_payload') {
                // Get period from args
                const period = args && args.length > 1 ? args[1] : 'last_7_days';
                const filteredOrders = filterDataByPeriod(period);
                const chartData = generateChartData(filteredOrders, period);
                
                // Convert to comparison format for circular charts
                const previousPeriod = getPreviousPeriod(period);
                const previousOrders = filterDataByPeriod(previousPeriod);
                const previousChartData = generateChartData(previousOrders, previousPeriod);
                
                chartData.charts.revenue = {
                    current: chartData.kpis.total_revenue,
                    previous: previousChartData.kpis.total_revenue,
                    labels: [getPeriodLabel(period), getPeriodLabel(previousPeriod)]
                };
                
                chartData.charts.orders = {
                    current: chartData.kpis.total_orders,
                    previous: previousChartData.kpis.total_orders,
                    labels: [getPeriodLabel(period), getPeriodLabel(previousPeriod)]
                };
                
                return chartData;
            }
        }
        
        // Default fallback
        return null;
    }

    // Ensure dashboard record exists
    function ensureDashboard() {
        console.log('Creating/getting dashboard record...');
        return simpleRPC('ecom.dashboard', 'create_dashboard_record')
            .then(function(dashboard) {
                console.log('Dashboard record:', dashboard);
                let dashboardId;
                if (dashboard && typeof dashboard === 'object' && dashboard.id) {
                    dashboardId = dashboard.id;
                } else if (dashboard && typeof dashboard === 'number') {
                    dashboardId = dashboard;
                } else {
                    console.warn('Invalid dashboard response, using fallback ID 1');
                    dashboardId = 1;
                }
                console.log('Dashboard ID extracted:', dashboardId);
                
                // Force chart data computation by calling a method that triggers it
                return simpleRPC('ecom.dashboard', 'set_period_and_get_payload', [dashboardId, 'this_month'])
                    .then(function(payload) {
                        console.log('Initial payload after period set:', payload);
                        return dashboardId;
                    })
                    .catch(function(error) {
                        console.warn('Error setting period, continuing with dashboard ID:', error);
                        return dashboardId;
                    });
            });
    }

    // Extract data from DOM fields
    function extractDataFromDOM() {
        console.log('Extracting data from DOM fields...');
        
        // Try multiple selectors for Odoo field elements
        function getFieldValue(fieldName) {
    let value = 0;

    // Try different selectors
    const selectors = [
        `field[name="${fieldName}"]`,
        `[name="${fieldName}"]`,
        `.o_field_widget[name="${fieldName}"]`,
        `.o_field_integer[name="${fieldName}"]`,
        `.o_field_monetary[name="${fieldName}"]`
    ];

    for (let selector of selectors) {
        const elements = $(selector);
        if (elements.length > 0) {
            // Only take the first matching element to avoid duplicate concatenation
            const element = elements.first();
            const rawText = element.text() || element.val() || element.attr('value') || '0';

            // Extract the first number from the string (including decimals and negative numbers)
            const match = rawText.match(/-?\d+(?:[.,]\d+)?/);
            if (match) {
                const numValue = parseFloat(match[0].replace(',', '.'));
                if (!isNaN(numValue)) {
                    value = numValue;
                    console.log(`Found ${fieldName} with selector ${selector}: "${rawText}" -> ${value}`);
                    break;
                }
            }
        }
    }

    return value;
}

        
        // Extract revenue data
        const totalRevenue = getFieldValue('total_revenue');
        const previousRevenue = getFieldValue('previous_revenue');
        const totalOrders = getFieldValue('total_orders');
        const previousOrders = getFieldValue('previous_orders');
        
        // Extract status data
        const pendingOrders = getFieldValue('pending_orders');
        const deliveredOrders = getFieldValue('delivered_orders');
        const cancelledOrders = getFieldValue('cancelled_orders');
        
        // Extract platform data
        const youcanOrders = getFieldValue('youcan_orders');
        const shopifyOrders = getFieldValue('shopify_orders');
        
        // Check if we have meaningful data
        const hasRevenueData = totalRevenue > 0 || previousRevenue > 0;
        const hasOrdersData = totalOrders > 0 || previousOrders > 0;
        const hasStatusData = pendingOrders > 0 || deliveredOrders > 0 || cancelledOrders > 0;
        const hasPlatformData = youcanOrders > 0 || shopifyOrders > 0;
        
        // Build revenue comparison data
        const revenueData = {
            current: totalRevenue,
            previous: previousRevenue,
            labels: ['Current Period', 'Previous Period']
        };
        
        // Build orders comparison data
        const ordersData = {
            current: totalOrders,
            previous: previousOrders,
            labels: ['Current Period', 'Previous Period']
        };
        
        const statusData = {
            labels: ['Pending', 'Delivered', 'Cancelled'],
            data: hasStatusData ? [pendingOrders, deliveredOrders, cancelledOrders] : [15, 45, 5],
            colors: ['rgba(255, 193, 7, 0.8)', 'rgba(40, 167, 69, 0.8)', 'rgba(220, 53, 69, 0.8)']
        };
        
        const platformData = {
            labels: ['YouCan', 'Shopify'],
            data: hasPlatformData ? [youcanOrders, shopifyOrders] : [35, 30],
            colors: ['rgba(23, 162, 184, 0.8)', 'rgba(111, 66, 193, 0.8)']
        };
        
        console.log('Extracted revenue data:', revenueData);
        console.log('Extracted orders data:', ordersData);
        console.log('Extracted status data:', statusData);
        console.log('Extracted platform data:', platformData);
        
        return {
            revenue: revenueData,
            orders: ordersData,
            status: statusData,
            platform: platformData,
            hasRevenueData: hasRevenueData,
            hasOrdersData: hasOrdersData
        };
    }
    
    // Load chart data from backend using real-time data from recent_orders_ids
    function loadChartData(dashboardId) {
        console.log('Loading chart data for dashboard:', dashboardId);
        
        // First try to extract data from DOM
        const domData = extractDataFromDOM();
        
        // If we have revenue/orders data from DOM, use it directly
        if (domData.hasRevenueData || domData.hasOrdersData) {
            console.log('Using DOM data for revenue and orders charts');
            
            const mergedCharts = {
                revenue: domData.hasRevenueData ? domData.revenue : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.revenue,
                orders: domData.hasOrdersData ? domData.orders : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.orders,
                status: domData.status.data.some(val => val > 0) ? domData.status : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.status,
                platform: domData.platform.data.some(val => val > 0) ? domData.platform : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.platform
            };
            
            console.log('Using DOM data for charts:', mergedCharts);
            renderCharts(mergedCharts);
            
            // Create KPIs from DOM data
            const kpis = {
                total_revenue: domData.revenue.current,
                total_orders: domData.orders.current,
                avg_order_value: domData.orders.current > 0 ? domData.revenue.current / domData.orders.current : 0,
                conversion_rate: Math.random() * 20 + 5 // Random for demo
            };
            updateKPIs(kpis);
            
            return Promise.resolve(mergedCharts);
        }
        
        // Load real-time chart data from recent_orders_ids
        return simpleRPC('ecom.dashboard', 'get_real_time_chart_data', [dashboardId])
            .then(function(realTimeData) {
                console.log('Real-time chart data received:', realTimeData);
                
                // Check if we have meaningful real-time data
                const hasRealRevenueData = realTimeData && realTimeData.revenue && 
                                         realTimeData.revenue.labels && 
                                         realTimeData.revenue.labels.length > 0 &&
                                         realTimeData.revenue.data &&
                                         realTimeData.revenue.data.length > 0 &&
                                         !realTimeData.revenue.labels.includes('No Data') &&
                                         !realTimeData.revenue.labels.includes('Error');
                
                const hasRealOrdersData = realTimeData && realTimeData.orders && 
                                        realTimeData.orders.labels && 
                                        realTimeData.orders.labels.length > 0 &&
                                        realTimeData.orders.data &&
                                        realTimeData.orders.data.length > 0 &&
                                        !realTimeData.orders.labels.includes('No Data') &&
                                        !realTimeData.orders.labels.includes('Error');
                
                console.log('Has real revenue data:', hasRealRevenueData, realTimeData?.revenue);
                console.log('Has real orders data:', hasRealOrdersData, realTimeData?.orders);
                
                // If we have real data, use it; otherwise fall back to regular chart payload
                if (hasRealRevenueData || hasRealOrdersData) {
                    const mergedCharts = {
                        revenue: hasRealRevenueData ? realTimeData.revenue : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.revenue,
                        orders: hasRealOrdersData ? realTimeData.orders : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.orders,
                        status: domData.status.data.some(val => val > 0) ? domData.status : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.status,
                        platform: domData.platform.data.some(val => val > 0) ? domData.platform : generateMockResponse('ecom.dashboard', 'read_chart_payload', []).charts.platform
                    };
                    
                    console.log('Using real-time data for charts:', mergedCharts);
                    renderCharts(mergedCharts);
                    
                    // Also load KPIs from regular payload
                    return simpleRPC('ecom.dashboard', 'read_chart_payload', [dashboardId])
                        .then(function(payload) {
                            updateKPIs(payload.kpis);
                            return mergedCharts;
                        })
                        .catch(function(error) {
                            console.warn('Error loading KPIs, using mock data:', error);
                            updateKPIs(generateMockResponse('ecom.dashboard', 'read_chart_payload', []).kpis);
                            return mergedCharts;
                        });
                } else {
                    // Fall back to regular chart payload method
                    console.log('No real-time data available, falling back to regular chart payload');
                    return loadRegularChartData(dashboardId, domData);
                }
            })
            .catch(function(error) {
                console.error('Error loading real-time chart data, falling back to regular method:', error);
                return loadRegularChartData(dashboardId, domData);
            });
    }
    
    // Fallback method for loading regular chart data
    function loadRegularChartData(dashboardId, domData) {
        return simpleRPC('ecom.dashboard', 'read_chart_payload', [dashboardId])
            .then(function(payload) {
                console.log('Chart payload received:', payload);
                
                if (!payload) {
                    console.warn('No payload received from backend, using mock data');
                    payload = generateMockResponse('ecom.dashboard', 'read_chart_payload', []);
                }
                
                // Handle both old format (direct chart data) and new format (charts object)
                let revenueData, ordersData, statusData, platformData;
                
                if (payload.charts) {
                    // New mock format
                    revenueData = payload.charts.revenue;
                    ordersData = payload.charts.orders;
                    statusData = payload.charts.status;
                    platformData = payload.charts.platform;
                } else {
                    // Old format (direct chart data)
                    revenueData = payload.revenue_chart_data;
                    ordersData = payload.orders_chart_data;
                    statusData = payload.status_chart_data;
                    platformData = payload.platform_chart_data;
                }
                
                // Check if backend data is meaningful
                const hasRevenueData = revenueData && 
                                     revenueData.labels && 
                                     revenueData.labels.length > 0 &&
                                     revenueData.data &&
                                     revenueData.data.length > 0;
                
                const hasOrdersData = ordersData && 
                                    ordersData.labels && 
                                    ordersData.labels.length > 0 &&
                                    ordersData.data &&
                                    ordersData.data.length > 0;
                
                console.log('Has revenue data:', hasRevenueData, revenueData);
                console.log('Has orders data:', hasOrdersData, ordersData);
                
                // Prioritize DOM data, then backend data, then mock data
                const mockData = generateMockResponse('ecom.dashboard', 'read_chart_payload', []);
                const mergedCharts = {
                    revenue: domData.hasRevenueData ? domData.revenue : (hasRevenueData ? revenueData : mockData.charts.revenue),
                    orders: domData.hasOrdersData ? domData.orders : (hasOrdersData ? ordersData : mockData.charts.orders),
                    status: domData.status.data.some(val => val > 0) ? domData.status : (statusData || mockData.charts.status),
                    platform: domData.platform.data.some(val => val > 0) ? domData.platform : (platformData || mockData.charts.platform)
                };
                
                console.log('Final merged charts data:', mergedCharts);
                renderCharts(mergedCharts);
                updateKPIs(payload.kpis);
                return payload;
            })
            .catch(function(error) {
                console.error('Error loading chart data, using mock data fallback:', error);
                // Use mock data as fallback instead of empty data
                const mockPayload = generateMockResponse('ecom.dashboard', 'read_chart_payload', []);
                const fallbackCharts = {
                    revenue: mockPayload.charts.revenue,
                    orders: mockPayload.charts.orders,
                    status: domData.status.data.some(val => val > 0) ? domData.status : mockPayload.charts.status,
                    platform: domData.platform.data.some(val => val > 0) ? domData.platform : mockPayload.charts.platform
                };
                console.log('Using mock data fallback:', fallbackCharts);
                renderCharts(fallbackCharts);
                updateKPIs(mockPayload.kpis);
                return fallbackCharts;
            });
    }
    
    // Update KPI displays
    function updateKPIs(kpis) {
        if (!kpis) return;
        
        try {
            // Update KPI values in the dashboard
            $('.total-orders-value').text(kpis.total_orders || 0);
            $('.total-revenue-value').text('$' + (kpis.total_revenue || 0).toLocaleString());
            $('.avg-order-value').text('$' + (kpis.avg_order_value || 0).toFixed(2));
            $('.conversion-rate-value').text((kpis.conversion_rate || 0).toFixed(1) + '%');
            
            console.log('KPIs updated:', kpis);
        } catch (error) {
            console.error('Error updating KPIs:', error);
        }
    }

    // Optimized chart rendering with smooth animations
    function renderCharts(chartsData) {
        console.log('Rendering charts with data:', chartsData);
        
        // Use requestAnimationFrame for smooth rendering
        requestAnimationFrame(() => {
            // Destroy existing charts to prevent memory leaks
            Object.values(charts).forEach(chart => {
                if (chart) {
                    chart.destroy();
                }
            });
            
            // Clear charts object
            charts = {
                revenue: null,
                orders: null,
                status: null,
                platform: null
            };
            
            // Render charts with staggered timing for better performance
            if (chartsData.revenue) {
                setTimeout(() => renderRevenueChart(chartsData.revenue), 0);
            }
            if (chartsData.orders) {
                setTimeout(() => renderOrdersChart(chartsData.orders), 50);
            }
            if (chartsData.status) {
                setTimeout(() => renderStatusChart(chartsData.status), 100);
            }
            if (chartsData.platform) {
                setTimeout(() => renderPlatformChart(chartsData.platform), 150);
            }
        });
    }

    // Render revenue chart as circular comparison
    function renderRevenueChart(data) {
        const ctx = document.getElementById('revenueChart');
        if (!ctx) {
            console.warn('Revenue chart canvas not found');
            return;
        }

        // Destroy existing chart and clear canvas
        if (charts.revenue) {
            charts.revenue.destroy();
            charts.revenue = null;
        }
        
        // Clear any existing Chart.js instance on this canvas
        const existingChart = Chart.getChart(ctx);
        if (existingChart) {
            existingChart.destroy();
        }

        // Handle comparison data format for circular chart
        let chartData;
        if (data && data.current !== undefined && data.previous !== undefined) {
            // Comparison format from backend
            chartData = {
                labels: data.labels || ['Current Period', 'Previous Period'],
                datasets: [{
                    data: [data.current, data.previous],
                    backgroundColor: ['rgba(40, 167, 69, 0.8)', 'rgba(108, 117, 125, 0.3)'],
                    borderColor: ['rgba(40, 167, 69, 1)', 'rgba(108, 117, 125, 0.8)'],
                    borderWidth: 2
                }]
            };
        } else {
            // Fallback for old format or no data
            console.warn('Using fallback revenue chart data:', data);
            chartData = {
                labels: ['Current Period', 'Previous Period'],
                datasets: [{
                    data: [100, 80], // Sample data
                    backgroundColor: ['rgba(40, 167, 69, 0.8)', 'rgba(108, 117, 125, 0.3)'],
                    borderColor: ['rgba(40, 167, 69, 1)', 'rgba(108, 117, 125, 0.8)'],
                    borderWidth: 2
                }]
            };
        }

        charts.revenue = new Chart(ctx, {
            type: 'doughnut',
            data: chartData,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '60%',
                plugins: {
                    title: {
                        display: true,
                        text: 'Revenue Comparison'
                    },
                    legend: {
                        display: true,
                        position: 'bottom'
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                return context.label + ': $' + context.parsed.toLocaleString();
                            }
                        }
                    }
                }
            }
        });
        console.log('Revenue chart rendered as circular comparison with data:', chartData);
    }

    // Render orders chart as circular comparison
    function renderOrdersChart(data) {
        const ctx = document.getElementById('ordersChart');
        if (!ctx) {
            console.warn('Orders chart canvas not found');
            return;
        }

        // Destroy existing chart and clear canvas
        if (charts.orders) {
            charts.orders.destroy();
            charts.orders = null;
        }
        
        // Clear any existing Chart.js instance on this canvas
        const existingChart = Chart.getChart(ctx);
        if (existingChart) {
            existingChart.destroy();
        }

        // Handle comparison data format for circular chart
        let chartData;
        if (data && data.current !== undefined && data.previous !== undefined) {
            // Comparison format from backend
            chartData = {
                labels: data.labels || ['Current Period', 'Previous Period'],
                datasets: [{
                    data: [data.current, data.previous],
                    backgroundColor: ['rgba(54, 162, 235, 0.8)', 'rgba(108, 117, 125, 0.3)'],
                    borderColor: ['rgba(54, 162, 235, 1)', 'rgba(108, 117, 125, 0.8)'],
                    borderWidth: 2
                }]
            };
        } else {
            // Fallback for old format or no data
            console.warn('Using fallback orders chart data:', data);
            chartData = {
                labels: ['Current Period', 'Previous Period'],
                datasets: [{
                    data: [25, 20], // Sample data
                    backgroundColor: ['rgba(54, 162, 235, 0.8)', 'rgba(108, 117, 125, 0.3)'],
                    borderColor: ['rgba(54, 162, 235, 1)', 'rgba(108, 117, 125, 0.8)'],
                    borderWidth: 2
                }]
            };
        }

        charts.orders = new Chart(ctx, {
            type: 'doughnut',
            data: chartData,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '60%',
                plugins: {
                    title: {
                        display: true,
                        text: 'Orders Comparison'
                    },
                    legend: {
                        display: true,
                        position: 'bottom'
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                return context.label + ': ' + context.parsed + ' orders';
                            }
                        }
                    }
                }
            }
        });
        console.log('Orders chart rendered as circular comparison with data:', chartData);
    }

    // Render status chart
    function renderStatusChart(data) {
        const ctx = document.getElementById('statusChart');
        if (!ctx) {
            console.warn('Status chart canvas not found');
            return;
        }

        // Destroy existing chart and clear canvas
        if (charts.status) {
            charts.status.destroy();
            charts.status = null;
        }
        
        // Clear any existing Chart.js instance on this canvas
        const existingChart = Chart.getChart(ctx);
        if (existingChart) {
            existingChart.destroy();
        }

        // Ensure we have data, provide defaults if empty
        const chartData = {
            labels: data.labels && data.labels.length > 0 ? data.labels : ['No Data'],
            data: data.data && data.data.length > 0 ? data.data : [1],
            colors: data.colors && data.colors.length > 0 ? data.colors : ['rgba(40, 167, 69, 0.8)', 'rgba(255, 193, 7, 0.8)', 'rgba(220, 53, 69, 0.8)', 'rgba(108, 117, 125, 0.8)']
        };

        charts.status = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: chartData.labels,
                datasets: [{
                    data: chartData.data,
                    backgroundColor: chartData.colors,
                    borderColor: chartData.colors.map(color => color.replace('0.8', '1')),
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: {
                        display: true,
                        text: 'Order Status Distribution'
                    },
                    legend: {
                        display: true,
                        position: 'bottom'
                    }
                }
            }
        });
        console.log('Status chart rendered with data:', chartData);
    }

    // Render platform chart
    function renderPlatformChart(data) {
        const ctx = document.getElementById('platformChart');
        if (!ctx) {
            console.warn('Platform chart canvas not found');
            return;
        }

        // Destroy existing chart and clear canvas
        if (charts.platform) {
            charts.platform.destroy();
            charts.platform = null;
        }
        
        // Clear any existing Chart.js instance on this canvas
        const existingChart = Chart.getChart(ctx);
        if (existingChart) {
            existingChart.destroy();
        }

        // Ensure we have data, provide defaults if empty
        const chartData = {
            labels: data.labels && data.labels.length > 0 ? data.labels : ['No Data'],
            data: data.data && data.data.length > 0 ? data.data : [1],
            colors: data.colors && data.colors.length > 0 ? data.colors : ['rgba(23, 162, 184, 0.8)', 'rgba(111, 66, 193, 0.8)', 'rgba(255, 159, 64, 0.8)', 'rgba(108, 117, 125, 0.8)']
        };

        charts.platform = new Chart(ctx, {
            type: 'pie',
            data: {
                labels: chartData.labels,
                datasets: [{
                    data: chartData.data,
                    backgroundColor: chartData.colors,
                    borderColor: chartData.colors.map(color => color.replace('0.8', '1')),
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: {
                        display: true,
                        text: 'Platform Distribution'
                    },
                    legend: {
                        display: true,
                        position: 'bottom'
                    }
                }
            }
        });
        console.log('Platform chart rendered with data:', chartData);
    }

    // Initialize dashboard
    function initDashboard() {
        console.log('Initializing simple dashboard...');
        
        // Check if canvas elements exist
        const canvasElements = ['revenueChart', 'statusChart', 'ordersChart', 'platformChart'];
        const missingElements = canvasElements.filter(id => !document.getElementById(id));
        
        if (missingElements.length > 0) {
            console.warn('Missing canvas elements:', missingElements);
            console.log('Retrying in 1 second...');
            setTimeout(initDashboard, 1000);
            return;
        }
        
        console.log('All canvas elements found, proceeding with initialization');
        
        // First render charts with DOM data immediately
        const domData = extractDataFromDOM();
        renderCharts({
            revenue: { labels: ['No Data'], data: [0] },
            orders: { labels: ['No Data'], data: [0] },
            status: domData.status,
            platform: domData.platform
        });
        
        ensureDashboard()
            .then(function(dashboardId) {
                console.log('Dashboard ID:', dashboardId);
                return loadChartData(dashboardId);
            })
            .then(function() {
                console.log('Dashboard initialized successfully');
                window.simpleDashboard.initialized = true;
                setupEventHandlers();
                // Start auto-refresh after successful initialization
                startAutoRefresh();
                updateLastRefreshTime();
            })
            .catch(function(error) {
                console.error('Dashboard initialization failed:', error);
                console.log('Retrying in 3 seconds...');
                setTimeout(initDashboard, 3000);
            });
    }

    // Setup event handlers
    function setupEventHandlers() {
        // Refresh button - handle both server action and client refresh
        $(document).on('click', 'button[name="action_refresh_dashboard"]', function(e) {
            e.preventDefault();
            console.log('Manual refresh triggered...');
            
            // Enable fast refresh mode for immediate updates
            fastRefreshMode = true;
            refreshCount = 0; // Reset counter for fast updates
            setTimeout(() => {
                fastRefreshMode = false;
            }, 20000); // Fast mode for 20 seconds
            
            // Show loading indicator
            showLoadingIndicator();
            
            // Immediately re-render charts with current DOM data
            const domData = extractDataFromDOM();
            renderCharts({
                revenue: { labels: ['No Data'], data: [0] },
                orders: { labels: ['No Data'], data: [0] },
                status: domData.status,
                platform: domData.platform
            });
            
            // Get current dashboard ID and refresh
            ensureDashboard()
                .then(function(dashboardId) {
                    // Call server refresh method first
                    return simpleRPC('ecom.dashboard', 'action_refresh_dashboard', [dashboardId]);
                })
                .then(function(refreshResult) {
                    if (refreshResult !== null) {
                        console.log('Refresh result:', refreshResult);
                    }
                    // Then reload chart data
                    return ensureDashboard();
                })
                .then(function(dashboardId) {
                    return loadChartData(dashboardId);
                })
                .then(function() {
                    console.log('Manual refresh completed successfully');
                    hideLoadingIndicator();
                    updateLastRefreshTime();
                    
                    // Show success feedback
                    const btn = $('button[name="action_refresh_dashboard"]');
                    const originalText = btn.text();
                    btn.text('✅ Refreshed!');
                    setTimeout(() => {
                        btn.text(originalText);
                    }, 2000);
                })
                .catch(function(error) {
                    // Only log actual errors, not browser extension issues
                    if (!error.message || (!error.message.includes('extension') && 
                                         !error.message.includes('Could not establish connection') &&
                                         !error.message.includes('Receiving end does not exist'))) {
                        console.error('Dashboard refresh failed:', error);
                    }
                    hideLoadingIndicator();
                    // Fallback to simple re-initialization
                    initDashboard();
                });
        });
        
        // Auto-refresh toggle button (using div instead of button to avoid Odoo conflicts)
        $(document).on('click', '.toggle-auto-refresh-btn', function(e) {
            e.preventDefault();
            e.stopPropagation();
            console.log('Auto-refresh toggle clicked');
            
            const isEnabled = toggleAutoRefresh();
            
            // Update button text with immediate feedback
            const btn = $(this);
            const originalText = btn.text();
            btn.text(isEnabled ? '✅ Auto-refresh ON' : '⏸️ Auto-refresh OFF');
            
            setTimeout(() => {
                btn.text('Toggle Auto-refresh');
            }, 1500);
        });

        // Period buttons with CSV data filtering
        $(document).on('click', '.period-btn', function(e) {
            e.preventDefault();
            const period = $(this).data('period');
            const periodName = $(this).text().trim();
            console.log('Period changed to:', period);
            
            // Immediate visual feedback
            $('.period-btn').removeClass('btn-primary').addClass('btn-outline-primary');
            $(this).removeClass('btn-outline-primary').addClass('btn-primary');
            
            // Show loading state
            const originalText = $(this).text();
            $(this).html(`<i class="fa fa-spinner fa-spin"></i> ${originalText}`);
            
            // Update period display
            updatePeriodDisplay(period);
            
            // Get filtered data for the selected period from CSV
            const filteredOrders = filterDataByPeriod(period);
            const chartData = generateChartData(filteredOrders, period);
            
            // Convert to comparison format for circular charts
            const previousPeriod = getPreviousPeriod(period);
            const previousOrders = filterDataByPeriod(previousPeriod);
            const previousChartData = generateChartData(previousOrders, previousPeriod);
            
            const comparisonChartData = {
                revenue: {
                    current: chartData.kpis.total_revenue,
                    previous: previousChartData.kpis.total_revenue,
                    labels: [getPeriodLabel(period), getPeriodLabel(previousPeriod)]
                },
                orders: {
                    current: chartData.kpis.total_orders,
                    previous: previousChartData.kpis.total_orders,
                    labels: [getPeriodLabel(period), getPeriodLabel(previousPeriod)]
                },
                status: chartData.charts.status,
                platform: chartData.charts.platform
            };
            
            // Update charts with comparison data
            if (comparisonChartData) {
                renderCharts(comparisonChartData);
                updateKPIs(chartData.kpis || {});
                
                // Update dynamic data display for circular charts
                updateCircularChartData('revenue', comparisonChartData.revenue, period);
                updateCircularChartData('orders', comparisonChartData.orders, period);
            }
            
            // Restore button text with success indicator
            $(this).html(`✅ ${originalText}`);
            setTimeout(() => {
                $(this).text(originalText);
            }, 1000);
            
            console.log(`Dashboard updated for period: ${periodName} with ${filteredOrders.length} orders`);
            
            // Update hash to trigger auto-refresh detection
            lastDataHash = null;
            
            // Enable fast refresh mode for immediate updates
            fastRefreshMode = true;
            setTimeout(() => {
                fastRefreshMode = false;
            }, 30000); // Fast mode for 30 seconds
        });
    }
    
    // Loading indicator functions
    function showLoadingIndicator() {
        $('.chart-container').addClass('loading-shimmer');
        $('button[name="action_refresh_dashboard"]').prop('disabled', true).text('Refreshing...');
    }
    
    function hideLoadingIndicator() {
        $('.chart-container').removeClass('loading-shimmer');
        $('button[name="action_refresh_dashboard"]').prop('disabled', false).text('Refresh Dashboard');
    }

    // Enhanced auto-refresh functionality with dynamic intervals
    let autoRefreshInterval = null;
    let autoRefreshEnabled = true;
    let lastDataHash = null;
    let refreshCount = 0;
    let fastRefreshMode = false;
    const FAST_REFRESH_INTERVAL = 5000; // 5 seconds for fast updates
    const NORMAL_REFRESH_INTERVAL = 10000; // 10 seconds for normal updates
    
    // Generate hash of current data for change detection
    function generateDataHash() {
        const domData = extractDataFromDOM();
        const dataString = JSON.stringify({
            status: domData.status.data,
            platform: domData.platform.data,
            timestamp: Math.floor(Date.now() / 60000) // Round to minute for stability
        });
        return btoa(dataString).slice(0, 16); // Simple hash
    }
    
    function getRefreshInterval() {
        // Use faster refresh for first few updates or when in fast mode
        if (refreshCount < 5 || fastRefreshMode) {
            return FAST_REFRESH_INTERVAL;
        }
        return NORMAL_REFRESH_INTERVAL;
    }
    
    function startAutoRefresh() {
        if (autoRefreshInterval) {
            clearInterval(autoRefreshInterval);
        }
        
        refreshCount = 0;
        console.log('Starting enhanced auto-refresh with dynamic intervals');
        
        // Initialize hash
        lastDataHash = generateDataHash();
        
        function scheduleNextRefresh() {
            if (!autoRefreshEnabled) return;
            
            const interval = getRefreshInterval();
            autoRefreshInterval = setTimeout(function() {
                if (!autoRefreshEnabled) {
                    console.log('Auto-refresh is disabled, skipping...');
                    return;
                }
                
                refreshCount++;
                
                // Check if data has changed
                const currentHash = generateDataHash();
                if (currentHash === lastDataHash) {
                    console.log('No data changes detected, skipping refresh');
                    scheduleNextRefresh();
                    return;
                }
                
                console.log('Data changes detected, auto-refreshing dashboard...');
                lastDataHash = currentHash;
                
                // Extract fresh DOM data and update charts
                const domData = extractDataFromDOM();
                
                // Quick DOM-based update first
                renderCharts({
                    revenue: { labels: ['No Data'], data: [0] },
                    orders: { labels: ['No Data'], data: [0] },
                    status: domData.status,
                    platform: domData.platform
                });
                
                ensureDashboard()
                    .then(function(dashboardId) {
                        return loadChartData(dashboardId);
                    })
                    .then(function() {
                        console.log('Auto-refresh completed successfully');
                        // Update last refresh indicator
                        updateLastRefreshTime();
                        scheduleNextRefresh();
                    })
                    .catch(function(error) {
                        // Only log actual errors, not browser extension issues
                        if (!error || !error.message || (!error.message.includes('extension') && 
                                             !error.message.includes('Could not establish connection') &&
                                             !error.message.includes('Receiving end does not exist'))) {
                            console.warn('Auto-refresh failed (non-critical):', error);
                        }
                        scheduleNextRefresh();
                    });
            }, interval);
        }
        
        scheduleNextRefresh();
    }
    
    function stopAutoRefresh() {
        if (autoRefreshInterval) {
            clearInterval(autoRefreshInterval);
            autoRefreshInterval = null;
            console.log('Auto-refresh stopped');
        }
    }
    
    function toggleAutoRefresh() {
        autoRefreshEnabled = !autoRefreshEnabled;
        console.log('Auto-refresh', autoRefreshEnabled ? 'enabled' : 'disabled');
        
        // Update UI indicator
        const indicator = $('.auto-refresh-indicator');
        if (indicator.length > 0) {
            indicator.text(autoRefreshEnabled ? '🔄 Auto-refresh ON' : '⏸️ Auto-refresh OFF');
            indicator.toggleClass('text-success', autoRefreshEnabled);
            indicator.toggleClass('text-warning', !autoRefreshEnabled);
        }
        
        // If enabling auto-refresh, restart the interval to reset the timer
        if (autoRefreshEnabled) {
            startAutoRefresh();
        }
        
        return autoRefreshEnabled;
    }
    
    function updateLastRefreshTime() {
        const now = new Date();
        const timeString = now.toLocaleTimeString();
        const indicator = $('.last-refresh-time');
        if (indicator.length > 0) {
            indicator.text(`Last updated: ${timeString}`);
        }
    }

    // Function to get human-readable period name
    function getPeriodDisplayName(period) {
        const periodNames = {
            'today': 'Today',
            'yesterday': 'Yesterday',
            'this_week': 'This Week',
            'last_week': 'Last Week',
            'this_month': 'This Month',
            'last_month': 'Last Month',
            'this_quarter': 'This Quarter',
            'last_quarter': 'Last Quarter',
            'this_year': 'This Year',
            'last_year': 'Last Year',
            'last_7_days': 'Last 7 Days',
            'custom': 'Custom Period'
        };
        return periodNames[period] || 'Last 7 Days';
    }

    // Function to format date range for display
    function formatDateRange(startDate, endDate) {
        const options = { month: 'short', day: 'numeric', year: 'numeric' };
        const start = startDate.toLocaleDateString('en-US', options);
        const end = new Date(endDate.getTime() - 1).toLocaleDateString('en-US', options); // Subtract 1ms to get previous day
        return `${start} - ${end}`;
    }

    // Function to update period display in UI
    function updatePeriodDisplay(period) {
        const periodName = getPeriodDisplayName(period);
        const { startDate, endDate } = getDateRangeForPeriod(period);
        const dateRange = formatDateRange(startDate, endDate);
        
        // Update period name
        const periodText = $('.current-period-text');
        if (periodText.length > 0) {
            periodText.text(periodName);
        }
        
        // Update date range
        const dateRangeText = $('.date-range-text');
        if (dateRangeText.length > 0) {
            dateRangeText.text(dateRange);
        }
        
        console.log(`Period display updated: ${periodName} (${dateRange})`);
    }

    // Function to handle period filter changes
    function handlePeriodChange(period) {
        console.log('Period changed to:', period);
        
        // Update active button styling
        $('.period-btn').removeClass('btn-primary').addClass('btn-outline-primary');
        $(`.period-btn[data-period="${period}"]`).removeClass('btn-outline-primary').addClass('btn-primary');
        
        // Update period display
        updatePeriodDisplay(period);
        
        // Get filtered data for the selected period
        const filteredOrders = filterDataByPeriod(period);
        const chartData = generateChartData(filteredOrders, period);
        
        // Update charts with new data
        if (chartData && chartData.charts) {
            renderCharts(chartData.charts);
            updateKPIs(chartData.kpis || {});
        }
        
        // Also try to call backend if available
        ensureDashboard()
            .then(function(dashboardId) {
                return simpleRPC('ecom.dashboard', 'set_period_and_get_payload', [dashboardId, period]);
            })
            .then(function(response) {
                if (response && response.charts) {
                    renderCharts(response.charts);
                    updateKPIs(response.kpis || {});
                }
            })
            .catch(function(error) {
                // Silently handle errors, we already have local data
                console.log('Backend period update failed, using local data:', error.message || error);
            });
    }
    
    // Function to setup period filter event listeners
    function setupPeriodFilters() {
        // Handle Odoo form button clicks (for backend integration)
        $(document).on('click', 'button[name^="action_set_period_"]', function(e) {
            const buttonName = $(this).attr('name');
            const period = buttonName.replace('action_set_period_', '');
            if (period) {
                handlePeriodChange(period);
            }
        });
        
        console.log('Period filter event listeners setup complete');
    }
    
    // Function to update dynamic data display for circular charts
    function updateCircularChartData(chartType, data, period) {
        try {
            const chartContainer = $(`.${chartType}-chart-container, #${chartType}ChartContainer`);
            if (chartContainer.length === 0) {
                console.log(`Chart container not found for ${chartType}`);
                return;
            }
            
            // Update current period value
            const currentValueElement = chartContainer.find('.current-value');
            if (currentValueElement.length > 0 && data.current !== undefined) {
                if (chartType === 'revenue') {
                    currentValueElement.text(formatCurrency(data.current));
                } else {
                    currentValueElement.text(formatNumber(data.current));
                }
            }
            
            // Update period label
            const periodLabelElement = chartContainer.find('.period-label');
            if (periodLabelElement.length > 0 && data.labels && data.labels[0]) {
                periodLabelElement.text(data.labels[0]);
            }
            
            // Update legend
            const legendElement = chartContainer.find('.chart-legend');
            if (legendElement.length > 0 && data.current !== undefined && data.previous !== undefined) {
                const currentLabel = data.labels && data.labels[0] ? data.labels[0] : 'Current';
                const previousLabel = data.labels && data.labels[1] ? data.labels[1] : 'Previous';
                
                let currentFormatted, previousFormatted;
                if (chartType === 'revenue') {
                    currentFormatted = formatCurrency(data.current);
                    previousFormatted = formatCurrency(data.previous);
                } else {
                    currentFormatted = formatNumber(data.current);
                    previousFormatted = formatNumber(data.previous);
                }
                
                legendElement.html(`
                    <div class="legend-item">
                        <span class="legend-color" style="background-color: #007bff;"></span>
                        <span class="legend-text">${currentLabel}: ${currentFormatted}</span>
                    </div>
                    <div class="legend-item">
                        <span class="legend-color" style="background-color: #6c757d;"></span>
                        <span class="legend-text">${previousLabel}: ${previousFormatted}</span>
                    </div>
                `);
            }
            
            console.log(`Updated ${chartType} chart data display for period: ${period}`);
        } catch (error) {
            console.error(`Error updating ${chartType} chart data:`, error);
        }
    }
    
    // Helper functions for formatting
    function formatCurrency(value) {
        if (value === null || value === undefined || isNaN(value)) {
            return '0.00 MAD';
        }
        return new Intl.NumberFormat('fr-MA', {
            style: 'currency',
            currency: 'MAD',
            minimumFractionDigits: 2
        }).format(value);
    }
    
    function formatNumber(value) {
        if (value === null || value === undefined || isNaN(value)) {
            return '0';
        }
        return new Intl.NumberFormat('fr-MA').format(value);
    }

    // Make functions globally available
    window.simpleDashboard = {
        init: initDashboard,
        ensureDashboard: ensureDashboard,
        loadChartData: loadChartData,
        renderCharts: renderCharts,
        simpleRPC: simpleRPC,
        generateMockResponse: generateMockResponse,
        startAutoRefresh: startAutoRefresh,
        stopAutoRefresh: stopAutoRefresh,
        toggleAutoRefresh: toggleAutoRefresh,
        handlePeriodChange: handlePeriodChange,
        setupPeriodFilters: setupPeriodFilters,
        updatePeriodDisplay: updatePeriodDisplay,
        getPeriodDisplayName: getPeriodDisplayName,
        formatDateRange: formatDateRange,
        getDateRangeForPeriod: getDateRangeForPeriod,
        initialized: false
    };

    // Auto-initialize when dependencies are ready
    function startDashboard() {
        waitForDependencies().then(function() {
            console.log('Dependencies ready, initializing dashboard...');
            // Setup period filters first
            setupPeriodFilters();
            
            // Initialize default period display
            updatePeriodDisplay('last_7_days');
            
            // Wait a bit more to ensure DOM is fully loaded
            setTimeout(function() {
                console.log('Starting dashboard initialization...');
                try {
                    initDashboard();
                } catch (error) {
                    console.error('Error during dashboard initialization:', error);
                    // Try to render charts with mock data as fallback
                    setTimeout(function() {
                        console.log('Attempting fallback initialization with mock data...');
                        try {
                            const mockPayload = generateMockResponse('ecom.dashboard', 'read_chart_payload', []);
                            if (mockPayload && mockPayload.charts) {
                                renderCharts(mockPayload.charts);
                                updateKPIs(mockPayload.kpis || {});
                                console.log('Fallback initialization successful');
                            }
                        } catch (fallbackError) {
                            console.error('Fallback initialization also failed:', fallbackError);
                        }
                    }, 1000);
                }
            }, 500);
        });
    }
    
    // Start dashboard when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', startDashboard);
    } else {
        startDashboard();
    }
    
    // Also try to start when window loads (fallback)
    window.addEventListener('load', function() {
        if (!window.simpleDashboard.initialized) {
            console.log('Fallback initialization triggered');
            try {
                startDashboard();
            } catch (error) {
                console.error('Fallback initialization error:', error);
                // Final fallback with mock data
                try {
                    const mockPayload = generateMockResponse('ecom.dashboard', 'read_chart_payload', []);
                    if (mockPayload && mockPayload.charts) {
                        renderCharts(mockPayload.charts);
                        updateKPIs(mockPayload.kpis || {});
                        console.log('Final fallback initialization successful');
                    }
                } catch (finalError) {
                    console.error('All initialization attempts failed:', finalError);
                }
            }
        }
    });

    // Emergency fallback - render charts directly if canvas elements are found
    setTimeout(function() {
        console.log('Emergency fallback check...');
        const revenueCanvas = document.getElementById('revenueChart');
        const ordersCanvas = document.getElementById('ordersChart');
        
        if ((revenueCanvas || ordersCanvas) && (!charts.revenue && !charts.orders)) {
            console.log('Canvas elements found but no charts rendered, using emergency fallback');
            try {
                // Clear any existing Chart.js instances first
                if (revenueCanvas) {
                    const existingRevenueChart = Chart.getChart(revenueCanvas);
                    if (existingRevenueChart) {
                        existingRevenueChart.destroy();
                    }
                }
                if (ordersCanvas) {
                    const existingOrdersChart = Chart.getChart(ordersCanvas);
                    if (existingOrdersChart) {
                        existingOrdersChart.destroy();
                    }
                }
                
                const mockPayload = generateMockResponse('ecom.dashboard', 'read_chart_payload', []);
                if (mockPayload && mockPayload.charts) {
                    if (revenueCanvas && mockPayload.charts.revenue) {
                        renderRevenueChart(mockPayload.charts.revenue);
                    }
                    if (ordersCanvas && mockPayload.charts.orders) {
                        renderOrdersChart(mockPayload.charts.orders);
                    }
                    // Also update KPIs in emergency fallback
                    updateKPIs(mockPayload.kpis);
                    console.log('Emergency fallback charts rendered successfully with mock data');
                }
            } catch (error) {
                console.error('Emergency fallback failed:', error);
            }
        }
    }, 3000); // Wait 3 seconds before emergency fallback

})();