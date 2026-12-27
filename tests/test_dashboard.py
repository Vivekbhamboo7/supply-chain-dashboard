import csv
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from supply_chain_dashboard import analytics, cli, dashboard, generate_data

ROOT = Path(__file__).resolve().parent.parent


def tiny_db() -> sqlite3.Connection:
    """Hand-built fixture with known KPI answers."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    for table, cols in analytics.TABLES.items():
        defs = ", ".join(
            f"{c} {'REAL' if c in analytics.NUMERIC else 'TEXT'}"
            for c in cols)
        conn.execute(f"CREATE TABLE {table} ({defs})")
    conn.executemany("INSERT INTO products VALUES (?,?,?,?,?)", [
        ("P1", "Mouse", "Electronics", 1000, 10),
        ("P2", "Chair", "Furniture", 5000, 5),
    ])
    conn.executemany("INSERT INTO suppliers VALUES (?,?,?,?)", [
        ("S1", "Fast Supplier", "North", 3),
        ("S2", "Slow Supplier", "East", 9),
    ])
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?)", [
        ("O1", "2025-01-10", "P1", "S1", "North", 2, 1000, 2000, "Delivered"),
        ("O2", "2025-01-20", "P2", "S2", "East", 1, 5000, 5000, "Delivered"),
        ("O3", "2025-02-05", "P1", "S1", "North", 3, 1000, 3000, "Returned"),
        ("O4", "2025-02-15", "P1", "S1", "South", 1, 1000, 1000, "Delivered"),
    ])
    conn.executemany("INSERT INTO shipments VALUES (?,?,?,?,?,?,?)", [
        ("SH1", "O1", "2025-01-11", "2025-01-13", "2025-01-14", "SwiftLog", 0),
        ("SH2", "O2", "2025-01-21", "2025-01-30", "2025-01-28", "RoadRunner", 1),
        ("SH3", "O3", "2025-02-06", "2025-02-08", "2025-02-09", "SwiftLog", 0),
        ("SH4", "O4", "2025-02-16", "2025-02-18", "2025-02-19", "SwiftLog", 0),
    ])
    conn.executemany("INSERT INTO inventory VALUES (?,?,?,?,?)", [
        ("P1", "North", 0, 10, "2025-02-01"),
        ("P1", "South", 50, 10, "2025-02-01"),
        ("P2", "East", 3, 5, "2025-02-01"),
        ("P2", "West", 20, 5, "2025-02-01"),
    ])
    conn.commit()
    return conn


class KpiTests(unittest.TestCase):
    def setUp(self):
        self.conn = tiny_db()
        self.k = analytics.compute_kpis(self.conn)

    def test_revenue_excludes_returns(self):
        self.assertEqual(self.k.total_revenue, 8000)
        self.assertEqual(self.k.total_orders, 3)
        self.assertEqual(self.k.units_sold, 4)

    def test_return_rate(self):
        self.assertEqual(self.k.return_rate_pct, 25.0)

    def test_on_time_and_delivery_days(self):
        # 3 of 4 shipments on/before promised date.
        self.assertEqual(self.k.on_time_pct, 75.0)
        self.assertAlmostEqual(self.k.avg_delivery_days, 3.75)

    def test_stock_outs_and_low_stock(self):
        self.assertEqual(self.k.stock_outs, 1)
        self.assertEqual(self.k.low_stock_rows, 2)

    def test_inventory_turnover(self):
        # units 4 / avg stock ((0+50+3+20)/4 = 18.25)
        self.assertAlmostEqual(self.k.inventory_turnover, 0.22)


class BreakdownTests(unittest.TestCase):
    def setUp(self):
        self.conn = tiny_db()

    def test_revenue_by_month(self):
        self.assertEqual(analytics.revenue_by_month(self.conn),
                         [("2025-01", 7000), ("2025-02", 1000)])

    def test_revenue_by_category_and_region(self):
        self.assertEqual(analytics.revenue_by(self.conn, "category"),
                         [("Furniture", 5000), ("Electronics", 3000)])
        self.assertEqual(analytics.revenue_by(self.conn, "region"),
                         [("East", 5000), ("North", 2000), ("South", 1000)])

    def test_revenue_by_bad_dimension(self):
        with self.assertRaises(ValueError):
            analytics.revenue_by(self.conn, "carrier")

    def test_top_products(self):
        top = analytics.top_products(self.conn, limit=1)
        self.assertEqual(top[0]["product_name"], "Chair")
        self.assertEqual(top[0]["revenue"], 5000)


class ScorecardAndAlertsTests(unittest.TestCase):
    def setUp(self):
        self.conn = tiny_db()

    def test_supplier_scorecard(self):
        card = {s["supplier"]: s
                for s in analytics.supplier_scorecard(self.conn)}
        self.assertEqual(card["Fast Supplier"]["orders"], 2)
        self.assertEqual(card["Fast Supplier"]["on_time_pct"], 100.0)
        self.assertEqual(card["Fast Supplier"]["defect_rate_pct"], 0.0)
        self.assertEqual(card["Slow Supplier"]["on_time_pct"], 0.0)
        self.assertEqual(card["Slow Supplier"]["defect_rate_pct"], 100.0)
        self.assertGreater(card["Slow Supplier"]["avg_lead_days"],
                           card["Fast Supplier"]["avg_lead_days"])

    def test_low_stock_alerts_sorted_by_shortfall(self):
        alerts = analytics.low_stock_alerts(self.conn)
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[0]["product_name"], "Mouse")  # shortfall 10
        self.assertEqual(alerts[0]["stock_on_hand"], 0)

    def test_product_availability(self):
        avail = {a["product_name"]: a
                 for a in analytics.product_availability(self.conn)}
        self.assertEqual(avail["Mouse"]["total_stock"], 50)
        self.assertEqual(avail["Mouse"]["warehouses_out"], 1)


class AlertExportTests(unittest.TestCase):
    header = ["product_name", "warehouse_region", "stock_on_hand", "reorder_level"]

    def setUp(self):
        self.conn = tiny_db()
        self.addCleanup(self.conn.close)

    def export(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                analytics, "load_db", return_value=self.conn):
            out = Path(tmp) / "exports" / "alerts.csv"
            self.assertEqual(cli.main(["alerts", "--out", str(out)]), 0)
            with out.open(newline="", encoding="utf-8") as fh:
                return list(csv.reader(fh))

    def test_export_includes_all_alerts_in_shortfall_order(self):
        self.conn.execute("UPDATE products SET product_name = ? WHERE product_id = 'P1'",
                          ('Mouse, "Café"',))
        self.conn.executemany("INSERT INTO inventory VALUES (?,?,?,?,?)", [
            ("P2", f"Store {n}", 4, 5, "2025-02-01") for n in range(9)
        ])
        rows = self.export()
        self.assertEqual(rows[0], self.header)
        self.assertEqual(rows[1], ['Mouse, "Café"', "North", "0", "10"])
        self.assertEqual(rows[2], ["Chair", "East", "3", "5"])
        self.assertCountEqual(rows[3:], [
            ["Chair", f"Store {n}", "4", "5"] for n in range(9)
        ])

    def test_export_at_reorder_level_has_only_the_header(self):
        self.conn.execute("UPDATE inventory SET stock_on_hand = reorder_level")
        self.assertEqual(self.export(), [self.header])


class DashboardAndDataTests(unittest.TestCase):
    def test_dashboard_html_contains_kpis(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dashboard.html"
            dashboard.build_dashboard(tiny_db(), out)
            page = out.read_text(encoding="utf-8")
        self.assertIn("Supply Chain Management Analytical Dashboard", page)
        self.assertIn("₹8,000", page)          # total revenue KPI
        self.assertIn("75.0%", page)           # on-time KPI
        self.assertIn("Supplier scorecard", page)
        self.assertIn("Low-stock alerts", page)
        self.assertNotIn("<script src", page)  # no external JS

    def test_generator_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            counts_a = generate_data.generate(a)
            counts_b = generate_data.generate(b)
            self.assertEqual(counts_a, counts_b)
            self.assertEqual((a / "orders.csv").read_bytes(),
                             (b / "orders.csv").read_bytes())

    def test_committed_data_loads_and_kpis_positive(self):
        conn = analytics.load_db(ROOT / "data")
        k = analytics.compute_kpis(conn)
        self.assertGreater(k.total_revenue, 0)
        self.assertGreater(k.total_orders, 100)
        self.assertTrue(0 <= k.on_time_pct <= 100)
        # Breakdowns must reconcile with the headline revenue.
        by_region = sum(v for _, v in analytics.revenue_by(conn, "region"))
        self.assertAlmostEqual(by_region, k.total_revenue)


if __name__ == "__main__":
    unittest.main()
