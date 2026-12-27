"""Unit tests for core.llm_engine."""

from __future__ import annotations

import unittest

from pydantic import BaseModel, Field

from core.config import Config
from core.llm_engine import LLMExtractionError, UniversalLLMEngine, chunk_text


class _DummyItem(BaseModel):
    name: str = Field(...)


class _DummyList(BaseModel):
    items: list[_DummyItem] = Field(default_factory=list)


class TestLLMEngine(unittest.TestCase):
    def test_chunk_text_preserves_long_content(self) -> None:
        long_text = "\n\n---\n\n".join(f"Section {i} " + ("word " * 800) for i in range(6))
        chunks = chunk_text(long_text, max_tokens=2000, overlap_tokens=100)
        self.assertGreater(len(chunks), 1)
        self.assertIn("Section 0", chunks[0])
        self.assertIn("Section 5", chunks[-1])

    def test_clean_llm_json_handles_fences_and_prose(self) -> None:
        engine = UniversalLLMEngine(config=Config(llm_model="ollama/llama3.2"))
        raw = 'Here is the result:\n```json\n{"items": [{"name": "A"}]}\n```\nDone!'
        self.assertEqual(engine._clean_llm_json(raw), '{"items": [{"name": "A"}]}')

    def test_missing_api_key_raises_explicit_error(self) -> None:
        cfg = Config(llm_model="openai/gpt-4o-mini", openai_api_key=None)
        engine = UniversalLLMEngine(config=cfg)
        with self.assertRaises(LLMExtractionError) as ctx:
            engine.extract_structured("hello world", _DummyList, "extract names")
        self.assertIn("No API key configured", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
