"""Model Context Protocol (MCP) data models conforming to the official specification."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ToolInputSchema(BaseModel):
    type: str = "object"
    properties: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    required: List[str] = Field(default_factory=list)


class ToolDefinition(BaseModel):
    name: str
    description: str
    inputSchema: ToolInputSchema


class ToolContentItem(BaseModel):
    type: str = "text"
    text: str


class ToolResult(BaseModel):
    tool_call_id: str
    content: List[ToolContentItem]
    is_error: bool = False

    @property
    def output_text(self) -> str:
        return "\n".join(item.text for item in self.content)
