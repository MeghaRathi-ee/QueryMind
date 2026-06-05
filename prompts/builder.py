from db.profiler import profile_all_tables

# Manually defined relationships since pandas.to_sql doesn't create FK constraints
RELATIONSHIPS = [
    "orders.customer_id → customers.customer_id",
    "order_items.order_id → orders.order_id",
    "order_items.product_id → products.product_id",
    "order_items.seller_id → sellers.seller_id",
    "order_payments.order_id → orders.order_id",
    "order_reviews.order_id → orders.order_id",
    "products.product_category_name → category_translation.product_category_name",
]

def build_schema_prompt(profiles: dict, selected_tables: list = None) -> str:
    lines = []

    tables_to_include = selected_tables if selected_tables else list(profiles.keys())

    lines.append("=== DATABASE SCHEMA ===\n")

    for table_name in tables_to_include:
        if table_name not in profiles:
            continue
        profile = profiles[table_name]
        lines.append(f"Table: {table_name} ({profile['row_count']:,} rows)")

        for col in profile["columns"]:
            null_info = f", {col['null_pct']}% null" if col["null_pct"] > 0 else ""
            samples = ", ".join(col["sample_values"][:3]) if col["sample_values"] else "N/A"
            lines.append(f"  - {col['name']} ({col['type']}{null_info}) | e.g. {samples}")

        lines.append("")

    lines.append("=== RELATIONSHIPS ===")
    for rel in RELATIONSHIPS:
        lines.append(f"  {rel}")

    lines.append("\n=== NOTES ===")
    lines.append("  - All timestamp columns are stored as TEXT in format 'YYYY-MM-DD HH:MM:SS'")
    lines.append("  - Use CAST(column AS TIMESTAMP) for date comparisons")
    lines.append("  - Use CAST(column AS TIMESTAMP)::date for date-only comparisons")

    return "\n".join(lines)

def select_relevant_tables(question: str, profiles: dict) -> list:
    question_lower = question.lower()

    keyword_map = {
    "customers": ["customer", "city", "state", "buyer", "user", "churn", "repeat"],
    "orders": ["order", "purchase", "status", "delivered", "shipped", "approved", "late", "delivery", "churn"],
    "order_items": ["item", "product", "price", "freight", "quantity", "seller"],
    "order_payments": ["payment", "installment", "credit", "boleto", "voucher", "revenue", "sales", "total", "aov", "average order", "value"],
    "order_reviews": ["review", "score", "rating", "comment", "feedback", "satisfaction"],
    "products": ["product", "category", "weight", "dimension", "photo"],
    "sellers": ["seller", "vendor", "store"],
    "geolocation": ["location", "lat", "lng", "coordinates", "geolocation"],
    "category_translation": ["category", "english", "translation"],
    }

    selected = set()
    for table, keywords in keyword_map.items():
        if any(kw in question_lower for kw in keywords):
            selected.add(table)

    # Bridge table rules — add order_items when joining sellers or products to orders/reviews
    if "sellers" in selected or "products" in selected:
        selected.add("order_items")

    if "order_items" in selected or "order_payments" in selected:
        selected.add("orders")

    if "products" in selected:
        selected.add("category_translation")

    return list(selected) if selected else list(profiles.keys())


if __name__ == "__main__":
    profiles = profile_all_tables()
    question = "What is the total revenue per product category?"
    selected = select_relevant_tables(question, profiles)
    print(f"Selected tables: {selected}\n")
    prompt = build_schema_prompt(profiles, selected)
    print(prompt)