-- Analytical queries behind the Supply Chain Dashboard (SQLite dialect).
-- analytics.py loads data/*.csv into these tables and runs equivalents
-- of the queries below. Returned orders are excluded from revenue KPIs.

-- Q1. Headline KPIs: revenue, orders, units sold
SELECT SUM(revenue) AS total_revenue, COUNT(*) AS orders,
       SUM(quantity) AS units_sold
FROM orders
WHERE status != 'Returned';

-- Q2. Average delivery time and on-time percentage
SELECT AVG(julianday(delivery_date) - julianday(ship_date))
           AS avg_delivery_days,
       AVG(CASE WHEN delivery_date <= promised_date THEN 1.0 ELSE 0.0 END)
           * 100 AS on_time_pct
FROM shipments;

-- Q3. Revenue by month (trend)
SELECT substr(order_date, 1, 7) AS month, SUM(revenue) AS revenue
FROM orders
WHERE status != 'Returned'
GROUP BY month
ORDER BY month;

-- Q4. Revenue by product category
SELECT p.category, SUM(o.revenue) AS revenue
FROM orders o
JOIN products p ON p.product_id = o.product_id
WHERE o.status != 'Returned'
GROUP BY p.category
ORDER BY revenue DESC;

-- Q5. Revenue by region
SELECT region, SUM(revenue) AS revenue
FROM orders
WHERE status != 'Returned'
GROUP BY region
ORDER BY revenue DESC;

-- Q6. Top products by revenue
SELECT p.product_name, p.category, SUM(o.quantity) AS units,
       SUM(o.revenue) AS revenue
FROM orders o
JOIN products p ON p.product_id = o.product_id
WHERE o.status != 'Returned'
GROUP BY p.product_name, p.category
ORDER BY revenue DESC
LIMIT 5;

-- Q7. Supplier scorecard: lead time, on-time %, defect rate
SELECT s.supplier_name,
       COUNT(DISTINCT o.order_id) AS orders,
       SUM(o.revenue) AS revenue,
       AVG(julianday(sh.delivery_date) - julianday(o.order_date))
           AS avg_lead_days,
       AVG(CASE WHEN sh.delivery_date <= sh.promised_date
                THEN 1.0 ELSE 0.0 END) * 100 AS on_time_pct,
       SUM(sh.defective_units) * 100.0 / SUM(o.quantity)
           AS defect_rate_pct
FROM suppliers s
JOIN orders o ON o.supplier_id = s.supplier_id
JOIN shipments sh ON sh.order_id = o.order_id
WHERE o.status != 'Returned'
GROUP BY s.supplier_name
ORDER BY revenue DESC;

-- Q8. Low-stock alerts: below reorder level, worst shortfall first
SELECT p.product_name, i.warehouse_region, i.stock_on_hand,
       i.reorder_level
FROM inventory i
JOIN products p ON p.product_id = i.product_id
WHERE i.stock_on_hand < i.reorder_level
ORDER BY (i.reorder_level - i.stock_on_hand) DESC
LIMIT 10;

-- Q9. Stock-outs and product availability per warehouse network
SELECT p.product_name, SUM(i.stock_on_hand) AS total_stock,
       SUM(CASE WHEN i.stock_on_hand = 0 THEN 1 ELSE 0 END)
           AS warehouses_out
FROM inventory i
JOIN products p ON p.product_id = i.product_id
GROUP BY p.product_name
ORDER BY total_stock ASC;

-- Q10. Return rate
SELECT SUM(CASE WHEN status = 'Returned' THEN 1 ELSE 0 END) * 100.0
           / COUNT(*) AS return_rate_pct
FROM orders;
