"""Offline unit tests for the zero-dependency MCP stdio server."""

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock, patch

import mcp_server


class TestMCPServer(unittest.TestCase):
    def test_initialize_and_ping(self) -> None:
        init_resp = mcp_server.handle_jsonrpc_request(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        )
        self.assertIsNotNone(init_resp)
        assert init_resp is not None
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "omniextract")
        self.assertEqual(init_resp["id"], 1)

        # Notifications return None
        notif = mcp_server.handle_jsonrpc_request(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}
        )
        self.assertIsNone(notif)

        ping_resp = mcp_server.handle_jsonrpc_request(
            {"jsonrpc": "2.0", "id": 2, "method": "ping"}
        )
        assert ping_resp is not None
        self.assertEqual(ping_resp["result"], {})

    def test_tools_list_includes_all_plugins(self) -> None:
        resp = mcp_server.handle_jsonrpc_request(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}
        )
        assert resp is not None
        tools = resp["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertIn("list_extractors", names)
        self.assertIn("extract_web_zero_key", names)
        self.assertIn("extract_maps_places", names)
        self.assertIn("extract_github_api", names)
        self.assertIn("extract_arxiv_papers", names)
        self.assertIn("extract_job_boards", names)
        self.assertEqual(len(tools), 15)  # 14 extractors + list_extractors

    def test_list_extractors_call(self) -> None:
        res = mcp_server.call_mcp_tool("list_extractors")
        self.assertFalse(res["isError"])
        items = json.loads(res["content"][0]["text"])
        self.assertEqual(len(items), 14)

    def test_unknown_tool_and_method(self) -> None:
        bad_tool = mcp_server.call_mcp_tool("extract_does_not_exist")
        self.assertTrue(bad_tool["isError"])

        bad_method = mcp_server.handle_jsonrpc_request(
            {"jsonrpc": "2.0", "id": 9, "method": "nonexistent/method"}
        )
        assert bad_method is not None
        self.assertEqual(bad_method["error"]["code"], -32601)

    @patch("extractors.research.httpx.Client")
    def test_call_extractor_tool_mocked(self, mock_client_cls: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "hits": [{"title": "MCP Test", "author": "bob", "points": 99, "num_comments": 5, "objectID": "10"}]
        }
        mock_resp.raise_for_status.return_value = None
        mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_resp

        res = mcp_server.call_mcp_tool("extract_hacker_news", {"query": "mcp", "preview_limit": 5})
        self.assertFalse(res["isError"])
        payload = json.loads(res["content"][0]["text"])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["total_records"], 1)
        self.assertEqual(payload["preview"]["stories"][0]["title"], "MCP Test")


if __name__ == "__main__":
    unittest.main()
