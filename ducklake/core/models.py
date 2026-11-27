"""Data models for DuckLake query results and dataset statistical profiles."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ColumnProfile(BaseModel):
    name: str
    type: str
    null_count: int
    null_percentage: float
    distinct_count: int
    min_value: Optional[Any] = None
    max_value: Optional[Any] = None
    numeric_stats: Optional[Dict[str, float]] = None


class DatasetProfile(BaseModel):
    file_path: str
    file_format: str
    file_size_bytes: int
    total_rows: int
    total_columns: int
    columns: List[ColumnProfile]
    profiling_latency_ms: float


class QueryResult(BaseModel):
    query: str
    columns: List[str]
    rows: List[Dict[str, Any]]
    row_count: int
    total_matched: int
    is_truncated: bool
    execution_time_ms: float
    memory_peak_bytes: Optional[int] = None


class FormatConversionResult(BaseModel):
    source_path: str
    target_path: str
    source_size_kb: float
    target_size_kb: float
    compression_ratio: float
    rows_written: int
    duration_ms: float


class DataMartCatalog(BaseModel):
    views: Dict[str, str] = Field(default_factory=dict)
    tables: Dict[str, str] = Field(default_factory=dict)
    registered_files: List[str] = Field(default_factory=list)
