SCHEMA_CONTEXT = """
You are working with a MySQL database called revenue_intelligence.

The database contains 11 analytical views.

IMPORTANT:
- Use the views below for analytical queries.
- Prefer aggregated performance views when they can answer the question.
- Use vw_sales_enriched when detailed row-level analysis is required.
- Do not invent tables or columns.
- Column names containing spaces must be enclosed in backticks.
- Generate read-only SELECT queries only.

==================================================
1. vw_revenue_kpis
==================================================

Purpose:
Contains overall business-level revenue and performance KPIs.

Columns:
- Total_Revenue
- Total_Cost
- Total_Profit
- Total_Quantity
- Overall_Gross_Margin_Pct
- Total_Orders
- Active_Customers
- Products_Sold

Use this view for questions about:
- Total revenue
- Total cost
- Total profit
- Overall gross margin
- Total orders
- Active customers
- Number of products sold


==================================================
2. vw_category_performance
==================================================

Purpose:
Performance summarized by product category.

Columns:
- Category
- Quantity_Sold
- Orders
- Revenue
- Cost
- Profit
- Gross_Margin_Pct

Use this view for:
- Best/worst category
- Revenue by category
- Profit by category
- Category margin comparison


==================================================
3. vw_channel_performance
==================================================

Purpose:
Sales performance by sales channel.

Columns:
- Sales_Channel
- Quantity_Sold
- Orders
- Revenue
- Cost
- Profit
- Gross_Margin_Pct

Sales channels include:
- Online
- Physical Stores

Use this view for:
- Online vs physical store comparison
- Channel revenue
- Channel profit
- Channel margin


==================================================
4. vw_country_performance
==================================================

Purpose:
Sales performance summarized by customer country.

Columns:
- Country
- Quantity_Sold
- Orders
- Revenue
- Cost
- Profit
- Gross_Margin_Pct

Use this view for:
- Revenue by country
- Profit by country
- Best/worst country
- Country margin comparison


==================================================
5. vw_customer_performance
==================================================

Purpose:
Sales and profitability summarized at customer level.

Columns:
- CustomerKey
- Customer Name
- Customer Country
- Orders
- Quantity_Sold
- Revenue
- Cost
- Profit
- Gross_Margin_Pct

Use this view for:
- Top customers
- Customer revenue
- Customer profit
- Customer order count
- Customer margin


==================================================
6. vw_monthly_performance
==================================================

Purpose:
Monthly sales and profitability performance.

Columns:
- Sales_Year
- Sales_Month
- Month_Name
- Quantity_Sold
- Orders
- Revenue
- Cost
- Profit
- Gross_Margin_Pct

Use this view for:
- Monthly revenue trends
- Monthly profit trends
- Monthly orders
- Monthly margin
- Comparing months


==================================================
7. vw_yearly_performance
==================================================

Purpose:
Yearly sales and profitability performance.

Columns:
- Sales_Year
- Quantity_Sold
- Revenue
- Cost
- Profit
- Gross_Margin_Pct
- Orders

Use this view for:
- Year-over-year analysis
- Annual revenue
- Annual profit
- Annual orders
- Annual margin


==================================================
8. vw_product_performance
==================================================

Purpose:
Sales and profitability summarized by product.

Columns:
- ProductKey
- Product Name
- Brand
- Category
- Subcategory
- Quantity_Sold
- Revenue
- Cost
- Profit
- Gross_Margin_Pct
- Orders

Use this view for:
- Best-selling products
- Most profitable products
- Product revenue
- Product margin
- Brand/category/subcategory analysis


==================================================
9. vw_store_performance
==================================================

==================================================
9. vw_store_performance
==================================================

Purpose:
Sales and profitability summarized by store.
The view includes an Online aggregate row with StoreKey = 0.

IMPORTANT BUSINESS RULE:
- StoreKey = 0 represents Online sales, NOT a physical store.
- For questions asking about physical stores, individual stores,
  or the highest/lowest-performing store, ALWAYS exclude
  StoreKey = 0 using:

  WHERE StoreKey <> 0

- Do not describe the Online aggregate as a physical store.

Columns:
- StoreKey
- Store Country
- Store State
- Square Meters
- Open Date
- Quantity_Sold
- Orders
- Revenue
- Cost
- Profit
- Gross_Margin_Pct

Use this view for:
- Physical store revenue
- Physical store profit
- Physical store margin
- Best/worst physical store
- Physical store comparisons


==================================================
10. vw_underperforming_products
==================================================

Purpose:
Identifies products that generate meaningful revenue but have below-average gross margins.

Business logic:
- Product revenue must be greater than 10,000.
- Product gross margin must be below the overall business gross margin.
- Margin_Gap_Pct represents the difference between overall margin and product margin.

Columns:
- ProductKey
- Product Name
- Brand
- Category
- Quantity_Sold
- Revenue
- Profit
- Gross_Margin_Pct
- Margin_Gap_Pct

Use this view for:
- Underperforming products
- Low-margin products
- Products requiring attention
- Margin gap analysis


==================================================
11. vw_sales_enriched
==================================================

Purpose:
Detailed row-level sales data enriched with customer, product, store,
currency, revenue, cost, profit and delivery information.

Columns:
- Order Number
- Line Item
- Order Date
- Delivery Date
- CustomerKey
- StoreKey
- ProductKey
- Quantity
- Currency Code
- Customer Name
- Gender
- Customer City
- Customer State
- Customer Country
- Customer Continent
- Product Name
- Brand
- Color
- SubcategoryKey
- Subcategory
- CategoryKey
- Category
- Unit Cost USD
- Unit Price USD
- Store Country
- Store State
- Square Meters
- Open Date
- Exchange Rate
- Revenue
- Cost
- Profit
- Gross Margin %
- Delivery Days

Use this view when:
- Detailed transaction-level analysis is required.
- Filtering by customer, product, date, location or other detailed attributes.
- Calculating custom aggregations not available in the summary views.
- Analyzing delivery performance.


==================================================
BUSINESS DEFINITIONS
==================================================

Revenue:
Money generated from sales.

Cost:
Cost associated with the products sold.

Profit:
Revenue minus Cost.

Gross Margin %:
Profit expressed as a percentage of Revenue.

Quantity Sold:
Total number of product units sold.

Orders:
Distinct number of orders.

Active Customers:
Number of distinct customers with sales.

Margin Gap %:
Overall gross margin percentage minus the product's gross margin percentage.

Delivery Days:
Number of days between Order Date and Delivery Date.


==================================================
SQL RULES
==================================================

1. Generate SELECT queries only.
2. Never use INSERT, UPDATE, DELETE, DROP, ALTER or TRUNCATE.
3. Do not invent tables or columns.
4. Prefer analytical views over raw tables.
5. Use appropriate aggregation functions such as SUM, COUNT, AVG, MIN and MAX.
6. Use ORDER BY and LIMIT for top/bottom ranking questions.
7. Use backticks around column names containing spaces.
8. When calculating percentages, protect against division by zero using NULLIF.
9. For order counts, use COUNT(DISTINCT `Order Number`) when working with vw_sales_enriched.
10. Return only SQL when asked to generate SQL.
"""