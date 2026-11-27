"""Unit tests for dataset statistical profiler."""
from pathlib import Path
from ducklake.core.profiler import DatasetProfiler


def test_profile_csv_dataset(sample_data_dir: Path):
    profiler = DatasetProfiler()
    csv_path = sample_data_dir / "transactions.csv"
    p = profiler.profile_file(str(csv_path))

    assert p.total_rows == 100
    assert p.total_columns == 5
    assert p.file_format == "csv"
    assert p.profiling_latency_ms >= 0.0

    col_names = [c.name for c in p.columns]
    assert "amount" in col_names
    assert "status" in col_names

    amt_col = next(c for c in p.columns if c.name == "amount")
    assert amt_col.null_count == 0
    assert amt_col.null_percentage == 0.0
    assert amt_col.numeric_stats is not None
    assert amt_col.numeric_stats["mean"] > 0
    assert amt_col.numeric_stats["median_p50"] > 0


def test_profile_parquet_dataset(sample_data_dir: Path):
    profiler = DatasetProfiler()
    parquet_path = sample_data_dir / "transactions.parquet"
    p = profiler.profile_file(str(parquet_path))

    assert p.total_rows == 100
    assert p.file_format == "parquet"

    status_col = next(c for c in p.columns if c.name == "status")
    assert status_col.distinct_count == 2
