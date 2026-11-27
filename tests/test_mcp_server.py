"""Integration tests for DuckLake JSON-RPC stdio MCP Server."""
import json
from pathlib import Path
import pytest
from ducklake.mcp.server import DuckLakeMCPServer


@pytest.mark.asyncio
async def test_mcp_initialize():
    server = DuckLakeMCPServer()
    req = {
        "jsonrpc": "2.0",
        "id": "init-1",
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1.0"},
        },
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "init-1"
    assert resp["result"]["serverInfo"]["name"] == "ducklake-mcp-server"
    assert "tools" in resp["result"]["capabilities"]


@pytest.mark.asyncio
async def test_mcp_tools_list():
    server = DuckLakeMCPServer()
    req = {"jsonrpc": "2.0", "id": "list-1", "method": "tools/list"}
    resp = await server.handle_message(req)
    assert resp["id"] == "list-1"
    tools = resp["result"]["tools"]
    tool_names = [t["name"] for t in tools]

    assert "ducklake_query_sql" in tool_names
    assert "ducklake_profile_dataset" in tool_names
    assert "ducklake_discover_files" in tool_names
    assert "ducklake_convert_to_parquet" in tool_names
    assert "ducklake_create_datamart_view" in tool_names


@pytest.mark.asyncio
async def test_mcp_call_query_sql(sample_data_dir: Path):
    server = DuckLakeMCPServer()
    csv_path = (sample_data_dir / "transactions.csv").as_posix()
    req = {
        "jsonrpc": "2.0",
        "id": "query-1",
        "method": "tools/call",
        "params": {
            "name": "ducklake_query_sql",
            "arguments": {"query": f"SELECT COUNT(*) as n FROM '{csv_path}';"},
        },
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "query-1"
    assert resp["result"]["isError"] is False
    data = json.loads(resp["result"]["content"][0]["text"])
    assert data["rows"][0]["n"] == 100


@pytest.mark.asyncio
async def test_mcp_call_profile_dataset(sample_data_dir: Path):
    server = DuckLakeMCPServer()
    parquet_path = (sample_data_dir / "transactions.parquet").as_posix()
    req = {
        "jsonrpc": "2.0",
        "id": "prof-1",
        "method": "tools/call",
        "params": {
            "name": "ducklake_profile_dataset",
            "arguments": {"file_path": parquet_path},
        },
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "prof-1"
    assert resp["result"]["isError"] is False
    data = json.loads(resp["result"]["content"][0]["text"])
    assert data["total_rows"] == 100
    assert data["total_columns"] == 5


@pytest.mark.asyncio
async def test_mcp_call_unknown_tool():
    server = DuckLakeMCPServer()
    req = {
        "jsonrpc": "2.0",
        "id": "err-1",
        "method": "tools/call",
        "params": {"name": "invalid_tool", "arguments": {}},
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "err-1"
    assert resp["result"]["isError"] is True
