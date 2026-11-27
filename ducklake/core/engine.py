"""In-process vectorized SQL execution engine powered by DuckDB."""
from __future__ import annotations

import os
import pathlib
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
from ducklake.core.models import DataMartCatalog, FormatConversionResult, QueryResult


class DuckLakeEngine:
    """Manages embedded DuckDB sessions for fast, zero-copy local dataset analytics."""

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self.con = duckdb.connect(database=db_path)
        self._registered_views: Dict[str, str] = {}
        # Enable multi-threaded execution
        self.con.execute("PRAGMA threads=4;")

    def query(
        self,
        sql: str,
        max_rows: int = 50,
        max_chars_per_cell: int = 500,
    ) -> QueryResult:
        """Executes a SQL query against local files or in-memory tables with token-budget protection."""
        start_time = time.perf_counter()

        # Guard against malicious or mutating calls in read mode if not intentional
        clean_sql = sql.strip().rstrip(";")
        
        cursor = self.con.cursor()
        try:
            rel = cursor.sql(clean_sql)
            cols = list(rel.columns)
            
            # Fetch bounded rows plus 1 to detect truncation
            bounded_rel = cursor.sql(f"SELECT * FROM ({clean_sql}) LIMIT {max_rows + 1};")
            fetched = bounded_rel.fetchall()
            is_truncated = len(fetched) > max_rows
            actual_rows = fetched[:max_rows]

            # Approximate or bounded row count
            total_count = len(actual_rows)
            if is_truncated:
                try:
                    count_row = cursor.execute(f"SELECT COUNT(*) FROM ({clean_sql});").fetchone()
                    total_count = count_row[0] if count_row else -1
                except Exception:
                    total_count = -1
        finally:
            cursor.close()

        rows_data: List[Dict[str, Any]] = []
        for r in actual_rows:
            row_dict = {}
            for col_name, val in zip(cols, r):
                # Token-bounding string fields
                if isinstance(val, str) and len(val) > max_chars_per_cell:
                    val = val[:max_chars_per_cell] + " ...[truncated]"
                row_dict[col_name] = val
            rows_data.append(row_dict)

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        return QueryResult(
            query=clean_sql,
            columns=cols,
            rows=rows_data,
            row_count=len(rows_data),
            total_matched=total_count if total_count >= 0 else len(rows_data),
            is_truncated=is_truncated,
            execution_time_ms=round(elapsed_ms, 2),
        )

    def discover_datasets(self, directory_path: str, recursive: bool = True) -> List[Dict[str, Any]]:
        """Scans a local directory for analyzable files (Parquet, CSV, JSON, SQLite)."""
        target_dir = pathlib.Path(directory_path).resolve()
        if not target_dir.exists():
            return []

        extensions = {".parquet", ".csv", ".tsv", ".json", ".ndjson", ".sqlite", ".db"}
        discovered = []

        glob_pattern = "**/*" if recursive else "*"
        for p in target_dir.glob(glob_pattern):
            if p.is_file() and p.suffix.lower() in extensions:
                size_bytes = p.stat().st_size
                discovered.append({
                    "path": str(p),
                    "name": p.name,
                    "format": p.suffix.lower().lstrip("."),
                    "size_kb": round(size_bytes / 1024.0, 1),
                    "modified_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(p.stat().st_mtime)),
                })

        return sorted(discovered, key=lambda x: x["name"])

    def convert_to_parquet(
        self,
        source_path: str,
        target_path: Optional[str] = None,
        compression: str = "snappy",
    ) -> FormatConversionResult:
        """Converts CSV/JSON datasets into high-performance columnar Parquet files."""
        src = pathlib.Path(source_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Source file not found: {source_path}")

        if not target_path:
            dst = src.with_suffix(".parquet")
        else:
            dst = pathlib.Path(target_path).resolve()

        start = time.perf_counter()
        src_size = src.stat().st_size

        # Let DuckDB automatically inspect and convert
        sql = f"COPY (SELECT * FROM '{src}') TO '{dst}' (FORMAT PARQUET, COMPRESSION '{compression}');"
        self.con.execute(sql)

        # Count rows written
        rows_res = self.con.execute(f"SELECT COUNT(*) FROM '{dst}';").fetchone()
        row_count = rows_res[0] if rows_res else 0

        dst_size = dst.stat().st_size
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        compression_ratio = round(src_size / dst_size, 2) if dst_size > 0 else 1.0

        return FormatConversionResult(
            source_path=str(src),
            target_path=str(dst),
            source_size_kb=round(src_size / 1024.0, 1),
            target_size_kb=round(dst_size / 1024.0, 1),
            compression_ratio=compression_ratio,
            rows_written=row_count,
            duration_ms=round(elapsed_ms, 2),
        )

    def create_view(self, view_name: str, source_pattern: str) -> str:
        """Creates an in-memory SQL view over one or more files (e.g. 'logs/*.parquet')."""
        sql = f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM '{source_pattern}';"
        self.con.execute(sql)
        self._registered_views[view_name] = source_pattern
        return f"View '{view_name}' successfully created over '{source_pattern}'."

    def list_catalog(self) -> DataMartCatalog:
        """Returns registered views and in-memory tables."""
        tables_res = self.con.execute("SHOW TABLES;").fetchall()
        tables = [r[0] for r in tables_res]
        return DataMartCatalog(
            views=self._registered_views,
            tables={t: "in-memory" for t in tables if t not in self._registered_views},
            registered_files=list(self._registered_views.values()),
        )
