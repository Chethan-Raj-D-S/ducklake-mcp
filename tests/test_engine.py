"""Unit tests for DuckLake vectorized SQL execution engine."""
from pathlib import Path
from ducklake.core.engine import DuckLakeEngine


def test_query_direct_csv(sample_data_dir: Path):
    engine = DuckLakeEngine()
    csv_path = sample_data_dir / "transactions.csv"
    res = engine.query(f"SELECT COUNT(*) as cnt, SUM(amount) as total FROM '{csv_path}' WHERE status = 'completed';")

    assert res.columns == ["cnt", "total"]
    assert res.row_count == 1
    assert res.rows[0]["cnt"] == 80
    assert res.rows[0]["total"] > 0
    assert res.execution_time_ms >= 0.0


def test_query_direct_parquet(sample_data_dir: Path):
    engine = DuckLakeEngine()
    parquet_path = sample_data_dir / "transactions.parquet"
    res = engine.query(f"SELECT category, COUNT(*) as cnt FROM '{parquet_path}' GROUP BY category ORDER BY cnt DESC;")

    assert res.columns == ["category", "cnt"]
    assert len(res.rows) == 2
    assert res.is_truncated is False


def test_query_token_bounding_truncation(sample_data_dir: Path):
    engine = DuckLakeEngine()
    csv_path = sample_data_dir / "transactions.csv"
    res = engine.query(f"SELECT * FROM '{csv_path}';", max_rows=10)

    assert res.row_count == 10
    assert res.is_truncated is True
    assert res.total_matched == 100


def test_discover_datasets(sample_data_dir: Path):
    engine = DuckLakeEngine()
    discovered = engine.discover_datasets(str(sample_data_dir))

    names = [d["name"] for d in discovered]
    assert "transactions.csv" in names
    assert "transactions.parquet" in names
    assert "users.json" in names


def test_convert_to_parquet(sample_data_dir: Path):
    engine = DuckLakeEngine()
    csv_path = sample_data_dir / "transactions.csv"
    target_parquet = sample_data_dir / "converted_tx.parquet"

    conv_res = engine.convert_to_parquet(str(csv_path), target_path=str(target_parquet))
    assert target_parquet.exists()
    assert conv_res.rows_written == 100
    assert conv_res.target_size_kb > 0


def test_create_datamart_view(sample_data_dir: Path):
    engine = DuckLakeEngine()
    parquet_path = sample_data_dir / "transactions.parquet"
    msg = engine.create_view("completed_tx", str(parquet_path))

    assert "successfully created" in msg
    res = engine.query("SELECT COUNT(*) as c FROM completed_tx;")
    assert res.rows[0]["c"] == 100
