from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from tools.web_search import build_web_search_tool, require_web_search_tool


class TestOptionalTavilyIntegration(unittest.TestCase):
    def test_missing_tavily_key_does_not_construct_a_tool(self):
        with patch("langchain_tavily.TavilySearch") as tavily:
            self.assertIsNone(build_web_search_tool(""))
        tavily.assert_not_called()

    def test_configured_tavily_key_constructs_the_search_tool(self):
        tool = MagicMock(name="tavily_tool")
        with patch("langchain_tavily.TavilySearch", return_value=tool) as tavily:
            result = build_web_search_tool("test-tavily-key")
        self.assertIs(result, tool)
        tavily.assert_called_once_with(
            tavily_api_key="test-tavily-key",
            max_results=3,
            topic="general",
            search_depth="fast",
            timeout=180,
        )

    def test_unconfigured_web_research_returns_actionable_error(self):
        with patch("tools.web_search.web_search_tool", None):
            with self.assertRaisesRegex(RuntimeError, "TAVILY_AKEY"):
                require_web_search_tool()


if __name__ == "__main__":
    unittest.main()
