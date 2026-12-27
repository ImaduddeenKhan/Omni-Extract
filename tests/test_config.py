"""Unit tests for core.config."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from core.config import Config, detect_llm_provider


class TestConfig(unittest.TestCase):
    def test_detect_llm_provider_ollama_not_confused_with_groq(self) -> None:
        self.assertEqual(detect_llm_provider("ollama/llama3.2"), "ollama")
        self.assertEqual(detect_llm_provider("groq/llama-3.3-70b-versatile"), "groq")
        self.assertEqual(detect_llm_provider("gemini/gemini-2.5-flash"), "gemini")
        self.assertEqual(detect_llm_provider("deepseek/deepseek-chat"), "deepseek")
        self.assertEqual(detect_llm_provider("openrouter/openai/gpt-4o-mini"), "openrouter")
        self.assertEqual(detect_llm_provider("gpt-4o-mini"), "openai")
        self.assertEqual(detect_llm_provider("claude-3-5-sonnet-20241022"), "anthropic")

    def test_ollama_ignores_groq_key(self) -> None:
        cfg = Config(llm_model="ollama/llama3.2", groq_api_key="gsk_fake")
        self.assertIsNone(cfg.get_active_api_key())

    def test_set_api_key_does_not_mutate_os_environ(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DEEPSEEK_API_KEY", None)
            cfg = Config(llm_model="deepseek/deepseek-chat", deepseek_api_key=None)
            cfg.set_api_key_for_model("deepseek/deepseek-chat", "sk-ds-test")
            self.assertEqual(cfg.get_active_api_key("deepseek/deepseek-chat"), "sk-ds-test")
            self.assertNotIn("DEEPSEEK_API_KEY", os.environ)


if __name__ == "__main__":
    unittest.main()
