"""Interactive demonstration of DuckLake-MCP offline analytics."""
import json
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ducklake.core.engine import DuckLakeEngine
from ducklake.core.profiler import DatasetProfiler


def main():
    print("=" * 80)
    print("🦆 DuckLake-MCP: Embedded Analytics & Parquet Lakehouse Live Demo")
    print("=" * 80)

    engine = DuckLakeEngine()
    profiler = DatasetProfiler(engine.con)

    # Create dummy CSV dataset for demo
    demo_file = Path("demo_transactions.csv")
    demo_file.write_text(
        "tx_id,user_id,amount,status,category\n"
        "tx_1,usr_1,150.00,completed,groceries\n"
        "tx_2,usr_2,450.50,completed,electronics\n"
        "tx_3,usr_1,20.00,failed,groceries\n"
        "tx_4,usr_3,1200.00,completed,travel\n"
        "tx_5,usr_2,85.25,completed,dining\n",
        encoding="utf-8",
    )

    try:
        print("\n" + "-" * 40)
        print("1. DATASET STATISTICAL PROFILING (<50ms)")
        print("-" * 40)
        p = profiler.profile_file(str(demo_file))
        print(f"File: {p.file_path}")
        print(f"Format: {p.file_format.upper()} | Rows: {p.total_rows} | Cols: {p.total_columns} | Latency: {p.profiling_latency_ms}ms\n")
        for c in p.columns:
            print(f"• {c.name:<12} ({c.type}): Nulls={c.null_count} ({c.null_percentage}%), Distinct={c.distinct_count}")
            if c.numeric_stats:
                st = c.numeric_stats
                print(f"   └─ Mean={st['mean']}, Median={st['median_p50']}, p99={st['p99']}")

        print("\n" + "-" * 40)
        print("2. DIRECT SQL OVER FILE")
        print("-" * 40)
        sql = f"SELECT category, COUNT(*) as tx_count, SUM(amount) as total_volume FROM '{demo_file}' WHERE status = 'completed' GROUP BY category ORDER BY total_volume DESC;"
        res = engine.query(sql)
        print(f"Query: {res.query}")
        print(f"Execution Time: {res.execution_time_ms}ms | Returned Rows: {res.row_count}\n")
        print(f"{'Category':<15} {'Tx Count':<10} {'Total Volume'}")
        print("-" * 40)
        for r in res.rows:
            print(f"{r['category']:<15} {r['tx_count']:<10} ${r['total_volume']:,.2f}")

        print("\n" + "-" * 40)
        print("3. CSV TO PARQUET COLUMNAR CONVERSION")
        print("-" * 40)
        conv = engine.convert_to_parquet(str(demo_file), target_path="demo_transactions.parquet")
        print(f"Converted: {conv.source_path} ({conv.source_size_kb} KB) -> {conv.target_path} ({conv.target_size_kb} KB)")
        print(f"Compression: {conv.compression_ratio}x | Rows: {conv.rows_written} | Time: {conv.duration_ms}ms")

        # Clean up demo parquet
        Path("demo_transactions.parquet").unlink(missing_ok=True)
    finally:
        demo_file.unlink(missing_ok=True)

    print("\n✅ DuckLake-MCP demo completed successfully.")


if __name__ == "__main__":
    main()
