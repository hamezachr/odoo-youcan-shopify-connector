// Simple JavaScript for training JSON products display
(function() {
    'use strict';

    function renderTrainingJsonProducts() {
        // Add CSS styles for hover effects
        addHoverStyles();
        
        // Find the container
        var container = document.getElementById('training-json-products-container');
        if (!container) {
            console.log('Training JSON Products: Container not found');
            return;
        }

        console.log('Training JSON Products: Container found, searching for data...');

        // Try multiple ways to find the training_json_output field
        var hiddenField = document.querySelector('textarea[name="training_json_output"]') || 
                         document.querySelector('field[name="training_json_output"] textarea') ||
                         document.querySelector('[data-field="training_json_output"]') ||
                         document.querySelector('.ace_editor') ||
                         document.querySelector('div[name="training_json_output"] .ace_text-input');
        
        var jsonData = '';
        
        // Try to get data from different sources
        if (hiddenField) {
            jsonData = hiddenField.textContent || hiddenField.innerText || hiddenField.value;
            console.log('Training JSON Products: Found data from hidden field:', jsonData ? jsonData.substring(0, 100) + '...' : 'empty');
        }
        
        // If no data found, try to get from ace editor
        if (!jsonData || !jsonData.trim()) {
            var aceEditor = document.querySelector('.ace_editor');
            if (aceEditor && window.ace) {
                try {
                    var editor = window.ace.edit(aceEditor);
                    jsonData = editor.getValue();
                    console.log('Training JSON Products: Found data from ACE editor:', jsonData ? jsonData.substring(0, 100) + '...' : 'empty');
                } catch (e) {
                    console.log('Could not get ace editor value:', e);
                }
            }
        }
        
        // Try to get data from ACE editor content directly
        if (!jsonData || !jsonData.trim()) {
            var aceContent = document.querySelector('.ace_content');
            if (aceContent) {
                jsonData = aceContent.textContent || aceContent.innerText;
                console.log('Training JSON Products: Found data from ACE content:', jsonData ? jsonData.substring(0, 100) + '...' : 'empty');
            }
        }
        
        // Try to get data from ACE text layer
        if (!jsonData || !jsonData.trim()) {
            var aceTextLayer = document.querySelector('.ace_text-layer');
            if (aceTextLayer) {
                jsonData = aceTextLayer.textContent || aceTextLayer.innerText;
                console.log('Training JSON Products: Found data from ACE text layer:', jsonData ? jsonData.substring(0, 100) + '...' : 'empty');
            }
        }
        
        if (jsonData && jsonData.trim()) {
            console.log('Training JSON Products: Attempting to parse JSON data...');
            try {
                var data = JSON.parse(jsonData);
                console.log('Training JSON Products: JSON parsed successfully:', data);
                var products = null;
                
                // Try different JSON structures
                if (data && data.data && data.data.products) {
                    products = data.data.products;
                    console.log('Training JSON Products: Found products at data.data.products:', products.length, 'products');
                } else if (data && data.products) {
                    products = data.products;
                    console.log('Training JSON Products: Found products at data.products:', products.length, 'products');
                } else if (Array.isArray(data)) {
                    products = data;
                    console.log('Training JSON Products: Data is array:', products.length, 'products');
                } else {
                    console.log('Training JSON Products: No products found in JSON structure:', Object.keys(data));
                }
                
                if (products && products.length > 0) {
                    console.log('Training JSON Products: Rendering', products.length, 'product cards');
                    container.innerHTML = generateProductCards(products);
                } else {
                    console.log('Training JSON Products: No products to display, showing empty state');
                    container.innerHTML = getEmptyStateHtml();
                }
            } catch (e) {
                console.error('Training JSON Products: Error parsing JSON:', e);
                console.log('Training JSON Products: Raw data that failed to parse:', jsonData);
                container.innerHTML = getEmptyStateHtml();
            }
        } else {
            console.log('Training JSON Products: No JSON data found');
            container.innerHTML = getEmptyStateHtml();
        }
    }

    function generateProductCards(products) {
        if (!products || products.length === 0) {
            return getEmptyStateHtml();
        }

        var cardsHtml = '<div class="training-products-grid" style="' + getGridStyles() + '">';
        
        for (var i = 0; i < products.length; i++) {
            var product = products[i];
            cardsHtml += generateProductCard(product, i);
        }
        
        // Store products globally for modal access
        window.trainingProducts = products;
        
        cardsHtml += '</div>';
        return cardsHtml;
    }

    function generateProductCard(product, index) {
        var title = product.title || 'No Title';
        var price = product.price ? product.price.toFixed(2) : '0.00';
        var currency = product.currency || 'MAD';
        var imageUrl = product.image_url || '/web/static/src/img/placeholder.png';
        var rating = product.rating || 0;
        var url = product.url || '#';
        var brand = product.brand || '';
        var availability = product.availability || 'Unknown';
        var description = product.description || '';
        var category = product.category || '';
        var features = product.features || [];
        var specifications = product.specifications || {};
        var reviews_count = product.reviews_count || 0;

        return '<div class="product-card" style="' + getCardStyles() + '" onclick="showProductModal(' + index + ')" data-product-index="' + index + '">' +
            '<img src="' + imageUrl + '" alt="' + escapeHtml(title) + '" style="' + getImageStyles() + '" onerror="this.src=\'/web/static/src/img/placeholder.png\';"/>' +
            '<div class="product-content" style="' + getContentStyles() + '">' +
                '<h3 class="product-title" style="' + getTitleStyles() + '">' + escapeHtml(title) + '</h3>' +
                (brand ? '<p class="product-brand" style="' + getBrandStyles() + '">' + escapeHtml(brand) + '</p>' : '') +
                '<div class="product-rating" style="' + getRatingStyles() + '">' + generateStars(rating) + '</div>' +
                '<div class="product-price" style="' + getPriceStyles() + '">' + price + ' ' + currency + '</div>' +
                '<button class="btn-view-details" style="' + getViewDetailsButtonStyles() + '" onclick="event.stopPropagation(); showProductModal(' + index + ')">View Details</button>' +
            '</div>' +
        '</div>';
    }

    function generateStars(rating) {
        var stars = '';
        var fullStars = Math.floor(rating);
        var hasHalfStar = rating % 1 !== 0;
        
        for (var i = 0; i < fullStars; i++) {
            stars += '<i class="fa fa-star" style="color: #ffc107;"></i>';
        }
        
        if (hasHalfStar) {
            stars += '<i class="fa fa-star-half-o" style="color: #ffc107;"></i>';
        }
        
        var emptyStars = 5 - Math.ceil(rating);
        for (var j = 0; j < emptyStars; j++) {
            stars += '<i class="fa fa-star-o" style="color: #ddd;"></i>';
        }
        
        return stars + '<span style="margin-left: 5px; color: #666; font-size: 0.9em;">(' + rating.toFixed(1) + ')</span>';
    }

    function getEmptyStateHtml() {
        return '<div style="text-align: center; padding: 60px 20px; color: #6c757d;">' +
            '<i class="fa fa-cube" style="font-size: 4rem; margin-bottom: 20px; opacity: 0.5;"></i>' +
            '<h3 style="margin-bottom: 10px; font-weight: 600;">No Products Found</h3>' +
            '<p style="margin: 0; font-size: 1.1rem;">No product data available in the training JSON</p>' +
        '</div>';
    }

    function escapeHtml(text) {
        var div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    function addHoverStyles() {
        // Check if styles already added
        if (document.getElementById('training-products-styles')) {
            return;
        }
        
        var style = document.createElement('style');
        style.id = 'training-products-styles';
        style.textContent = `
            @keyframes modalFadeIn {
                from { opacity: 0; }
                to { opacity: 1; }
            }
            
            @keyframes modalSlideIn {
                from { 
                    opacity: 0;
                    transform: scale(0.8) translateY(-50px);
                }
                to { 
                    opacity: 1;
                    transform: scale(1) translateY(0);
                }
            }
            
            .product-card:hover {
                transform: translateY(-8px) !important;
                box-shadow: 0 12px 35px rgba(0,0,0,0.15) !important;
            }
            
            .product-card:hover img {
                transform: scale(1.05) !important;
            }
            
            .btn-view-details:hover {
                background: linear-gradient(135deg, #0056b3, #004085) !important;
                transform: translateY(-2px) !important;
                box-shadow: 0 4px 15px rgba(0, 123, 255, 0.3) !important;
            }
            
            @media (max-width: 768px) {
                .training-products-grid {
                    grid-template-columns: 1fr !important;
                    gap: 15px !important;
                    padding: 15px !important;
                }
                
                .product-card {
                    margin: 0 auto;
                    max-width: 400px;
                }
            }
            
            @media (max-width: 480px) {
                .training-products-grid {
                    padding: 10px !important;
                }
                
                .product-card .product-content {
                    padding: 15px !important;
                }
            }
        `;
        document.head.appendChild(style);
    }

    // Style functions
    function getGridStyles() {
        return 'display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; padding: 20px;';
    }

    function getCardStyles() {
        return 'background: white; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); overflow: hidden; transition: transform 0.3s ease, box-shadow 0.3s ease; border: 1px solid #e9ecef; cursor: pointer; display: flex; flex-direction: column;';
    }

    function getImageStyles() {
        return 'width: 100%; height: 220px; object-fit: cover; transition: transform 0.3s ease;';
    }

    function getContentStyles() {
        return 'padding: 25px; flex: 1;';
    }

    function getTitleStyles() {
        return 'font-size: 1.1rem; font-weight: 600; margin: 0 0 10px 0; color: #333; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;';
    }

    function getBrandStyles() {
        return 'color: #6c757d; font-size: 0.9rem; margin: 0 0 10px 0; font-weight: 500;';
    }

    function getRatingStyles() {
        return 'margin: 10px 0; font-size: 0.9rem;';
    }

    function getPriceStyles() {
        return 'font-size: 1.3rem; font-weight: 700; color: #28a745; margin: 15px 0;';
    }

    function getLinkStyles() {
        return 'display: inline-block; background: linear-gradient(135deg, #6f42c1, #9c27b0); color: white; padding: 10px 20px; border-radius: 8px; text-decoration: none; font-weight: 600; transition: all 0.3s ease; text-align: center; width: 100%; box-sizing: border-box;';
    }

    function getViewDetailsButtonStyles() {
        return 'background: linear-gradient(135deg, #007bff, #0056b3); color: white; border: none; padding: 12px 20px; border-radius: 8px; font-weight: 600; cursor: pointer; transition: all 0.3s ease; width: 100%; font-size: 0.9rem; margin-top: 15px;';
    }

    function getModalStyles() {
        return 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.8); display: flex; justify-content: center; align-items: center; z-index: 9999; backdrop-filter: blur(8px); animation: modalFadeIn 0.3s ease-out; padding: 20px; box-sizing: border-box;';
    }

    function getModalContentStyles() {
        return 'background: white; border-radius: 20px; max-width: 1200px; width: 95%; max-height: 95vh; overflow-y: auto; position: relative; box-shadow: 0 25px 80px rgba(0,0,0,0.4); animation: modalSlideIn 0.3s ease-out;';
    }

    function getModalHeaderStyles() {
        return 'background: linear-gradient(135deg, #6f42c1, #9c27b0); color: white; padding: 25px; border-radius: 15px 15px 0 0; position: relative;';
    }

    function getModalBodyStyles() {
        return 'padding: 30px;';
    }

    function getCloseButtonStyles() {
        return 'position: absolute; top: 15px; right: 20px; background: none; border: none; color: white; font-size: 24px; cursor: pointer; width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; transition: background 0.3s ease;';
    }

    function getPublishButtonStyles(platform) {
        var colors = {
            shopify: 'linear-gradient(135deg, #96bf48, #7ab800)',
            youcan: 'linear-gradient(135deg, #ff6b35, #f7931e)'
        };
        return 'background: ' + colors[platform] + '; color: white; border: none; padding: 15px 30px; border-radius: 12px; font-weight: 700; cursor: pointer; transition: all 0.3s ease; margin: 5px; font-size: 1rem; min-width: 180px; box-shadow: 0 6px 20px rgba(0,0,0,0.2); text-transform: uppercase; letter-spacing: 0.5px;';
    }

    // Modal functionality
    window.showProductModal = function(productIndex) {
        if (!window.trainingProducts || !window.trainingProducts[productIndex]) {
            console.error('Product not found at index:', productIndex);
            return;
        }

        var product = window.trainingProducts[productIndex];
        var modal = createProductModal(product, productIndex);
        document.body.appendChild(modal);
        
        // Add click outside to close
        modal.addEventListener('click', function(e) {
            if (e.target === modal) {
                closeProductModal();
            }
        });
    };

    window.closeProductModal = function() {
        var modal = document.getElementById('product-detail-modal');
        if (modal) {
            modal.remove();
        }
    };

    function createProductModal(product, productIndex) {
        var title = product.title || 'No Title';
        var price = product.price ? product.price.toFixed(2) : '0.00';
        var currency = product.currency || 'MAD';
        var imageUrl = product.image_url || '/web/static/src/img/placeholder.png';
        var rating = product.rating || 0;
        var url = product.url || '#';
        var brand = product.brand || '';
        var availability = product.availability || 'Unknown';
        var description = product.description || 'No description available';
        var category = product.category || 'Uncategorized';
        var features = product.features || [];
        var specifications = product.specifications || {};
        var reviews_count = product.reviews_count || 0;
        var sku = product.sku || '';
        var weight = product.weight || '';
        var dimensions = product.dimensions || '';
        var warranty = product.warranty || '';
        var shipping_info = product.shipping_info || '';
        var tags = product.tags || [];
        var variants = product.variants || [];

        var modal = document.createElement('div');
        modal.id = 'product-detail-modal';
        modal.style.cssText = getModalStyles();

        // Enhanced Features Section
        var featuresHtml = '';
        if (features.length > 0) {
            featuresHtml = '<div style="margin: 25px 0; background: #f8f9fa; padding: 20px; border-radius: 12px; border-left: 4px solid #28a745;">' +
                '<h4 style="color: #28a745; margin-bottom: 15px; font-weight: 700; display: flex; align-items: center;">' +
                '<i class="fa fa-check-circle" style="margin-right: 10px;"></i>Key Features</h4>' +
                '<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 10px;">';
            for (var i = 0; i < features.length; i++) {
                featuresHtml += '<div style="display: flex; align-items: center; padding: 8px; background: white; border-radius: 6px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">' +
                    '<i class="fa fa-star" style="color: #ffc107; margin-right: 8px; font-size: 0.9rem;"></i>' +
                    '<span style="color: #333; font-weight: 500;">' + escapeHtml(features[i]) + '</span></div>';
            }
            featuresHtml += '</div></div>';
        }

        // Enhanced Specifications Section
        var specificationsHtml = '';
        if (Object.keys(specifications).length > 0) {
            specificationsHtml = '<div style="margin: 25px 0; background: #f8f9fa; padding: 20px; border-radius: 12px; border-left: 4px solid #6f42c1;">' +
                '<h4 style="color: #6f42c1; margin-bottom: 15px; font-weight: 700; display: flex; align-items: center;">' +
                '<i class="fa fa-cogs" style="margin-right: 10px;"></i>Technical Specifications</h4>' +
                '<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 15px;">';
            for (var key in specifications) {
                if (specifications.hasOwnProperty(key)) {
                    specificationsHtml += '<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">' +
                        '<div style="font-weight: 600; color: #495057; margin-bottom: 5px; text-transform: capitalize;">' + escapeHtml(key) + '</div>' +
                        '<div style="color: #6c757d; font-size: 0.95rem;">' + escapeHtml(specifications[key]) + '</div></div>';
                }
            }
            specificationsHtml += '</div></div>';
        }

        // Additional Product Information
        var additionalInfoHtml = '';
        var hasAdditionalInfo = sku || weight || dimensions || warranty || shipping_info;
        if (hasAdditionalInfo) {
            additionalInfoHtml = '<div style="margin: 25px 0; background: #f8f9fa; padding: 20px; border-radius: 12px; border-left: 4px solid #17a2b8;">' +
                '<h4 style="color: #17a2b8; margin-bottom: 15px; font-weight: 700; display: flex; align-items: center;">' +
                '<i class="fa fa-info-circle" style="margin-right: 10px;"></i>Additional Information</h4>' +
                '<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 15px;">';
            
            if (sku) {
                additionalInfoHtml += '<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">' +
                    '<div style="font-weight: 600; color: #495057; margin-bottom: 5px;">SKU</div>' +
                    '<div style="color: #6c757d; font-family: monospace;">' + escapeHtml(sku) + '</div></div>';
            }
            if (weight) {
                additionalInfoHtml += '<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">' +
                    '<div style="font-weight: 600; color: #495057; margin-bottom: 5px;">Weight</div>' +
                    '<div style="color: #6c757d;">' + escapeHtml(weight) + '</div></div>';
            }
            if (dimensions) {
                additionalInfoHtml += '<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">' +
                    '<div style="font-weight: 600; color: #495057; margin-bottom: 5px;">Dimensions</div>' +
                    '<div style="color: #6c757d;">' + escapeHtml(dimensions) + '</div></div>';
            }
            if (warranty) {
                additionalInfoHtml += '<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">' +
                    '<div style="font-weight: 600; color: #495057; margin-bottom: 5px;">Warranty</div>' +
                    '<div style="color: #6c757d;">' + escapeHtml(warranty) + '</div></div>';
            }
            if (shipping_info) {
                additionalInfoHtml += '<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">' +
                    '<div style="font-weight: 600; color: #495057; margin-bottom: 5px;">Shipping</div>' +
                    '<div style="color: #6c757d;">' + escapeHtml(shipping_info) + '</div></div>';
            }
            
            additionalInfoHtml += '</div></div>';
        }

        // Tags Section
        var tagsHtml = '';
        if (tags.length > 0) {
            tagsHtml = '<div style="margin: 20px 0;">' +
                '<h5 style="color: #495057; margin-bottom: 10px; font-weight: 600;">Tags:</h5>' +
                '<div style="display: flex; flex-wrap: wrap; gap: 8px;">';
            for (var i = 0; i < tags.length; i++) {
                tagsHtml += '<span style="background: linear-gradient(135deg, #6f42c1, #9c27b0); color: white; padding: 4px 12px; border-radius: 20px; font-size: 0.85rem; font-weight: 500;">' + escapeHtml(tags[i]) + '</span>';
            }
            tagsHtml += '</div></div>';
        }

        modal.innerHTML = 
            '<div style="' + getModalContentStyles() + '">' +
                '<div style="' + getModalHeaderStyles() + '">' +
                    '<h2 style="margin: 0; font-size: 1.6rem; font-weight: 700; text-shadow: 0 2px 4px rgba(0,0,0,0.2);">' + escapeHtml(title) + '</h2>' +
                    '<button onclick="closeProductModal()" style="' + getCloseButtonStyles() + '">&times;</button>' +
                '</div>' +
                '<div style="' + getModalBodyStyles() + '">' +
                    '<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 30px; margin-bottom: 30px;">' +
                        '<div>' +
                            '<img src="' + imageUrl + '" alt="' + escapeHtml(title) + '" style="width: 100%; max-height: 350px; object-fit: cover; border-radius: 15px; box-shadow: 0 8px 25px rgba(0,0,0,0.15);" onerror="this.src=\'/web/static/src/img/placeholder.png\';"/>' +
                            tagsHtml +
                        '</div>' +
                        '<div>' +
                            '<div style="background: linear-gradient(135deg, #f8f9fa, #e9ecef); padding: 25px; border-radius: 15px; margin-bottom: 20px; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">' +
                                '<div style="font-size: 2.2rem; font-weight: 800; color: #28a745; margin-bottom: 15px; text-shadow: 0 2px 4px rgba(40,167,69,0.2);">' + price + ' ' + currency + '</div>' +
                                (brand ? '<div style="color: #495057; font-size: 1.1rem; margin-bottom: 12px; display: flex; align-items: center;"><i class="fa fa-tag" style="margin-right: 8px; color: #6c757d;"></i><strong>Brand:</strong> <span style="margin-left: 8px;">' + escapeHtml(brand) + '</span></div>' : '') +
                                '<div style="color: #495057; font-size: 1rem; margin-bottom: 12px; display: flex; align-items: center;"><i class="fa fa-folder" style="margin-right: 8px; color: #6c757d;"></i><strong>Category:</strong> <span style="margin-left: 8px;">' + escapeHtml(category) + '</span></div>' +
                                '<div style="color: #495057; font-size: 1rem; margin-bottom: 15px; display: flex; align-items: center;"><i class="fa fa-check-circle" style="margin-right: 8px; color: ' + (availability.toLowerCase().includes('stock') || availability.toLowerCase().includes('available') ? '#28a745' : '#dc3545') + ';"></i><strong>Availability:</strong> <span style="margin-left: 8px; color: ' + (availability.toLowerCase().includes('stock') || availability.toLowerCase().includes('available') ? '#28a745' : '#dc3545') + '; font-weight: 600;">' + escapeHtml(availability) + '</span></div>' +
                                '<div style="margin: 15px 0; padding: 10px; background: white; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">' + generateStars(rating) + (reviews_count > 0 ? ' <span style="color: #6c757d; font-weight: 500;">(' + reviews_count + ' reviews)</span>' : '') + '</div>' +
                            '</div>' +
                            '<div style="background: #ffffff; padding: 20px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); border-left: 4px solid #007bff;">' +
                                '<h4 style="color: #007bff; margin-bottom: 15px; font-weight: 700; display: flex; align-items: center;"><i class="fa fa-align-left" style="margin-right: 10px;"></i>Description</h4>' +
                                '<p style="color: #495057; line-height: 1.7; margin: 0; font-size: 0.95rem;">' + escapeHtml(description) + '</p>' +
                            '</div>' +
                        '</div>' +
                    '</div>' +
                    additionalInfoHtml +
                    featuresHtml +
                    specificationsHtml +
                    '<div style="background: linear-gradient(135deg, #f8f9fa, #e9ecef); border-radius: 15px; padding: 30px; margin-top: 30px; box-shadow: 0 8px 25px rgba(0,0,0,0.1);">' +
                        '<h4 style="color: #495057; margin-bottom: 25px; text-align: center; font-weight: 700; font-size: 1.3rem;"><i class="fa fa-rocket" style="margin-right: 10px; color: #6f42c1;"></i>Publish to E-commerce Platform</h4>' +
                        '<div style="display: flex; justify-content: center; gap: 20px; flex-wrap: wrap; margin-bottom: 20px;">' +
                            '<button onclick="publishToShopify(' + productIndex + ')" style="' + getPublishButtonStyles('shopify') + '">' +
                                '<i class="fa fa-shopping-bag" style="margin-right: 10px;"></i>Publish to Shopify' +
                            '</button>' +
                            '<button onclick="publishToYouCan(' + productIndex + ')" style="' + getPublishButtonStyles('youcan') + '">' +
                                '<i class="fa fa-store" style="margin-right: 10px;"></i>Publish to YouCan' +
                            '</button>' +
                        '</div>' +
                        '<div style="text-align: center; padding-top: 20px; border-top: 1px solid #dee2e6;">' +
                            '<a href="' + url + '" target="_blank" style="color: #6f42c1; text-decoration: none; font-weight: 600; font-size: 1rem; display: inline-flex; align-items: center; padding: 10px 20px; background: white; border-radius: 25px; box-shadow: 0 4px 15px rgba(111,66,193,0.2); transition: all 0.3s ease;" onmouseover="this.style.transform=\'scale(1.05)\'; this.style.boxShadow=\'0 6px 20px rgba(111,66,193,0.3)\';" onmouseout="this.style.transform=\'scale(1)\'; this.style.boxShadow=\'0 4px 15px rgba(111,66,193,0.2)\';">' +
                                '<i class="fa fa-external-link" style="margin-right: 8px;"></i>View Original Product' +
                            '</a>' +
                        '</div>' +
                    '</div>' +
                '</div>' +
            '</div>';

        return modal;
    }

    // Publish functions
    window.publishToShopify = function(productIndex) {
        var product = window.trainingProducts[productIndex];
        if (!product) return;
        
        // Show loading state
        var button = event.target;
        var originalText = button.innerHTML;
        button.innerHTML = '<i class="fa fa-spinner fa-spin" style="margin-right: 8px;"></i>Publishing...';
        button.disabled = true;
        
        // First get available connectors
        fetch('/ecommerce_connector/training/get_connectors', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify({})
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                var shopifyConnectors = data.connectors.filter(c => c.platform === 'shopify');
                if (shopifyConnectors.length === 0) {
                    throw new Error('No Shopify connectors available. Please configure a Shopify connector first.');
                }
                
                // Use the first available Shopify connector
                var connector = shopifyConnectors[0];
                
                // Publish to Shopify
                return fetch('/ecommerce_connector/training/publish_shopify', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    body: JSON.stringify({
                        product_data: product,
                        connector_id: connector.id
                    })
                });
            } else {
                throw new Error(data.error || 'Failed to get connectors');
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                button.innerHTML = '<i class="fa fa-check" style="margin-right: 8px;"></i>Published to Shopify ✓';
                button.style.background = 'linear-gradient(135deg, #4CAF50, #45a049)';
                alert('Product "' + product.title + '" has been successfully published to Shopify!\nExternal ID: ' + data.external_id);
            } else {
                throw new Error(data.error || 'Publishing failed');
            }
        })
        .catch(error => {
            console.error('Shopify publishing error:', error);
            button.innerHTML = '<i class="fa fa-times" style="margin-right: 8px;"></i>Publishing Failed';
            button.style.background = 'linear-gradient(135deg, #f44336, #d32f2f)';
            alert('Failed to publish to Shopify: ' + error.message);
        })
        .finally(() => {
            // Reset button after 3 seconds
            setTimeout(function() {
                button.innerHTML = originalText;
                button.style.background = 'linear-gradient(135deg, #96bf48, #7ab800)';
                button.disabled = false;
            }, 3000);
        });
    };

    window.publishToYouCan = function(productIndex) {
        var product = window.trainingProducts[productIndex];
        if (!product) return;
        
        // Show loading state
        var button = event.target;
        var originalText = button.innerHTML;
        button.innerHTML = '<i class="fa fa-spinner fa-spin" style="margin-right: 8px;"></i>Publishing...';
        button.disabled = true;
        
        // First get available connectors
        fetch('/ecommerce_connector/training/get_connectors', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify({})
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                var youcanConnectors = data.connectors.filter(c => c.platform === 'youcan');
                if (youcanConnectors.length === 0) {
                    throw new Error('No YouCan connectors available. Please configure a YouCan connector first.');
                }
                
                // Use the first available YouCan connector
                var connector = youcanConnectors[0];
                
                // Publish to YouCan
                return fetch('/ecommerce_connector/training/publish_youcan', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    body: JSON.stringify({
                        product_data: product,
                        connector_id: connector.id
                    })
                });
            } else {
                throw new Error(data.error || 'Failed to get connectors');
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                button.innerHTML = '<i class="fa fa-check" style="margin-right: 8px;"></i>Published to YouCan ✓';
                button.style.background = 'linear-gradient(135deg, #4CAF50, #45a049)';
                alert('Product "' + product.title + '" has been successfully published to YouCan!\nExternal ID: ' + data.external_id);
            } else {
                throw new Error(data.error || 'Publishing failed');
            }
        })
        .catch(error => {
            console.error('YouCan publishing error:', error);
            button.innerHTML = '<i class="fa fa-times" style="margin-right: 8px;"></i>Publishing Failed';
            button.style.background = 'linear-gradient(135deg, #f44336, #d32f2f)';
            alert('Failed to publish to YouCan: ' + error.message);
        })
        .finally(() => {
            // Reset button after 3 seconds
            setTimeout(function() {
                button.innerHTML = originalText;
                button.style.background = 'linear-gradient(135deg, #ff6b35, #f7931e)';
                button.disabled = false;
            }, 3000);
        });
    };

    // Initialize when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', renderTrainingJsonProducts);
    } else {
        renderTrainingJsonProducts();
    }

    // Also run on page changes (for Odoo's dynamic loading)
    setInterval(renderTrainingJsonProducts, 2000);

})();