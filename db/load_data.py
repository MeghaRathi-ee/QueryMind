import pandas as pd
from sqlalchemy import text
from db.connection import get_engine
import os

DATA_DIR = os.path.expanduser("~/Downloads/archive_1")

tables = {
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

def load_all():
    engine = get_engine()
    for table_name, filename in tables.items():
        filepath = os.path.join(DATA_DIR, filename)
        print(f"Loading {table_name}...")
        df = pd.read_csv(filepath)
        df.to_sql(table_name, engine, if_exists="replace", index=False)
        print(f"  {len(df)} rows loaded.")
    print("Done.")

if __name__ == "__main__":
    load_all()