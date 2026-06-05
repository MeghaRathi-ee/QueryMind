# Business glossary — maps domain terms to SQL definitions
# This is what lets the system understand "revenue", "churn", "AOV" etc.

GLOSSARY = [
    {
        "term": "revenue",
        "definition": "Total money earned from orders",
        "sql": "SUM(order_payments.payment_value) or SUM(order_items.price + order_items.freight_value)",
        "tables": ["order_payments", "order_items"]
    },
    {
        "term": "AOV",
        "definition": "Average Order Value — average amount spent per order",
        "sql": "AVG(payment_value) FROM order_payments",
        "tables": ["order_payments"]
    },
    {
        "term": "churn",
        "definition": "Customers who have not placed any order in the last 90 days",
        "sql": "customers WHERE customer_id NOT IN (SELECT customer_id FROM orders WHERE CAST(order_purchase_timestamp AS TIMESTAMP) > NOW() - INTERVAL '90 days')",
        "tables": ["customers", "orders"]
    },
    {
        "term": "repeat customers",
        "definition": "Customers who have placed more than one order",
        "sql": "SELECT customer_unique_id FROM customers JOIN orders ON customers.customer_id = orders.customer_id GROUP BY customer_unique_id HAVING COUNT(order_id) > 1",
        "tables": ["customers", "orders"]
    },
    {
        "term": "delivery time",
        "definition": "Number of days between order purchase and delivery to customer",
        "sql": "CAST(order_delivered_customer_date AS TIMESTAMP) - CAST(order_purchase_timestamp AS TIMESTAMP)",
        "tables": ["orders"]
    },
    {
        "term": "late delivery",
        "definition": "Orders delivered after the estimated delivery date",
        "sql": "WHERE CAST(order_delivered_customer_date AS TIMESTAMP) > CAST(order_estimated_delivery_date AS TIMESTAMP)",
        "tables": ["orders"]
    },
    {
        "term": "best customers",
        "definition": "Customers ranked by total amount spent",
        "sql": "JOIN orders ON customers.customer_id = orders.customer_id JOIN order_payments ON orders.order_id = order_payments.order_id GROUP BY customer_unique_id ORDER BY SUM(payment_value) DESC",
        "tables": ["customers", "orders", "order_payments"]
    },
    {
        "term": "top sellers",
        "definition": "Sellers ranked by total revenue generated",
        "sql": "SELECT seller_id, SUM(price) FROM order_items GROUP BY seller_id ORDER BY SUM(price) DESC",
        "tables": ["order_items", "sellers"]
    },
    {
        "term": "cancellation rate",
        "definition": "Percentage of orders that were cancelled",
        "sql": "SELECT COUNT(*) FILTER (WHERE order_status = 'canceled') * 100.0 / COUNT(*) FROM orders",
        "tables": ["orders"]
    },
    {
        "term": "satisfaction score",
        "definition": "Average review score given by customers",
        "sql": "SELECT AVG(review_score) FROM order_reviews",
        "tables": ["order_reviews"]
    },
]