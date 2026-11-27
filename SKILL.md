---
name: ducklake-mcp
description: "100% Offline Embedded Analytics & Parquet Lakehouse MCP Server powered by DuckDB. Arms AI coding agents with zero-copy vectorized SQL execution directly over local Parquet, CSV, JSON, and SQLite files, plus sub-50ms statistical dataset profiling with token-budget protection."
version: 1.0.0
author: Chethan Raj D S <chethanraj.d.s@gmail.com>
license: Apache-2.0
repository: https://github.com/Chethan-Raj-D-S/ducklake-mcp
tags:
  - mcp
  - duckdb
  - parquet
  - analytics
  - lakehouse
  - sql
  - offline
  - air-gapped
  - claude-code
  - cursor
---

# DuckLake-MCP: Offline Embedded Analytics & Lakehouse Skill

DuckLake-MCP is an open-source, 100% offline Model Context Protocol (MCP) server engineered to provide AI coding assistants with high-performance, in-process analytical SQL queries directly over local files using DuckDB.

Compatible with **Claude Code**, **Cursor**, **Windsurf**, **GitHub Copilot**, **Antigravity**, and any standard MCP client.

---

## 1. When to Use This Skill

Activate this skill whenever:
1. **Analyzing Large Local Datasets:** When the user asks you to inspect, summarize, filter, or query local `.parquet`, `.csv`, `.json`, or `.sqlite` files. Instead of loading raw files into the prompt, invoke `ducklake_query_sql` or `ducklake_profile_dataset`.
2. **Understanding Data Distributions:** Before writing data transformation pipelines, invoke `ducklake_profile_dataset` to inspect null percentages, distinct value counts, min/max bounds, and numerical percentiles without context blowup.
3. **Converting Uncompressed Exports:** When encountering large, bloated CSV or JSON files, invoke `ducklake_convert_to_parquet` to compress them into columnar Parquet (5x-10x smaller, 20x faster).
4. **Creating Virtual Data Marts:** When analyzing multiple files that should be queried as a single table, invoke `ducklake_create_datamart_view` to register a unified SQL view over file glob patterns.
5. **Air-Gapped / Privacy-Strict Environments:** When analyzing proprietary enterprise metrics or client data where uploading files to cloud warehouses is strictly prohibited.

---

## 2. Available MCP Tools & Schemas

### 1. `ducklake_query_sql`
Executes vectorized SQL queries directly against local files using embedded DuckDB.
* **Parameters:**
  * `query` (*string*, required): SQL statement to execute. Can reference files directly (`SELECT * FROM 'data/*.parquet' WHERE amount > 50 LIMIT 10;`).
  * `max_rows` (*integer*, optional, default: `50`): Maximum rows returned to prevent context exhaustion.
* **Returns:**
  * `columns`: List of column names.
  * `rows`: Array of structured key-value dictionaries.
  * `row_count`: Number of returned rows.
  * `total_matched`: Total rows matching the query condition.
  * `is_truncated`: Boolean indicating whether rows exceeded `max_rows`.
  * `execution_time_ms`: Query latency in milliseconds.

### 2. `ducklake_profile_dataset`
Performs sub-50ms statistical profiling on a local dataset file without pulling full rows into context.
* **Parameters:**
  * `file_path` (*string*, required): Relative or absolute path to the dataset file.
* **Returns:**
  * `total_rows` & `total_columns`: Structural dimensions.
  * `columns`: Detailed profile per column containing data type, null count, null percentage, distinct cardinality, min/max values, and numerical quantiles (`mean`, `p25`, `median_p50`, `p75`, `p99`).
  * `profiling_latency_ms`: Duration of the profiling pass.

### 3. `ducklake_discover_files`
Scans a directory for queryable dataset files.
* **Parameters:**
  * `directory_path` (*string*, optional, default: `"."`): Folder to inspect.
  * `recursive` (*boolean*, optional, default: `true`): Whether to traverse subdirectories.
* **Returns:**
  * List of dataset files with name, format, size in KB, and modification timestamp.

### 4. `ducklake_convert_to_parquet`
Converts large, uncompressed CSV or JSON files into high-performance columnar Parquet files.
* **Parameters:**
  * `source_path` (*string*, required): Input CSV or JSON file.
  * `target_path` (*string*, optional): Output `.parquet` file path.
* **Returns:**
  * `compression_ratio`: Multiplier of size reduction (e.g. `6.4x`).
  * `rows_written`: Total rows persisted.
  * `duration_ms`: Conversion duration.

### 5. `ducklake_create_datamart_view`
Registers a virtual SQL view over one or more files.
* **Parameters:**
  * `view_name` (*string*, required): Name of the view.
  * `source_pattern` (*string*, required): File path or glob pattern.
* **Returns:**
  * Confirmation status message.

---

## 3. Best Practices for AI Agents

1. **Profile First, Query Second:** When handed an unfamiliar dataset, always call `ducklake_profile_dataset` first. It gives you the complete schema, nullability, and distributions in <50ms without burning thousands of tokens.
2. **Push Aggregations to DuckDB:** Never fetch raw data and summarize in Python. Use DuckDB’s vectorized SQL (`COUNT`, `AVG`, `GROUP BY`, `WINDOW`) so the engine returns only the summarized answer.
3. **Use Parquet for Iterative Tasks:** If a task requires multiple analytical queries on a large CSV, convert it to Parquet once with `ducklake_convert_to_parquet` to speed up all subsequent operations.

---

## 4. Setup & Stdio Server Launch

### Standard Configuration (`.cursor/mcp.json` / `claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "ducklake": {
      "command": "python",
      "args": ["-m", "ducklake.mcp.server"],
      "cwd": "/path/to/target/project"
    }
  }
}
```

---

## 5. Security & Isolation Guarantee

* **Zero Network Traffic:** Opens no network sockets, binds to no ports, and makes zero external API calls.
* **In-Process Memory:** DuckDB runs directly in the host Python process with zero background server daemons.
* **Token-Budgeting:** String cells longer than 500 characters and result sets exceeding `max_rows` are automatically bounded.
