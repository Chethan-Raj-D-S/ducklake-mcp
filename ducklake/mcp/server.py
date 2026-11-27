"""Standard JSON-RPC 2.0 stdio MCP Server for DuckLake.

Provides 100% offline embedded analytics, vectorized SQL queries over Parquet/CSV,
sub-50ms dataset statistical profiling, and local lakehouse datamarts for Claude Code, Cursor, and Windsurf.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ducklake.core.engine import DuckLakeEngine
from ducklake.core.profiler import DatasetProfiler
from ducklake.mcp.protocol import ToolDefinition, ToolInputSchema, ToolResult, ToolContentItem

logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ducklake.mcp.server")


class DuckLakeMCPServer:
    """Stdio Model Context Protocol (MCP) Server for offline embedded data analytics."""

    def __init__(self, db_path: str = ":memory:"):
        self.engine = DuckLakeEngine(db_path=db_path)
        self.profiler = DatasetProfiler(self.engine.con)
        self.tools: Dict[str, Dict[str, Any]] = {}
        self._register_tools()

    def _register_tools(self):
        """Register the 5 flagship analytics tools."""

        # 1. ducklake_query_sql
        self.tools["ducklake_query_sql"] = {
            "definition": ToolDefinition(
                name="ducklake_query_sql",
                description=(
                    "Executes vectorized SQL queries directly against local Parquet, CSV, JSON, or SQLite files "
                    "using in-process DuckDB. Supports joins, aggregations, window functions, and auto-detects schemas. "
                    "Features token-budget bounding to protect AI context windows."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "query": {
                            "type": "string",
                            "description": "SQL query to execute (e.g., \"SELECT * FROM 'data/*.parquet' WHERE amount > 100 LIMIT 20;\").",
                        },
                        "max_rows": {
                            "type": "integer",
                            "description": "Maximum rows to return in result (default: 50).",
                        },
                    },
                    required=["query"],
                ),
            ),
            "handler": self._handle_query_sql,
        }

        # 2. ducklake_profile_dataset
        self.tools["ducklake_profile_dataset"] = {
            "definition": ToolDefinition(
                name="ducklake_profile_dataset",
                description=(
                    "Performs sub-50ms statistical profiling on a local dataset file without pulling full rows into context. "
                    "Returns exact row/column counts, null percentages, distinct value cardinality, min/max values, "
                    "and numerical quartiles (p25, median p50, p75, p99)."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "file_path": {
                            "type": "string",
                            "description": "Relative or absolute path to the Parquet, CSV, or JSON file to profile.",
                        }
                    },
                    required=["file_path"],
                ),
            ),
            "handler": self._handle_profile_dataset,
        }

        # 3. ducklake_discover_files
        self.tools["ducklake_discover_files"] = {
            "definition": ToolDefinition(
                name="ducklake_discover_files",
                description=(
                    "Scans a local directory for queryable dataset files (.parquet, .csv, .tsv, .json, .ndjson, .sqlite). "
                    "Returns file paths, sizes, formats, and modification timestamps."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "directory_path": {
                            "type": "string",
                            "description": "Directory to search for datasets (default: current workspace '.').",
                        },
                        "recursive": {
                            "type": "boolean",
                            "description": "Whether to search recursively through subdirectories (default: true).",
                        },
                    },
                    required=[],
                ),
            ),
            "handler": self._handle_discover_files,
        }

        # 4. ducklake_convert_to_parquet
        self.tools["ducklake_convert_to_parquet"] = {
            "definition": ToolDefinition(
                name="ducklake_convert_to_parquet",
                description=(
                    "Converts large, uncompressed CSV or JSON files into high-performance columnar Parquet files. "
                    "Produces 5x-10x compression and speeds up downstream analytical queries by orders of magnitude."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "source_path": {
                            "type": "string",
                            "description": "Path to the input CSV or JSON file.",
                        },
                        "target_path": {
                            "type": "string",
                            "description": "Optional output path for the .parquet file (defaults to same name with .parquet extension).",
                        },
                    },
                    required=["source_path"],
                ),
            ),
            "handler": self._handle_convert_parquet,
        }

        # 5. ducklake_create_datamart_view
        self.tools["ducklake_create_datamart_view"] = {
            "definition": ToolDefinition(
                name="ducklake_create_datamart_view",
                description=(
                    "Creates an in-memory SQL view over one or more file patterns (e.g. 'logs/app_*.parquet'). "
                    "Allows subsequent queries to reference clean, unified table names instead of raw file paths."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "view_name": {
                            "type": "string",
                            "description": "Identifier for the view (e.g., 'daily_transactions').",
                        },
                        "source_pattern": {
                            "type": "string",
                            "description": "File path or glob pattern (e.g., 'data/tx_*.csv').",
                        },
                    },
                    required=["view_name", "source_pattern"],
                ),
            ),
            "handler": self._handle_create_view,
        }

    # Tool Handlers
    def _handle_query_sql(self, args: Dict[str, Any]) -> str:
        sql = args.get("query", "").strip()
        max_rows = int(args.get("max_rows", 50))
        if not sql:
            return "Error: Missing required parameter 'query'."
        result = self.engine.query(sql, max_rows=max_rows)
        return json.dumps(result.model_dump(), indent=2, default=str)

    def _handle_profile_dataset(self, args: Dict[str, Any]) -> str:
        file_path = args.get("file_path", "").strip()
        if not file_path:
            return "Error: Missing required parameter 'file_path'."
        profile = self.profiler.profile_file(file_path)
        return json.dumps(profile.model_dump(), indent=2, default=str)

    def _handle_discover_files(self, args: Dict[str, Any]) -> str:
        dir_path = args.get("directory_path", ".")
        recursive = bool(args.get("recursive", True))
        files = self.engine.discover_datasets(dir_path, recursive=recursive)
        return json.dumps(files, indent=2)

    def _handle_convert_parquet(self, args: Dict[str, Any]) -> str:
        src = args.get("source_path", "").strip()
        tgt = args.get("target_path")
        if not src:
            return "Error: Missing required parameter 'source_path'."
        res = self.engine.convert_to_parquet(src, target_path=tgt)
        return json.dumps(res.model_dump(), indent=2)

    def _handle_create_view(self, args: Dict[str, Any]) -> str:
        view_name = args.get("view_name", "").strip()
        pattern = args.get("source_pattern", "").strip()
        if not view_name or not pattern:
            return "Error: Both 'view_name' and 'source_pattern' are required."
        msg = self.engine.create_view(view_name, pattern)
        return json.dumps({"status": "success", "message": msg}, indent=2)

    async def handle_message(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process incoming JSON-RPC 2.0 messages."""
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "ducklake-mcp-server",
                        "version": "0.1.0",
                        "author": "Chethan Raj D S",
                    },
                },
            }

        elif method == "notifications/initialized":
            logger.info("Client MCP initialization complete.")
            return None

        elif method == "tools/list":
            tools_list = []
            for t in self.tools.values():
                defn: ToolDefinition = t["definition"]
                tools_list.append({
                    "name": defn.name,
                    "description": defn.description,
                    "inputSchema": defn.inputSchema.model_dump(),
                })
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools_list}}

        elif method == "tools/call":
            tool_name = params.get("name")
            tool_args = params.get("arguments", {})

            if tool_name not in self.tools:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: Tool '{tool_name}' not found."}],
                        "isError": True,
                    },
                }

            handler = self.tools[tool_name]["handler"]
            try:
                output = handler(tool_args)
                is_err = output.startswith("Error:")
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": output}],
                        "isError": is_err,
                    },
                }
            except Exception as e:
                logger.error("Error executing %s: %s", tool_name, e, exc_info=True)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Execution Exception: {str(e)}"}],
                        "isError": True,
                    },
                }

        elif method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Method '{method}' not implemented in DuckLake MCP.",
                },
            }

    async def run_stdio(self):
        """Read standard input JSON-RPC requests and write to standard output."""
        logger.info("DuckLake MCP stdio server started. Listening for requests...")
        loop = asyncio.get_running_loop()
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await loop.connect_read_pipe(lambda: protocol, sys.stdin)

        while True:
            line_bytes = await reader.readline()
            if not line_bytes:
                break
            line = line_bytes.decode("utf-8").strip()
            if not line:
                continue

            try:
                payload = json.loads(line)
                response = await self.handle_message(payload)
                if response is not None:
                    sys.stdout.write(json.dumps(response) + "\n")
                    sys.stdout.flush()
            except json.JSONDecodeError as err:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {str(err)}"},
                }
                sys.stdout.write(json.dumps(err_resp) + "\n")
                sys.stdout.flush()
            except Exception as exc:
                logger.error("Fatal stdio error: %s", exc, exc_info=True)


def main():
    server = DuckLakeMCPServer()
    asyncio.run(server.run_stdio())


if __name__ == "__main__":
    main()
