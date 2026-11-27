"""Model Context Protocol (MCP) server package for DuckLake."""
from ducklake.mcp.protocol import ToolDefinition, ToolInputSchema, ToolResult
from ducklake.mcp.server import DuckLakeMCPServer

__all__ = ["DuckLakeMCPServer", "ToolDefinition", "ToolInputSchema", "ToolResult"]
