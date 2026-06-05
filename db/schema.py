from sqlalchemy import inspect, text
from db.connection import get_engine

def get_schema_info():
    engine = get_engine()
    inspector = inspect(engine)
    schema_info = {}

    for table_name in inspector.get_table_names():
        columns = []
        for col in inspector.get_columns(table_name):
            columns.append({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col["nullable"]
            })

        foreign_keys = []
        for fk in inspector.get_foreign_keys(table_name):
            foreign_keys.append({
                "column": fk["constrained_columns"],
                "references": f"{fk['referred_table']}.{fk['referred_columns']}"
            })

        schema_info[table_name] = {
            "columns": columns,
            "foreign_keys": foreign_keys
        }

    return schema_info

def format_schema_for_prompt(schema_info):
    lines = []
    for table, info in schema_info.items():
        lines.append(f"Table: {table}")
        for col in info["columns"]:
            nullable = "nullable" if col["nullable"] else "not null"
            lines.append(f"  - {col['name']} ({col['type']}, {nullable})")
        if info["foreign_keys"]:
            for fk in info["foreign_keys"]:
                lines.append(f"  FK: {fk['column']} → {fk['references']}")
        lines.append("")
    return "\n".join(lines)

if __name__ == "__main__":
    schema = get_schema_info()
    print(format_schema_for_prompt(schema))