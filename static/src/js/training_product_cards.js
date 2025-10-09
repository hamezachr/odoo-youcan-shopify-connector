/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

class TrainingProductCardsWidget extends Component {
    setup() {
        this.state = useState({
            products: [],
            error: null
        });
        this.parseProductData();
    }

    parseProductData() {
        try {
            const jsonData = this.props.record.data[this.props.name] || '{}';
            const data = JSON.parse(jsonData);
            const products = (data.data && data.data.products) || [];
            this.state.products = products;
        } catch (e) {
            console.error('Error parsing training JSON:', e);
            this.state.error = 'Error loading product data: ' + e.message;
        }
    }

    generateStars(rating) {
        let stars = '';
        const fullStars = Math.floor(rating);
        const hasHalfStar = rating % 1 !== 0;
        
        for (let i = 0; i < fullStars; i++) {
            stars += '★';
        }
        
        if (hasHalfStar) {
            stars += '☆';
        }
        
        while (stars.length < 5) {
            stars += '☆';
        }
        
        return stars;
    }
}

TrainingProductCardsWidget.template = 'ecommerce_connector.TrainingProductCards';

registry.category("fields").add("training_product_cards", {
    component: TrainingProductCardsWidget,
});

export default TrainingProductCardsWidget;