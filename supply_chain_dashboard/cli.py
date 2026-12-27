"""Command line interface.

  python -m supply_chain_dashboard generate   # regenerate sample CSVs
  python -m supply_chain_dashboard build      # build dashboard.html
  python -m supply_chain_dashboard report     # print KPI report
  python -m supply_chain_dashboard alerts     # export low-stock alerts to CSV
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from . import analytics, dashboard, generate_data

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="supply_chain_dashboard")
    parser.add_argument("command", choices=["generate", "build", "report", "alerts"])
    parser.add_argument("--data", type=Path, default=DATA_DIR)
    parser.add_argument("--out", type=Path,
                        help="Output file for build (dashboard.html) or alerts (low_stock_alerts.csv)")
    args = parser.parse_args(argv)

    if args.command == "generate":
        counts = generate_data.generate(args.data)
        for name, n in counts.items():
            print(f"{name}: {n} rows")
        return 0

    conn = analytics.load_db(args.data)
    if args.command == "build":
        path = dashboard.build_dashboard(conn, args.out or ROOT / "dashboard.html")
        print(f"Dashboard written to {path}")
        return 0

    if args.command == "alerts":
        path = args.out or ROOT / "low_stock_alerts.csv"
        # SQLite LIMIT -1 returns every alert, including those beyond the dashboard preview.
        alerts = analytics.low_stock_alerts(conn, limit=-1)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=[
                "product_name", "warehouse_region", "stock_on_hand", "reorder_level",
            ])
            writer.writeheader()
            writer.writerows(alerts)
        print(f"{len(alerts)} low-stock alerts written to {path}")
        return 0

    k = analytics.compute_kpis(conn)
    print("Supply chain KPI report (fictional sample data)")
    print(f"  Total revenue        : ₹{k.total_revenue:,.0f}")
    print(f"  Orders               : {k.total_orders}")
    print(f"  Units sold           : {k.units_sold}")
    print(f"  Avg delivery days    : {k.avg_delivery_days}")
    print(f"  On-time delivery     : {k.on_time_pct}%")
    print(f"  Stock-outs           : {k.stock_outs}")
    print(f"  Low-stock rows       : {k.low_stock_rows}")
    print(f"  Inventory turnover   : {k.inventory_turnover}x")
    print(f"  Return rate          : {k.return_rate_pct}%")
    print("\nSupplier scorecard:")
    for s in analytics.supplier_scorecard(conn):
        print(f"  {s['supplier']:<26} orders={s['orders']:<4} "
              f"lead={s['avg_lead_days']}d on-time={s['on_time_pct']}% "
              f"defects={s['defect_rate_pct']}%")
    print("\nLow-stock alerts:")
    for a in analytics.low_stock_alerts(conn, limit=5):
        print(f"  {a['product_name']:<22} {a['warehouse_region']:<8} "
              f"stock={a['stock_on_hand']} reorder={a['reorder_level']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
