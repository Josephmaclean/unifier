"""MCP server exposing two tools: get_blast_radius and get_dependencies."""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import falkordb
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from app.repository.traversal import TraversalResult, get_blast_radius, get_dependencies
from app.settings import settings

_server = Server("unifier")


def _result_to_json(result: TraversalResult) -> str:
    def _serialise(obj: object) -> object:
        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return dataclasses.asdict(obj)
        raise TypeError(f"Cannot serialise {type(obj)}")

    return json.dumps(dataclasses.asdict(result), default=_serialise, indent=2)


def _get_graph() -> falkordb.Graph:
    db = falkordb.FalkorDB(
        host=settings.database.host,
        port=settings.database.port,
    )
    return db.select_graph(settings.database.graph)


@_server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="get_blast_radius",
            description=(
                "Starting from the identified node, traverse all incoming edges up to depth hops. "
                "Returns what depends on (would break if you change) the given node."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "node_type": {
                        "type": "string",
                        "description": (
                            "Node label: Service | Function | Class | Module"
                            " | Library | Resource | Table | Column"
                            " | TerraformRes | Vulnerability"
                        ),
                    },
                    "node_identifier": {
                        "type": "string",
                        "description": "The node's identifier value (name, cve_id, etc.)",
                    },
                    "depth": {
                        "type": "integer",
                        "default": 3,
                        "minimum": 1,
                        "maximum": 6,
                    },
                },
                "required": ["node_type", "node_identifier"],
            },
        ),
        Tool(
            name="get_dependencies",
            description=(
                "Starting from the identified node, traverse all outgoing edges up to depth hops. "
                "Returns what the given node depends on."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "node_type": {
                        "type": "string",
                        "description": (
                            "Node label: Service | Function | Class | Module"
                            " | Library | Resource | Table | Column"
                            " | TerraformRes | Vulnerability"
                        ),
                    },
                    "node_identifier": {
                        "type": "string",
                        "description": "The node's identifier value (name, cve_id, etc.)",
                    },
                    "depth": {
                        "type": "integer",
                        "default": 3,
                        "minimum": 1,
                        "maximum": 6,
                    },
                },
                "required": ["node_type", "node_identifier"],
            },
        ),
    ]


@_server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    graph = _get_graph()
    node_type: str = arguments["node_type"]
    identifier: str = arguments["node_identifier"]
    depth: int = int(arguments.get("depth", 3))

    if name == "get_blast_radius":
        result = get_blast_radius(graph, node_type, identifier, depth)
    elif name == "get_dependencies":
        result = get_dependencies(graph, node_type, identifier, depth)
    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]

    return [TextContent(type="text", text=_result_to_json(result))]


async def run() -> None:
    async with stdio_server() as streams:
        await _server.run(
            streams[0],
            streams[1],
            _server.create_initialization_options(),
        )
