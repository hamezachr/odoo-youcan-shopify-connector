/** @odoo-module **/

(function () {
    "use strict";

    function destroyIfExists(canvas) {
        if (canvas && canvas._chartInstance) {
            try { canvas._chartInstance.destroy(); } catch (_) {}
            canvas._chartInstance = null;
        } else if (!canvas) {
            // Destroy all chart instances if no specific canvas provided
            const canvases = ["revenueChart", "statusChart", "ordersChart", "platformChart"];
            canvases.forEach(id => {
                const el = document.getElementById(id);
                if (el && el._chartInstance) {
                    try { el._chartInstance.destroy(); } catch (_) {}
                    el._chartInstance = null;
                }
            });
        }
    }

    function getFieldData(fieldName) {
        try {
            // Try to get data from Odoo web framework first
            if (window.odoo && window.odoo.define) {
                // Try to access field data through Odoo's web framework
                const formView = document.querySelector('.o_form_view');
                if (formView && formView.__owl__) {
                    const component = formView.__owl__.component;
                    if (component && component.model && component.model.data) {
                        const fieldValue = component.model.data[fieldName];
                        if (fieldValue && fieldValue.trim() !== '') {
                            console.log(`[ecommerce_connector] Found data via Odoo framework for ${fieldName}:`, fieldValue);
                            return JSON.parse(fieldValue);
                        }
                    }
                }
            }
            
            // Fallback to DOM selectors
            const selectors = [
                `input[name="${fieldName}"]`,
                `textarea[name="${fieldName}"]`,
                `[data-field="${fieldName}"]`,
                `.o_field_widget[name="${fieldName}"] input`,
                `.o_field_widget[name="${fieldName}"] textarea`,
                `.o_field_widget[name="${fieldName}"]`,
                `[name="${fieldName}"]`
            ];
            
            for (const selector of selectors) {
                const field = document.querySelector(selector);
                if (field) {
                    let value = field.value || field.textContent || field.innerText;
                    if (value && value.trim() !== '') {
                        console.log(`[ecommerce_connector] Found data for ${fieldName}:`, value);
                        return JSON.parse(value);
                    }
                }
            }
            
            console.warn(`[ecommerce_connector] No data found for field: ${fieldName}`);
        } catch (e) {
            console.error(`[ecommerce_connector] Failed to parse ${fieldName}:`, e);
        }
        return null;
    }

    function buildCharts() {
        // Only run on the dashboard form where canvases exist
        const revenueEl  = document.getElementById("revenueChart");
        const statusEl   = document.getElementById("statusChart");
        const ordersEl   = document.getElementById("ordersChart");
        const platformEl = document.getElementById("platformChart");
        const hasDashboard = !!(revenueEl || statusEl || ordersEl || platformEl);
        if (!hasDashboard) return;

        if (typeof window.Chart === "undefined") {
            console.error("[ecommerce_connector] Chart.js UMD not loaded.");
            return;
        }

        // ---- Revenue
        if (revenueEl) {
            destroyIfExists(revenueEl);
            const revenueData = getFieldData('revenue_chart_data');
            if (!revenueData) {
                console.warn('[ecommerce_connector] No revenue data from database');
                revenueEl.innerHTML = '<div class="text-center p-4"><div class="spinner-border text-primary" role="status"><span class="sr-only">Loading...</span></div><p class="text-muted mt-2">Loading revenue data...</p></div>';
                // Try to refresh data after a delay
                setTimeout(() => {
                    const retryData = getFieldData('revenue_chart_data');
                    if (retryData) {
                        buildCharts();
                    } else {
                        revenueEl.innerHTML = '<div class="text-center p-4"><p class="text-muted">No revenue data available for the selected period</p><small class="text-muted">Try selecting a different date range</small></div>';
                    }
                }, 2000);
                return;
            }
            revenueEl._chartInstance = new Chart(revenueEl.getContext("2d"), {
                type: "line",
                data: revenueData,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        title: {
                            display: true,
                            text: 'Revenue Trend'
                        },
                        tooltip: {
                            callbacks: {
                                label: function(context) {
                                    return 'Revenue: $' + context.parsed.y.toLocaleString();
                                }
                            }
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                callback: function(value) {
                                    return '$' + value.toLocaleString();
                                }
                            }
                        }
                    }
                },
            });
        }

        // ---- Status
        if (statusEl) {
            destroyIfExists(statusEl);
            const statusData = getFieldData('status_chart_data');
            if (!statusData) {
                console.warn('[ecommerce_connector] No status data from database');
                statusEl.innerHTML = '<div class="text-center p-4"><div class="spinner-border text-primary" role="status"><span class="sr-only">Loading...</span></div><p class="text-muted mt-2">Loading status data...</p></div>';
                setTimeout(() => {
                    const retryData = getFieldData('status_chart_data');
                    if (retryData) {
                        buildCharts();
                    } else {
                        statusEl.innerHTML = '<div class="text-center p-4"><p class="text-muted">No status data available for the selected period</p><small class="text-muted">Try selecting a different date range</small></div>';
                    }
                }, 2000);
                return;
            }
            statusEl._chartInstance = new Chart(statusEl.getContext("2d"), {
                type: "doughnut",
                data: statusData,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        title: {
                            display: true,
                            text: `Order Status Distribution (${statusData.total_orders || 0} orders)`
                        },
                        tooltip: {
                            callbacks: {
                                label: function(context) {
                                    const label = context.label || '';
                                    const value = context.parsed;
                                    const total = statusData.total_orders || 0;
                                    const percentage = total > 0 ? ((value / total) * 100).toFixed(1) : 0;
                                    const revenue = statusData.revenue_data && statusData.revenue_data[Object.keys(statusData.revenue_data)[context.dataIndex]] || 0;
                                    return `${label}: ${value} orders (${percentage}%) - $${revenue.toLocaleString()} revenue`;
                                }
                            }
                        }
                    }
                },
            });
        }

        // ---- Orders
        if (ordersEl) {
            destroyIfExists(ordersEl);
            const ordersData = getFieldData('orders_chart_data');
            if (!ordersData) {
                console.warn('[ecommerce_connector] No orders data from database');
                ordersEl.innerHTML = '<div class="text-center p-4"><div class="spinner-border text-primary" role="status"><span class="sr-only">Loading...</span></div><p class="text-muted mt-2">Loading orders data...</p></div>';
                setTimeout(() => {
                    const retryData = getFieldData('orders_chart_data');
                    if (retryData) {
                        buildCharts();
                    } else {
                        ordersEl.innerHTML = '<div class="text-center p-4"><p class="text-muted">No orders data available for the selected period</p><small class="text-muted">Try selecting a different date range</small></div>';
                    }
                }, 2000);
                return;
            }
            ordersEl._chartInstance = new Chart(ordersEl.getContext("2d"), {
                type: "line",
                data: ordersData,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        title: {
                            display: true,
                            text: 'Orders Trend'
                        },
                        tooltip: {
                            callbacks: {
                                label: function(context) {
                                    return 'Orders: ' + context.parsed.y + ' orders';
                                }
                            }
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                stepSize: 1,
                                callback: function(value) {
                                    return Math.floor(value) === value ? value : '';
                                }
                            }
                        }
                    }
                },
            });
        }

        // ---- Platform
        if (platformEl) {
            destroyIfExists(platformEl);
            const platformData = getFieldData('platform_chart_data');
            if (!platformData) {
                console.warn('[ecommerce_connector] No platform data from database');
                platformEl.innerHTML = '<div class="text-center p-4"><div class="spinner-border text-primary" role="status"><span class="sr-only">Loading...</span></div><p class="text-muted mt-2">Loading platform data...</p></div>';
                setTimeout(() => {
                    const retryData = getFieldData('platform_chart_data');
                    if (retryData) {
                        buildCharts();
                    } else {
                        platformEl.innerHTML = '<div class="text-center p-4"><p class="text-muted">No platform data available for the selected period</p><small class="text-muted">Try selecting a different date range</small></div>';
                    }
                }, 2000);
                return;
            }
            platformEl._chartInstance = new Chart(platformEl.getContext("2d"), {
                type: "pie",
                data: platformData,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        title: {
                            display: true,
                            text: `Platform Distribution (${platformData.total_orders || 0} orders)`
                        },
                        tooltip: {
                            callbacks: {
                                label: function(context) {
                                    const label = context.label || '';
                                    const value = context.parsed;
                                    const total = platformData.total_orders || 0;
                                    const percentage = total > 0 ? ((value / total) * 100).toFixed(1) : 0;
                                    const revenue = platformData.revenue_data && platformData.revenue_data[Object.keys(platformData.revenue_data)[context.dataIndex]] || 0;
                                    return `${label}: ${value} orders (${percentage}%) - $${revenue.toLocaleString()} revenue`;
                                }
                            }
                        }
                    }
                },
            });
        }
    }

    function debugFormFields() {
        console.log('[ecommerce_connector] Debugging form fields...');
        const chartFields = ['revenue_chart_data', 'status_chart_data', 'orders_chart_data', 'platform_chart_data'];
        
        chartFields.forEach(fieldName => {
            const selectors = [
                `input[name="${fieldName}"]`,
                `textarea[name="${fieldName}"]`,
                `[data-field="${fieldName}"]`,
                `.o_field_widget[name="${fieldName}"] input`,
                `.o_field_widget[name="${fieldName}"] textarea`
            ];
            
            console.log(`\n--- Checking field: ${fieldName} ---`);
            selectors.forEach((selector, index) => {
                const elements = document.querySelectorAll(selector);
                console.log(`Selector ${index + 1} (${selector}): Found ${elements.length} elements`);
                elements.forEach((el, elIndex) => {
                    console.log(`  Element ${elIndex + 1}:`, {
                        tagName: el.tagName,
                        name: el.name,
                        value: el.value ? el.value.substring(0, 100) + '...' : 'empty',
                        hasValue: !!el.value
                    });
                });
            });
        });
    }

    function init() {
        // Initialize charts when the page is ready
        // Call buildCharts multiple times to handle asynchronous form rendering
        setTimeout(() => {
            debugFormFields();
            buildCharts();
        }, 100);
        setTimeout(buildCharts, 500);
        setTimeout(buildCharts, 1000);
        
        // Set up listeners for period filter changes
        setupFilterListeners();
    }
    
    function setupFilterListeners() {
        // Listen for changes in period filter fields
        const periodFilterInputs = document.querySelectorAll('input[name="period_filter"], input[name="date_from"], input[name="date_to"]');
        
        periodFilterInputs.forEach(input => {
            input.addEventListener('change', function() {
                // Delay chart rebuild to allow form to update
                setTimeout(function() {
                    destroyIfExists();
                    buildCharts();
                }, 300);
            });
        });
        
        // Also listen for any form changes using MutationObserver
        const observer = new MutationObserver(function(mutations) {
            let shouldUpdate = false;
            mutations.forEach(function(mutation) {
                if (mutation.type === 'childList' || mutation.type === 'attributes') {
                    // Check if any chart data fields were updated
                    const chartDataFields = ['revenue_chart_data', 'status_chart_data', 'orders_chart_data', 'platform_chart_data'];
                    chartDataFields.forEach(fieldName => {
                        const field = document.querySelector(`input[name="${fieldName}"]`);
                        if (field && mutation.target.contains && mutation.target.contains(field)) {
                            shouldUpdate = true;
                        }
                    });
                }
            });
            
            if (shouldUpdate) {
                setTimeout(function() {
                    destroyIfExists();
                    buildCharts();
                }, 100);
            }
        });
        
        // Start observing the form for changes
        const form = document.querySelector('form');
        if (form) {
            observer.observe(form, {
                childList: true,
                subtree: true,
                attributes: true,
                attributeFilter: ['value']
            });
        }
    }

    // Initialize when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
