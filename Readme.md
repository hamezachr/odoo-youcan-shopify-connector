# 🛒 Odoo 17 E-commerce AI Connector   

<p align="center">
  <img src="docs/dashboard.png" alt="Dashboard Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/orders.png" alt="Orders Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/products.png" alt="Products Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/connector.png" alt="Connector Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/chatbot.png" alt="Chatbot Screenshot" width="600"/>
</p>

## 📌 Overview  
**Odoo 17 E-commerce AI Connector** is a comprehensive multi-channel integration module that connects Odoo with leading e-commerce platforms such as **YouCan** and **Shopify**. It centralizes product, order, and customer management in Odoo while providing **real-time sync**, **analytics dashboards**, **AI-powered insights**, **web scraping capabilities**, and **market intelligence**.

---

## ✨ Core Features  

### 🔗 Multi-Platform Integration  
- **Shopify Integration**: OAuth v2 with permanent tokens, webhook support
- **YouCan Integration**: OAuth v2 with automatic token refresh
- Support for multiple connectors per Odoo instance
- Secure API credential management
- Real-time authorization status monitoring

### 🔄 Advanced Data Synchronization  
- **Bidirectional Sync**: Import/export products, orders, and customers
- **Automated Scheduling**: Cron jobs for products (5 min), orders (10 min), OAuth refresh (3 days)
- **Webhook Support**: Real-time updates from platforms
- **Comprehensive Logging**: Detailed sync logs with error handling and status tracking
- **Bulk Operations**: Mass product creation and updates

### 📊 Analytics & Business Intelligence Dashboard  
- **KPI Metrics**: Total orders, revenue, AOV, conversion rates
- **Visual Analytics**: Interactive charts powered by Chart.js
- **Order Analytics**: Distribution by status (pending, completed, cancelled)
- **Platform Comparison**: Multi-platform performance metrics
- **Growth Tracking**: Revenue and order trends over time
- **Real-time Data**: Live dashboard updates via API endpoints

### 🤖 AI-Powered Features  

#### Intelligent Chatbot
- **Multi-language Support**: English, French, Arabic (Darija)
- **Natural Language Processing**: Intent recognition and entity extraction
- **Business Query Processing**: Analytics questions in natural language
- **Conversation Management**: Session history and context awareness
- **Smart Responses**: AI-generated insights and recommendations

#### Market Intelligence & Web Scraping
- **Market Radar**: Automated monitoring of competitor platforms (Jumia, eBay, AliExpress, Amazon)
- **Product Intelligence**: Price tracking, brand analysis, winner score calculation
- **Advanced Web Scraper**: AI-powered URL-to-JSON extraction
- **Smart Classification**: Automatic product categorization and data normalization
- **Robots.txt Compliance**: Ethical scraping with domain adapters
- **Training Data Generation**: Scraped products for ML model training

### 🌐 Web Scraping & Data Extraction
- **AI Smart Scraper**: Advanced app4.py scraper with domain-specific adapters
- **Multiple Scraper Types**: Basic and advanced scraping options
- **Product Data Extraction**: Name, price, description, images, reviews
- **Review Analysis**: Sentiment analysis and rating extraction
- **Bulk Processing**: Mass URL processing and product creation
- **Data Validation**: Quality checks and duplicate detection

### 🔒 Security & Technical Features  
- **OAuth Management**: Secure token handling with automatic refresh
- **Access Control**: Role-based permissions for all models
- **Error Handling**: Comprehensive exception management
- **API Rate Limiting**: Respectful API usage patterns
- **Data Validation**: Input sanitization and validation
- **Audit Trail**: Complete activity logging

---

## 🏗️ Architecture & Data Models

### Core Models
- **`ecom.connector`**: Platform connections and OAuth management
- **`ecom.product`**: Product catalog with multi-platform sync
- **`ecom.order`**: Order management and status tracking
- **`ecom.dashboard`**: Analytics and KPI calculations
- **`ecom.sync.log`**: Synchronization history and error tracking

### AI & Intelligence Models
- **`ecom.ai.chatbot`**: AI chatbot sessions and conversations
- **`ecom.ai.chat.message`**: Individual chat messages and responses
- **`ecom.market.source`**: Market intelligence data sources
- **`ecom.market.product`**: Competitor product tracking
- **`ecom.web.scraper`**: Web scraping job management
- **`ecom.scraped.product`**: Scraped product data storage

### API Endpoints
- **Dashboard API**: `/ecommerce/dashboard/data`, `/ecommerce/dashboard/chart/<type>`
- **OAuth Callbacks**: `/youcan/oauth/callback`
- **Scraper API**: `/ecommerce_connector/scraper/start`
- **Training API**: `/ecommerce_connector/training/publish_shopify`, `/ecommerce_connector/training/publish_youcan`

---

## 🚀 Installation & Setup

### System Requirements  
- **Odoo 17** (Community or Enterprise)
- **Python 3.10+**
- **PostgreSQL** (recommended database)

### Dependencies Installation
```bash
# Core ML and AI dependencies
pip install scikit-learn sentence-transformers tensorflow

# Web scraping and data processing
pip install playwright beautifulsoup4 lxml selectolax trafilatura
pip install pandas pillow langdetect textblob requests numpy

# Install Playwright browsers (first time only)
python -m playwright install

# Optional: For advanced image processing
pip install opencv-python Pillow

# Optional: For enhanced NLP
pip install spacy
python -m spacy download en_core_web_sm
```

### Module Installation
1. **Download/Clone** the module to your Odoo addons directory
2. **Update Apps List** in Odoo
3. **Install** the "E-commerce AI Connector" module
4. **Configure** your platform connections

---

## ⚙️ Configuration & Usage

### Platform Setup

#### Shopify Configuration
1. Create a Shopify app in your Partner Dashboard
2. Configure OAuth redirect URL: `https://yourdomain.com/youcan/oauth/callback`
3. Add required scopes: `read_products`, `write_products`, `read_orders`, `write_orders`
4. Enter API credentials in Odoo connector form

#### YouCan Configuration  
1. Register your application in YouCan Developer Portal
2. Configure OAuth settings with proper redirect URLs
3. Set up webhook endpoints for real-time sync
4. Enter API credentials and test connection

### Web Scraping Setup
1. **Configure Scraper**: Choose between basic and advanced (app4.py) scrapers
2. **Set URLs**: Add target e-commerce URLs for product extraction
3. **Configure Options**: Enable robots.txt compliance, set delays
4. **Start Scraping**: Monitor progress and review extracted data
5. **Create Products**: Convert scraped data to Odoo products

### AI Chatbot Configuration
1. **Language Setup**: Configure supported languages (EN, FR, AR)
2. **Training Data**: Use scraped products for ML model training
3. **Intent Configuration**: Customize business query patterns
4. **Session Management**: Configure conversation history retention

---

## 📱 User Interface Features

### Product Management
- **Kanban View**: Visual product cards with images and key metrics
- **Advanced Search**: Filter by platform, price range, date, connector
- **Bulk Operations**: Mass product creation and updates
- **Color-coded Status**: Visual indicators for product status and pricing

### Order Management  
- **Comprehensive Views**: Form, tree, and search views for orders
- **Status Tracking**: Real-time order status updates
- **Customer Information**: Integrated customer data management
- **Financial Metrics**: Order totals, taxes, and payment tracking

### Analytics Dashboard
- **Interactive Charts**: Revenue, orders, and performance metrics
- **KPI Cards**: Key business indicators at a glance
- **Filtering Options**: Date ranges, platforms, and custom filters
- **Export Capabilities**: Data export for external analysis

### Web Scraper Interface
- **Job Management**: Create, monitor, and manage scraping jobs
- **Progress Tracking**: Real-time scraping progress and status
- **Data Preview**: Review scraped data before product creation
- **Error Handling**: Clear error messages and resolution guidance

---

## 🧪 Testing & Quality Assurance

### Test Coverage
- **Webhook Testing**: Comprehensive tests for Shopify and YouCan webhooks
- **Image Upload Testing**: Shopify product creation with image handling
- **OAuth Flow Testing**: Complete authentication flow validation
- **API Integration Testing**: Platform API interaction tests
- **Data Sync Testing**: Synchronization accuracy and error handling

### Quality Features
- **Error Logging**: Comprehensive error tracking and reporting
- **Data Validation**: Input validation and sanitization
- **Performance Monitoring**: Sync performance and optimization
- **Security Testing**: OAuth security and data protection

---

## 🔧 Advanced Features

### Automation & Scheduling
- **Cron Jobs**: Automated product sync (5 min), order sync (10 min)
- **OAuth Refresh**: Automatic token refresh (3 days)
- **Webhook Processing**: Real-time event handling
- **Batch Processing**: Efficient bulk operations

### Market Intelligence
- **Competitor Monitoring**: Track competitor products and pricing
- **Market Analysis**: Identify trends and opportunities
- **Price Intelligence**: Automated price comparison and alerts
- **Product Research**: Discover new products and categories

### AI & Machine Learning
- **Product Classification**: Automatic product categorization
- **Sentiment Analysis**: Review and feedback analysis
- **Predictive Analytics**: Sales forecasting and trend prediction
- **Natural Language Queries**: Business intelligence through chat

---

## 🛠️ Development & Customization

### Module Structure
```
ecom_ai_odoo/
├── models/           # Data models and business logic
├── controllers/      # Web controllers and API endpoints  
├── views/           # XML views and UI definitions
├── static/          # Frontend assets (JS, CSS, HTML)
├── data/            # Configuration data and cron jobs
├── security/        # Access rights and permissions
├── tests/           # Unit and integration tests
├── app4.py          # Advanced AI scraper
└── __manifest__.py  # Module manifest
```

### Customization Options
- **Custom Scrapers**: Add new scraping adapters
- **Platform Extensions**: Support for additional e-commerce platforms
- **AI Model Training**: Custom ML models for specific use cases
- **Dashboard Widgets**: Custom analytics and KPI widgets
- **Workflow Automation**: Custom business process automation

---

## 📈 Performance & Scalability

### Optimization Features
- **Efficient Sync**: Incremental updates and change detection
- **Caching**: Smart caching for improved performance
- **Batch Processing**: Optimized bulk operations
- **Database Indexing**: Optimized database queries
- **API Rate Limiting**: Respectful API usage patterns

### Monitoring & Maintenance
- **Sync Logs**: Detailed operation logs and error tracking
- **Performance Metrics**: Sync duration and success rates
- **Health Checks**: System status monitoring
- **Automated Cleanup**: Log rotation and data archival

---

## 🤝 Support & Community

### Documentation
- **API Documentation**: Complete API reference
- **User Guides**: Step-by-step setup and usage guides
- **Developer Documentation**: Technical implementation details
- **Troubleshooting**: Common issues and solutions

### Getting Help
- **Issue Tracking**: GitHub issues for bug reports
- **Feature Requests**: Community-driven feature development
- **Community Forum**: User discussions and support
- **Professional Support**: Enterprise support options

---

## 📄 License & Legal

This module is released under the **LGPL-3** license. See LICENSE file for details.

### Third-party Libraries
- Chart.js (MIT License)
- TensorFlow (Apache 2.0)
- Playwright (Apache 2.0)
- BeautifulSoup4 (MIT License)
- Scikit-learn (BSD License)

---

## 🔄 Version History & Roadmap

### Current Version: 1.0.0
- Multi-platform integration (Shopify, YouCan)
- AI-powered chatbot and analytics
- Advanced web scraping capabilities
- Market intelligence features
- Comprehensive testing suite

### Upcoming Features
- **Additional Platforms**: WooCommerce, Magento, Amazon
- **Enhanced AI**: GPT integration and advanced NLP
- **Mobile App**: Dedicated mobile application
- **Advanced Analytics**: Predictive analytics and forecasting
- **API Marketplace**: Third-party integrations and extensions

