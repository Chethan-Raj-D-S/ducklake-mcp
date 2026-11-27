"""Pytest fixtures providing mock CSV, Parquet, and JSON test datasets."""
import csv
import json
from pathlib import Path
import duckdb
import pytest


@pytest.fixture
def sample_data_dir(tmp_path: Path):
    """Creates a temporary directory with realistic CSV, JSON, and Parquet data files."""
    data_dir = tmp_path / "lake_data"
    data_dir.mkdir()

    # 1. Create transactions.csv
    csv_file = data_dir / "transactions.csv"
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["tx_id", "user_id", "amount", "status", "category"])
        for i in range(1, 101):
            status = "completed" if i % 5 != 0 else "failed"
            amount = round(10.5 * i, 2)
            cat = "groceries" if i % 2 == 0 else "electronics"
            writer.writerow([f"tx_{i}", f"usr_{i % 10}", amount, status, cat])

    # 2. Convert to transactions.parquet using DuckDB
    con = duckdb.connect(":memory:")
    parquet_file = data_dir / "transactions.parquet"
    con.execute(f"COPY (SELECT * FROM '{csv_file}') TO '{parquet_file}' (FORMAT PARQUET);")

    # 3. Create users.json (ndjson format)
    json_file = data_dir / "users.json"
    users_data = [
        {"user_id": f"usr_{i}", "tier": "premium" if i % 2 == 0 else "standard", "credits": i * 100}
        for i in range(10)
    ]
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(users_data, f)

    return data_dir
