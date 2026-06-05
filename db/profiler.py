from sqlalchemy import inspect, text
from db.connection import get_engine

def profile_table(table_name: str) -> dict:
    engine = get_engine()
    inspector = inspect(engine)

    # Get columns
    columns = []
    for col in inspector.get_columns(table_name):
        columns.append({
            "name": col["name"],
            "type": str(col["type"]),
            "nullable": col["nullable"]
        })

    with engine.connect() as conn:
        # Row count
        row_count = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()

        # Sample values + null percentage per column
        for col in columns:
            col_name = col["name"]

            null_count = conn.execute(
                text(f"SELECT COUNT(*) FROM {table_name} WHERE {col_name} IS NULL")
            ).scalar()
            col["null_pct"] = round((null_count / row_count) * 100, 1) if row_count else 0

            sample = conn.execute(
                text(f"SELECT DISTINCT {col_name} FROM {table_name} WHERE {col_name} IS NOT NULL LIMIT 5")
            ).fetchall()
            col["sample_values"] = [str(row[0]) for row in sample]

    return {
        "table": table_name,
        "row_count": row_count,
        "columns": columns
    }

def profile_all_tables() -> dict:
    engine = get_engine()
    inspector = inspect(engine)
    profiles = {}
    for table_name in inspector.get_table_names():
        print(f"Profiling {table_name}...")
        profiles[table_name] = profile_table(table_name)
    return profiles

if __name__ == "__main__":
    import json
    profiles = profile_all_tables()
    print(json.dumps(profiles, indent=2))