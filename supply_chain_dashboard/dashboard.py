"""Self-contained HTML dashboard generation (inline CSS + SVG charts).

No external JavaScript or CSS libraries: the output is a single HTML file
that can be opened in any browser or attached to an email.
"""
from __future__ import annotations

import html
import sqlite3
from pathlib import Path

from . import analytics


def _inr(value: float) -> str:
    return f"₹{value:,.0f}"


def _bar_chart(title: str, pairs: list[tuple[str, float]],
               money: bool = True) -> str:
    if not pairs:
        return f"<section><h2>{html.escape(title)}</h2><p>No data.</p></section>"
    peak = max(v for _, v in pairs) or 1
    bars = []
    for label, value in pairs:
        width = max(2, round(value / peak * 100))
        shown = _inr(value) if money else f"{value:,.0f}"
        bars.append(
            f'<div class="bar-row"><span class="bar-label">'
            f'{html.escape(str(label))}</span>'
            f'<span class="bar-track"><span class="bar" '
            f'style="width:{width}%"></span></span>'
            f'<span class="bar-value">{shown}</span></div>')
    return (f"<section><h2>{html.escape(title)}</h2>"
            + "".join(bars) + "</section>")


def _table(title: str, headers: list[str], rows: list[list]) -> str:
    head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in row)
        + "</tr>" for row in rows)
    return (f"<section><h2>{html.escape(title)}</h2><table>"
            f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody>"
            f"</table></section>")


CSS = """
body{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:0;background:#f4f6f8;color:#17202a}
header{background:#14532d;color:#fff;padding:24px 32px}
header h1{margin:0 0 4px;font-size:26px} header p{margin:0;opacity:.85}
main{max-width:1080px;margin:24px auto;padding:0 16px 40px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.kpi{background:#fff;border-radius:10px;padding:16px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.kpi .label{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#5b6b7a}
.kpi .value{font-size:24px;font-weight:700;margin-top:4px}
section{background:#fff;border-radius:10px;padding:20px;margin-top:16px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
section h2{margin:0 0 14px;font-size:17px}
.bar-row{display:flex;align-items:center;gap:10px;margin:6px 0}
.bar-label{width:110px;font-size:13px;text-align:right}
.bar-track{flex:1;background:#e8edf1;border-radius:4px;height:18px}
.bar{display:block;height:18px;background:#1d9e75;border-radius:4px}
.bar-value{width:110px;font-size:13px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:8px;border-bottom:1px solid #e8edf1}
th{color:#5b6b7a;font-weight:600}
footer{color:#5b6b7a;font-size:12px;text-align:center;padding:16px}
"""


def build_dashboard(conn: sqlite3.Connection, out_path: Path) -> Path:
    k = analytics.compute_kpis(conn)
    kpi_cards = [
        ("Total revenue", _inr(k.total_revenue)),
        ("Orders", f"{k.total_orders:,}"),
        ("Units sold", f"{k.units_sold:,}"),
        ("Avg delivery days", f"{k.avg_delivery_days}"),
        ("On-time delivery", f"{k.on_time_pct}%"),
        ("Stock-outs", f"{k.stock_outs}"),
        ("Inventory turnover", f"{k.inventory_turnover}×"),
        ("Return rate", f"{k.return_rate_pct}%"),
    ]
    cards = "".join(
        f'<div class="kpi"><div class="label">{html.escape(label)}</div>'
        f'<div class="value">{html.escape(value)}</div></div>'
        for label, value in kpi_cards)

    scorecard = analytics.supplier_scorecard(conn)
    alerts = analytics.low_stock_alerts(conn)
    top = analytics.top_products(conn)

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Supply Chain Management Analytical Dashboard</title>
<style>{CSS}</style></head><body>
<header><h1>Supply Chain Management Analytical Dashboard</h1>
<p>Sales, inventory, shipping and supplier performance — fictional sample data</p></header>
<main>
<div class="kpis">{cards}</div>
{_bar_chart("Revenue by month", analytics.revenue_by_month(conn))}
{_bar_chart("Revenue by category", analytics.revenue_by(conn, "category"))}
{_bar_chart("Revenue by region", analytics.revenue_by(conn, "region"))}
{_table("Top products by revenue",
         ["Product", "Category", "Units", "Revenue"],
         [[t["product_name"], t["category"], t["units"], _inr(t["revenue"])]
          for t in top])}
{_table("Supplier scorecard",
         ["Supplier", "Orders", "Revenue", "Avg lead days", "On-time %",
          "Defect rate %"],
         [[s["supplier"], s["orders"], _inr(s["revenue"]),
           s["avg_lead_days"], s["on_time_pct"], s["defect_rate_pct"]]
          for s in scorecard])}
{_table("Low-stock alerts (below reorder level)",
         ["Product", "Warehouse", "Stock on hand", "Reorder level"],
         [[a["product_name"], a["warehouse_region"], a["stock_on_hand"],
           a["reorder_level"]] for a in alerts])}
</main>
<footer>Generated by supply_chain_dashboard — Python standard library only.
Sample data is fictional.</footer>
</body></html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    return out_path
