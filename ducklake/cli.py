"""Command-line interface for DuckLake."""
from __future__ import annotations

import argparse
import json
import sys
from ducklake.core.engine import DuckLakeEngine
from ducklake.core.profiler import DatasetProfiler
from ducklake.mcp.server import main as run_mcp_server


def main():
    parser = argparse.ArgumentParser(
        prog="ducklake",
        description="100% Offline Embedded Analytics & Parquet Lakehouse MCP Server powered by DuckDB",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Serve command (MCP stdio)
    subparsers.add_parser("serve", help="Launch the JSON-RPC 2.0 stdio MCP server")

    # Query command
    query_parser = subparsers.add_parser("query", help="Execute SQL against local files or in-memory")
    query_parser.add_argument("sql", help="SQL statement to execute")
    query_parser.add_argument("--max-rows", type=int, default=20, help="Maximum rows to display")

    # Profile command
    profile_parser = subparsers.add_parser("profile", help="Compute statistical profile for a file")
    profile_parser.add_argument("file_path", help="Path to Parquet/CSV/JSON dataset")

    # Convert command
    convert_parser = subparsers.add_parser("convert", help="Convert CSV/JSON to Parquet")
    convert_parser.add_argument("source", help="Source file path")
    convert_parser.add_argument("--target", help="Optional output Parquet file path")

    # Discover command
    discover_parser = subparsers.add_parser("discover", help="Scan directory for dataset files")
    discover_parser.add_argument("directory", nargs="?", default=".", help="Directory to scan")

    args = parser.parse_args()

    if args.command == "serve" or args.command is None:
        run_mcp_server()
        return

    engine = DuckLakeEngine()

    if args.command == "query":
        res = engine.query(args.sql, max_rows=args.max_rows)
        print(f"\n[QUERY RESULT ({res.execution_time_ms}ms) | {res.row_count} rows displayed]")
        print("Columns:", " | ".join(res.columns))
        print("-" * 60)
        for r in res.rows:
            print(" | ".join(str(r[c]) for c in res.columns))
        if res.is_truncated:
            print(f"... [Truncated to {args.max_rows} rows]")

    elif args.command == "profile":
        profiler = DatasetProfiler(engine.con)
        p = profiler.profile_file(args.file_path)
        print(f"\n[DATASET PROFILE: {p.file_path}]")
        print(f"Format: {p.file_format.upper()} | Size: {round(p.file_size_bytes/1024, 1)} KB | Rows: {p.total_rows:,} | Cols: {p.total_columns}")
        print(f"Latency: {p.profiling_latency_ms}ms\n")
        print(f"{'Column':<20} {'Type':<12} {'Nulls':<10} {'Distinct':<10} {'Min / Max'}")
        print("-" * 75)
        for c in p.columns:
            min_max = f"{c.min_value} .. {c.max_value}" if c.min_value is not None else "N/A"
            null_str = f"{c.null_count} ({c.null_percentage}%)"
            print(f"{c.name:<20} {c.type:<12} {null_str:<10} {c.distinct_count:<10} {min_max}")
            if c.numeric_stats:
                st = c.numeric_stats
                print(f"   └─ Mean: {st['mean']} | p25: {st['p25']} | Median: {st['median_p50']} | p75: {st['p75']} | p99: {st['p99']}")

    elif args.command == "convert":
        res = engine.convert_to_parquet(args.source, target_path=args.target)
        print(f"\n[CONVERSION COMPLETE ({res.duration_ms}ms)]")
        print(f"Source: {res.source_path} ({res.source_size_kb} KB)")
        print(f"Target: {res.target_path} ({res.target_size_kb} KB)")
        print(f"Compression Ratio: {res.compression_ratio}x ({res.rows_written:,} rows)")

    elif args.command == "discover":
        files = engine.discover_datasets(args.directory)
        print(f"\n[DISCOVERED DATASETS in '{args.directory}' ({len(files)} files)]")
        for f in files:
            print(f"• {f['name']} ({f['format'].upper()}, {f['size_kb']} KB) -> {f['path']}")


if __name__ == "__main__":
    main()
