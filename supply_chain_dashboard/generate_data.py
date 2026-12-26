"""Deterministic fictional supply-chain dataset generator.

All data is fictional and generated from a fixed seed so the committed
CSVs are reproducible:  python -m supply_chain_dashboard generate
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

PRODUCTS = [
    ("P001", "Wireless Mouse", "Electronics", 1299, 40),
    ("P002", "Mechanical Keyboard", "Electronics", 3499, 25),
    ("P003", "USB-C Hub", "Electronics", 2199, 30),
    ("P004", "Office Chair", "Furniture", 8999, 10),
    ("P005", "Standing Desk", "Furniture", 18999, 6),
    ("P006", "Notebook Pack", "Stationery", 299, 120),
    ("P007", "Gel Pen Set", "Stationery", 199, 150),
    ("P008", "Water Bottle 1L", "Lifestyle", 599, 80),
    ("P009", "Backpack", "Lifestyle", 1799, 35),
    ("P010", "Yoga Mat", "Lifestyle", 999, 45),
    ("P011", "Bluetooth Speaker", "Electronics", 2799, 20),
    ("P012", "Desk Lamp", "Furniture", 1499, 30),
]

SUPPLIERS = [
    ("S01", "Apex Traders", "North", 4),
    ("S02", "Metro Supplies", "West", 6),
    ("S03", "SouthLine Distributors", "South", 5),
    ("S04", "EastBridge Goods", "East", 8),
    ("S05", "PrimeKart Wholesale", "West", 3),
]

REGIONS = ["North", "South", "East", "West", "Central"]
CARRIERS = ["SwiftLog", "RoadRunner", "AirKart", "MetroFreight"]


def generate(out_dir: Path, seed: int = 42, n_orders: int = 240) -> dict[str, int]:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}

    def write(name: str, header: list[str], rows: list[list]) -> None:
        with (out_dir / name).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(header)
            writer.writerows(rows)
        counts[name] = len(rows)

    write("products.csv",
          ["product_id", "product_name", "category", "unit_price", "reorder_level"],
          [list(p) for p in PRODUCTS])
    write("suppliers.csv",
          ["supplier_id", "supplier_name", "region", "base_lead_time_days"],
          [list(s) for s in SUPPLIERS])

    orders, shipments = [], []
    start = date(2025, 1, 6)
    for i in range(1, n_orders + 1):
        product = rng.choice(PRODUCTS)
        supplier = rng.choice(SUPPLIERS)
        order_date = start + timedelta(days=rng.randrange(0, 330))
        qty = rng.randint(1, 12)
        price = product[3]
        revenue = qty * price
        status = rng.choices(
            ["Delivered", "Shipped", "Returned"], weights=[85, 10, 5], k=1)[0]
        region = rng.choice(REGIONS)
        orders.append([f"O{i:04d}", order_date.isoformat(), product[0],
                       supplier[0], region, qty, price, revenue, status])

        promised = order_date + timedelta(days=supplier[3] + 2)
        ship_date = order_date + timedelta(days=rng.randint(0, 2))
        delay = rng.choices([-2, -1, 0, 1, 2, 4], weights=[25, 30, 25, 10, 6, 4], k=1)[0]
        delivery = promised + timedelta(days=delay)
        defective = rng.choices([0, 1, 2], weights=[92, 6, 2], k=1)[0]
        defective = min(defective, qty)
        shipments.append([f"SH{i:04d}", f"O{i:04d}", ship_date.isoformat(),
                          delivery.isoformat(), promised.isoformat(),
                          rng.choice(CARRIERS), defective])

    write("orders.csv",
          ["order_id", "order_date", "product_id", "supplier_id", "region",
           "quantity", "unit_price", "revenue", "status"], orders)
    write("shipments.csv",
          ["shipment_id", "order_id", "ship_date", "delivery_date",
           "promised_date", "carrier", "defective_units"], shipments)

    inventory = []
    for product in PRODUCTS:
        for region in REGIONS:
            # A few deliberately low rows so low-stock alerts have content.
            stock = rng.choice([0, 3, 8, 15, 30, 55, 90, 140, 220])
            inventory.append([product[0], region, stock, product[4],
                              (date(2025, 11, 1) + timedelta(
                                  days=rng.randrange(0, 45))).isoformat()])
    write("inventory.csv",
          ["product_id", "warehouse_region", "stock_on_hand",
           "reorder_level", "last_restock_date"], inventory)
    return counts
