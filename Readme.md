# 🛒 Odoo 17 E-commerce Connector  

<p align="center">
  <img src="docs/dashboard.png" alt="Dashboard Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/orders.png" alt="Dashboard Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/products.png" alt="Dashboard Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/connector.png" alt="Dashboard Screenshot" width="600"/>
</p>
<p align="center">
  <img src="docs/chatbot.png" alt="Dashboard Screenshot" width="600"/>
</p>

## 📌 Overview  
**Odoo 17 E-commerce Connector** is a multi-channel integration module that connects Odoo with leading e-commerce platforms such as **YouCan** and **Shopify**.  
It centralizes product, order, and customer management in Odoo while providing **real-time sync**, **analytics dashboards**, and **AI-powered insights**.  

---

## ✨ Features  

### 🔗 Multi-Platform Integration  
- Shopify integration (OAuth v2, permanent tokens)  
- YouCan integration (OAuth v2 with automatic refresh)  
- Support for multiple connectors per Odoo instance  

### 🔄 Data Synchronization  
- Import products, orders, and customers into Odoo  
- Automatic scheduled sync (cron jobs every 5–10 minutes)  
- Webhook support for real-time updates  
- Sync logs with error handling  

### 📊 Advanced Analytics Dashboard  
- KPIs: total orders, revenue, AOV, conversion rate  
- Order distribution by status (pending, completed, cancelled)  
- Growth metrics and platform comparison  
- Interactive charts powered by **Chart.js**  

### 🤖 AI-Powered Features  
- TensorFlow-based chatbot for analytics  
- NLP for natural business queries (English, French, Arabic/Darija)  
- Intent recognition and entity extraction  
- Conversation history management  

### 🔒 Technical Features  
- Secure OAuth management with automatic refresh  
- Structured data models (`ecom.connector`, `ecom.product`, `ecom.order`, `ecom.dashboard`, `ecom.ai.chatbot`, `ecom.sync.log`)  
- Error logging & monitoring  

---

## 🚀 Installation  

### Requirements  
- Odoo 17  
- Python 3.10+  
- Dependencies:  
  ```bash
  pip install tensorflow numpy requests textblob langdetect
