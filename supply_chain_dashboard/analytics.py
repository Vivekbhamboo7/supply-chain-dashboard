"""Supply-chain analytics: KPIs, breakdowns, supplier scorecard, alerts.

Pure standard library. Data is loaded from CSVs into an in-memory SQLite
database so the analytical queries in ``sql/queries.sql`` are the same
queries that produce the dashboard numbers.
"""
from __future__ import annotations

import csv
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

TABLES = {
    "products": ["product_id", "product_name", "category", "unit_price",
                 "reorder_level"],
    "suppliers": ["supplier_id", "supplier_name", "region",
                  "base_lead_time_days"],
    "orders": ["order_id", "order_date", "product_id", "supplier_id",
               "region", "quantity", "unit_price", "revenue", "status"],
    "shipments": ["shipment_id", "order_id", "ship_date", "delivery_date",
                  "promised_date", "carrier", "defective_units"],
    "inventory": ["product_id", "warehouse_region", "stock_on_hand",
                  "reorder_level", "last_restock_date"],
}
NUMERIC = {"unit_price", "reorder_level", "base_lead_time_days", "quantity",
           "revenue", "defective_units", "stock_on_hand"}


def load_db(data_dir: Path) -> sqlite3.Connection:
    """Load the committed CSVs into an in-memory SQLite database."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    for table, columns in TABLES.items():
        defs = ", ".join(
            f"{c} {'REAL' if c in NUMERIC else 'TEXT'}" for c in columns)
        conn.execute(f"CREATE TABLE {table} ({defs})")
        path = data_dir / f"{table}.csv"
        with path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        conn.executemany(
            f"INSERT INTO {table} VALUES ({', '.join('?' * len(columns))})",
            [[row[c] for c in columns] for row in rows])
    conn.commit()
    return conn


@dataclass
class Kpis:
    total_revenue: float
    total_orders: int
    units_sold: int
    avg_delivery_days: float
    on_time_pct: float
    stock_outs: int
    low_stock_rows: int
    inventory_turnover: float
    return_rate_pct: float


def compute_kpis(conn: sqlite3.Connection) -> Kpis:
    row = conn.execute("""
        SELECT COALESCE(SUM(revenue),0), COUNT(*), COALESCE(SUM(quantity),0)
        FROM orders WHERE status != 'Returned'""").fetchone()
    total_revenue, total_orders, units_sold = row[0], row[1], int(row[2])

    ship = conn.execute("""
        SELECT AVG(julianday(delivery_date) - julianday(ship_date)),
               AVG(CASE WHEN delivery_date <= promised_date THEN 1.0
                        ELSE 0.0 END)
        FROM shipments""").fetchone()
    avg_delivery = round(ship[0] or 0.0, 2)
    on_time = round((ship[1] or 0.0) * 100, 1)

    stock_outs = conn.execute(
        "SELECT COUNT(*) FROM inventory WHERE stock_on_hand = 0"
    ).fetchone()[0]
    low_stock = conn.execute(
        "SELECT COUNT(*) FROM inventory WHERE stock_on_hand < reorder_level"
    ).fetchone()[0]
    avg_inventory_units = conn.execute(
        "SELECT AVG(stock_on_hand) FROM inventory").fetchone()[0] or 0
    # Turnover = units sold / average units on hand (per warehouse row).
    turnover = round(units_sold / avg_inventory_units, 2) \
        if avg_inventory_units else 0.0

    total_all = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    returned = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE status = 'Returned'"
    ).fetchone()[0]
    return_rate = round(returned / total_all * 100, 1) if total_all else 0.0

    return Kpis(total_revenue=total_revenue, total_orders=total_orders,
                units_sold=units_sold, avg_delivery_days=avg_delivery,
                on_time_pct=on_time, stock_outs=stock_outs,
                low_stock_rows=low_stock, inventory_turnover=turnover,
                return_rate_pct=return_rate)


def revenue_by_month(conn: sqlite3.Connection) -> list[tuple[str, float]]:
    return [(r[0], r[1]) for r in conn.execute("""
        SELECT substr(order_date,1,7) AS month, SUM(revenue)
        FROM orders WHERE status != 'Returned'
        GROUP BY month ORDER BY month""")]


def revenue_by(conn: sqlite3.Connection, dimension: str) -> list[tuple[str, float]]:
    """Revenue by 'category' or 'region'."""
    if dimension == "category":
        sql = """SELECT p.category, SUM(o.revenue) FROM orders o
                 JOIN products p ON p.product_id = o.product_id
                 WHERE o.status != 'Returned'
                 GROUP BY p.category ORDER BY 2 DESC"""
    elif dimension == "region":
        sql = """SELECT region, SUM(revenue) FROM orders
                 WHERE status != 'Returned'
                 GROUP BY region ORDER BY 2 DESC"""
    else:
        raise ValueError(f"unknown dimension: {dimension}")
    return [(r[0], r[1]) for r in conn.execute(sql)]


def top_products(conn: sqlite3.Connection, limit: int = 5) -> list[dict]:
    return [dict(r) for r in conn.execute("""
        SELECT p.product_name, p.category, SUM(o.quantity) AS units,
               SUM(o.revenue) AS revenue
        FROM orders o JOIN products p ON p.product_id = o.product_id
        WHERE o.status != 'Returned'
        GROUP BY p.product_name, p.category
        ORDER BY revenue DESC LIMIT ?""", (limit,))]


def supplier_scorecard(conn: sqlite3.Connection) -> list[dict]:
    """Per-supplier lead time, on-time %, defect rate and revenue."""
    rows = []
    for r in conn.execute("""
        SELECT s.supplier_name,
               COUNT(DISTINCT o.order_id) AS orders,
               SUM(o.revenue) AS revenue,
               AVG(julianday(sh.delivery_date) - julianday(o.order_date))
                   AS avg_lead_days,
               AVG(CASE WHEN sh.delivery_date <= sh.promised_date
                        THEN 1.0 ELSE 0.0 END) AS on_time,
               SUM(sh.defective_units) AS defective,
               SUM(o.quantity) AS units
        FROM suppliers s
        JOIN orders o ON o.supplier_id = s.supplier_id
        JOIN shipments sh ON sh.order_id = o.order_id
        WHERE o.status != 'Returned'
        GROUP BY s.supplier_name
        ORDER BY revenue DESC"""):
        units = r["units"] or 0
        rows.append({
            "supplier": r["supplier_name"],
            "orders": r["orders"],
            "revenue": r["revenue"],
            "avg_lead_days": round(r["avg_lead_days"] or 0, 2),
            "on_time_pct": round((r["on_time"] or 0) * 100, 1),
            "defect_rate_pct": round((r["defective"] or 0) / units * 100, 2)
            if units else 0.0,
        })
    return rows


def low_stock_alerts(conn: sqlite3.Connection, limit: int = 10) -> list[dict]:
    return [dict(r) for r in conn.execute("""
        SELECT p.product_name, i.warehouse_region,
               CAST(i.stock_on_hand AS INTEGER) AS stock_on_hand,
               CAST(i.reorder_level AS INTEGER) AS reorder_level
        FROM inventory i JOIN products p ON p.product_id = i.product_id
        WHERE i.stock_on_hand < i.reorder_level
        ORDER BY (i.reorder_level - i.stock_on_hand) DESC LIMIT ?""",
        (limit,))]


def product_availability(conn: sqlite3.Connection) -> list[dict]:
    """Total stock per product and how many warehouses are stocked out."""
    return [dict(r) for r in conn.execute("""
        SELECT p.product_name, SUM(i.stock_on_hand) AS total_stock,
               SUM(CASE WHEN i.stock_on_hand = 0 THEN 1 ELSE 0 END)
                   AS warehouses_out
        FROM inventory i JOIN products p ON p.product_id = i.product_id
        GROUP BY p.product_name ORDER BY total_stock ASC""")]
