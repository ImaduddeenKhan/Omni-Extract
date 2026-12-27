"""Zero-dependency MCP (Model Context Protocol) stdio server for OmniExtract.

Exposes all registered OmniExtract plugins as native MCP tools so Claude Desktop,
Claude Code, Cursor, Antigravity, VS Code, and other MCP clients can invoke them
directly without extra SDK installs.

Run directly:
    python mcp_server.py
or via CLI:
    omniextract mcp
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure project root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractors  # noqa: F401  (registers all built-in plugins)
from core.base import registry
from core.config import Config
from core.exporter import MultiFormatExporter
from core.models import ExtractorMeta, FieldSpec

SERVER_NAME = "omniextract"
SERVER_VERSION = "0.2.0"
PROTOCOL_VERSION = "2024-11-05"


def _field_to_json_schema(spec: FieldSpec) -> Dict[str, Any]:
    """Converts a declarative FieldSpec into a JSON Schema property."""
    schema: Dict[str, Any] = {"description": spec.help_text or spec.label}
    if spec.field_type == "number":
        schema["type"] = "number"
        if spec.min_value is not None:
            schema["minimum"] = spec.min_value
        if spec.max_value is not None:
            schema["maximum"] = spec.max_value
    elif spec.field_type == "checkbox":
        schema["type"] = "boolean"
    elif spec.field_type == "select":
        schema["type"] = "string"
        if spec.options:
            schema["enum"] = list(spec.options)
    else:
        schema["type"] = "string"
    if spec.default not in (None, ""):
        schema["default"] = spec.default
    return schema


def _meta_to_tool_def(meta: ExtractorMeta) -> Dict[str, Any]:
    properties: Dict[str, Any] = {}
    required: List[str] = []
    for spec in meta.fields:
        properties[spec.name] = _field_to_json_schema(spec)
        if spec.required:
            required.append(spec.name)

    # Allow optional export_formats and preview_limit on every extractor tool
    properties["export_formats"] = {
        "type": "string",
        "description": (
            "Optional comma-separated export formats to save to disk: "
            "master_excel,csv,json,jsonl,sqlite,markdown"
        ),
    }
    properties["preview_limit"] = {
        "type": "integer",
        "description": "Max rows per dataset returned inline in the tool response (default 15).",
        "default": 15,
        "minimum": 1,
        "maximum": 200,
    }

    input_schema: Dict[str, Any] = {
        "type": "object",
        "properties": properties,
    }
    if required:
        input_schema["required"] = required

    return {
        "name": f"extract_{meta.id}",
        "description": (
            f"[{meta.category.value}] {meta.name}: {meta.description} "
            f"({meta.api_key_note})"
        ),
        "inputSchema": input_schema,
    }


def list_mcp_tools() -> List[Dict[str, Any]]:
    """Returns MCP tool definitions for all registered plugins plus list_extractors."""
    tools: List[Dict[str, Any]] = [
        {
            "name": "list_extractors",
            "description": "List all available OmniExtract plugins, categories, and API key requirements.",
            "inputSchema": {"type": "object", "properties": {}},
        }
    ]
    for plugin in registry.list_all():
        tools.append(_meta_to_tool_def(plugin.meta))
    return tools


def call_mcp_tool(name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Executes an MCP tool call and returns an MCP CallToolResult dict."""
    args = dict(arguments or {})

    if name == "list_extractors":
        listing = [
            {
                "id": p.meta.id,
                "tool_name": f"extract_{p.meta.id}",
                "name": p.meta.name,
                "category": p.meta.category.value,
                "requires_api_key": p.meta.requires_api_key,
                "api_key_note": p.meta.api_key_note,
            }
            for p in registry.list_all()
        ]
        return {
            "content": [{"type": "text", "text": json.dumps(listing, indent=2, ensure_ascii=False)}],
            "isError": False,
        }

    if not name.startswith("extract_"):
        return {
            "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
            "isError": True,
        }

    plugin_id = name[len("extract_") :]
    try:
        plugin = registry.get(plugin_id)
    except KeyError as exc:
        return {"content": [{"type": "text", "text": str(exc)}], "isError": True}

    export_formats_raw = str(args.pop("export_formats", "") or "").strip()
    preview_limit = int(args.pop("preview_limit", 15) or 15)
    preview_limit = max(1, min(200, preview_limit))

    cfg = Config.load()
    bundle = plugin.run(args, cfg)

    exported_paths: List[str] = []
    if export_formats_raw and bundle.datasets:
        fmts = [f.strip() for f in export_formats_raw.split(",") if f.strip()]
        _, files = MultiFormatExporter(cfg.output_dir).export_all_requested(
            extracted_data=bundle.datasets,
            export_formats=fmts,
            source=bundle.source,
            run_prefix=plugin_id,
            use_timestamped_dir=True,
        )
        exported_paths = [str(f.resolve()) for f in files]

    payload = {
        "extractor_id": bundle.extractor_id,
        "source": bundle.source,
        "ok": bundle.ok,
        "total_records": bundle.total_records,
        "elapsed_seconds": round(bundle.elapsed_seconds, 3),
        "warnings": bundle.warnings,
        "errors": bundle.errors,
        "exported_files": exported_paths,
        "preview": {k: v[:preview_limit] for k, v in bundle.datasets.items()},
        "dataset_counts": {k: len(v) for k, v in bundle.datasets.items()},
    }
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}],
        "isError": bool(bundle.errors),
    }


def handle_jsonrpc_request(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Handles a single MCP JSON-RPC 2.0 request or notification."""
    method = msg.get("method", "")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    # Notifications have no id and expect no response
    if msg_id is None:
        return None

    if method == "initialize":
        result: Dict[str, Any] = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": list_mcp_tools()}
    elif method == "tools/call":
        tool_name = str(params.get("name", ""))
        tool_args = params.get("arguments") or {}
        result = call_mcp_tool(tool_name, tool_args)
    else:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def serve_stdio() -> None:
    """Runs the MCP server loop reading newline-delimited JSON-RPC from stdin."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_jsonrpc_request(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve_stdio()
