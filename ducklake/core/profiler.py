"""Fast vectorized dataset statistical profiling using embedded DuckDB aggregates."""
from __future__ import annotations

import pathlib
import time
from typing import Any, Dict, List, Optional

import duckdb
from ducklake.core.models import ColumnProfile, DatasetProfile


class DatasetProfiler:
    """Profiles local datasets in sub-50ms to give AI agents instant schema & distribution intelligence."""

    def __init__(self, con: Optional[duckdb.DuckDBPyConnection] = None):
        self.con = con or duckdb.connect(":memory:")

    def profile_file(self, file_path: str) -> DatasetProfile:
        """Computes comprehensive column profiles and statistical summaries."""
        path_obj = pathlib.Path(file_path).resolve()
        if not path_obj.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        start_time = time.perf_counter()
        file_size = path_obj.stat().st_size
        file_format = path_obj.suffix.lower().lstrip(".")

        # Describe schema using DuckDB DESCRIBE
        desc_sql = f"DESCRIBE SELECT * FROM '{path_obj}';"
        desc_res = self.con.execute(desc_sql).fetchall()

        total_rows_res = self.con.execute(f"SELECT COUNT(*) FROM '{path_obj}';").fetchone()
        total_rows = total_rows_res[0] if total_rows_res else 0

        columns_profile: List[ColumnProfile] = []

        # Vectorized profiling per column
        for row in desc_res:
            col_name = row[0]
            col_type = str(row[1]).upper()

            # Null count & Distinct count
            stat_query = (
                f'SELECT '
                f'COUNT(*) - COUNT("{col_name}") as null_cnt, '
                f'COUNT(DISTINCT "{col_name}") as distinct_cnt, '
                f'MIN("{col_name}") as min_val, '
                f'MAX("{col_name}") as max_val '
                f'FROM \'{path_obj}\';'
            )
            try:
                stat_row = self.con.execute(stat_query).fetchone()
                null_cnt = stat_row[0] if stat_row else 0
                dist_cnt = stat_row[1] if stat_row else 0
                min_val = stat_row[2] if stat_row else None
                max_val = stat_row[3] if stat_row else None
            except Exception:
                null_cnt = 0
                dist_cnt = 0
                min_val = None
                max_val = None

            null_pct = round((null_cnt / total_rows * 100.0), 2) if total_rows > 0 else 0.0

            # If numeric, compute quantiles and mean
            numeric_stats: Optional[Dict[str, float]] = None
            is_numeric = any(n in col_type for n in ["INT", "DOUBLE", "FLOAT", "DECIMAL", "NUMERIC", "HUGEINT"])

            if is_numeric and total_rows > 0:
                try:
                    num_query = (
                        f'SELECT '
                        f'AVG("{col_name}") as mean_val, '
                        f'STDDEV("{col_name}") as std_val, '
                        f'APPROX_QUANTILE("{col_name}", 0.25) as p25, '
                        f'APPROX_QUANTILE("{col_name}", 0.50) as p50, '
                        f'APPROX_QUANTILE("{col_name}", 0.75) as p75, '
                        f'APPROX_QUANTILE("{col_name}", 0.99) as p99 '
                        f'FROM \'{path_obj}\' WHERE "{col_name}" IS NOT NULL;'
                    )
                    num_row = self.con.execute(num_query).fetchone()
                    if num_row:
                        numeric_stats = {
                            "mean": round(float(num_row[0]), 3) if num_row[0] is not None else 0.0,
                            "stddev": round(float(num_row[1]), 3) if num_row[1] is not None else 0.0,
                            "p25": round(float(num_row[2]), 3) if num_row[2] is not None else 0.0,
                            "median_p50": round(float(num_row[3]), 3) if num_row[3] is not None else 0.0,
                            "p75": round(float(num_row[4]), 3) if num_row[4] is not None else 0.0,
                            "p99": round(float(num_row[5]), 3) if num_row[5] is not None else 0.0,
                        }
                except Exception:
                    numeric_stats = None

            columns_profile.append(
                ColumnProfile(
                    name=col_name,
                    type=col_type,
                    null_count=null_cnt,
                    null_percentage=null_pct,
                    distinct_count=dist_cnt,
                    min_value=str(min_val) if min_val is not None else None,
                    max_value=str(max_val) if max_val is not None else None,
                    numeric_stats=numeric_stats,
                )
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        return DatasetProfile(
            file_path=str(path_obj),
            file_format=file_format,
            file_size_bytes=file_size,
            total_rows=total_rows,
            total_columns=len(columns_profile),
            columns=columns_profile,
            profiling_latency_ms=round(elapsed_ms, 2),
        )
