"""Universal LLM extraction engine with token-aware chunking, validation, and explicit errors."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, List, Optional, Type, TypeVar

from pydantic import BaseModel

from .config import Config

logger = logging.getLogger("omniextract.llm")

T = TypeVar("T", bound=BaseModel)


class LLMExtractionError(RuntimeError):
    """Raised when an LLM extraction call fails after all retries."""


def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    """Counts tokens using tiktoken when available, falling back to a 4-chars/token estimate."""
    try:
        import tiktoken

        try:
            enc = tiktoken.encoding_for_model(model.split("/")[-1])
        except Exception:
            enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return max(1, len(text) // 4)


def chunk_text(
    text: str,
    max_tokens: int = 12000,
    overlap_tokens: int = 300,
    model: str = "gpt-4o-mini",
) -> List[str]:
    """Splits long text into overlapping chunks without silently dropping content."""
    if not text:
        return []
    total = count_tokens(text, model=model)
    if total <= max_tokens:
        return [text]

    # Prefer splitting along page separators / double newlines
    max_chars = max(1000, max_tokens * 4)
    overlap_chars = max(0, min(overlap_tokens * 4, max_chars // 4))

    chunks: List[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(length, start + max_chars)
        if end < length:
            # Snap backwards to a clean boundary
            for sep in ("\n\n---\n\n", "\n\n", "\n", " "):
                boundary = text.rfind(sep, start + max_chars // 2, end)
                if boundary != -1:
                    end = boundary + len(sep)
                    break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= length:
            break
        start = max(end - overlap_chars, start + 1)

    return chunks


@dataclass
class LLMCallOutcome:
    """Structured outcome including token usage and errors (no silent swallowing)."""

    data: Any
    chunks_processed: int = 1
    chunks_failed: int = 0
    errors: List[str] = field(default_factory=list)


class UniversalLLMEngine:
    """Invokes any LiteLLM-supported model and enforces Pydantic-validated structured outputs."""

    def __init__(self, config: Config | None = None, model: str | None = None):
        self.config = config or Config.load()
        self.model = model or self.config.llm_model

    def _call_completion(self, messages: list[dict[str, str]]) -> str:
        api_key = self.config.get_active_api_key(self.model)
        provider = self.config.get_provider(self.model)

        if not api_key and provider != "ollama":
            raise LLMExtractionError(
                f"No API key configured for model '{self.model}' (provider: {provider}). "
                "Set it in .env, pass it in the UI, or switch to a local Ollama model (e.g., ollama/llama3.2)."
            )

        try:
            import litellm
        except ImportError as exc:
            raise LLMExtractionError(
                "AI extraction requires 'litellm'. Install it via: pip install omniextract[ai]"
            ) from exc

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
        }
        if api_key:
            kwargs["api_key"] = api_key
        if provider == "ollama":
            kwargs["api_base"] = self.config.ollama_base_url

        try:
            kwargs["response_format"] = {"type": "json_object"}
            response = litellm.completion(**kwargs)
        except Exception as fmt_err:
            # Some providers/models reject response_format; retry once without it only if that's the issue
            msg = str(fmt_err).lower()
            if "response_format" in msg or "json_object" in msg or "unsupported" in msg:
                kwargs.pop("response_format", None)
                response = litellm.completion(**kwargs)
            else:
                raise

        return response.choices[0].message.content or "{}"

    def extract_structured(
        self,
        text_content: str,
        target_schema: Type[T],
        instruction_prompt: str,
        source_url: str = "",
        max_retries: int = 2,
        max_chunk_tokens: int = 12000,
        raise_on_failure: bool = True,
    ) -> T:
        """Extracts validated structured items across all chunks of ``text_content``."""
        outcome = self.extract_structured_with_meta(
            text_content=text_content,
            target_schema=target_schema,
            instruction_prompt=instruction_prompt,
            source_url=source_url,
            max_retries=max_retries,
            max_chunk_tokens=max_chunk_tokens,
        )
        if outcome.errors and outcome.chunks_failed == outcome.chunks_processed and raise_on_failure:
            raise LLMExtractionError("; ".join(outcome.errors))
        return outcome.data

    def extract_structured_with_meta(
        self,
        text_content: str,
        target_schema: Type[T],
        instruction_prompt: str,
        source_url: str = "",
        max_retries: int = 2,
        max_chunk_tokens: int = 12000,
    ) -> LLMCallOutcome:
        """Chunk-aware extraction returning both merged validated data and error telemetry."""
        chunks = chunk_text(text_content, max_tokens=max_chunk_tokens, model=self.model)
        if not chunks:
            return LLMCallOutcome(data=target_schema.model_validate({"items": []}), chunks_processed=0)

        schema_json = json.dumps(target_schema.model_json_schema(), indent=2)
        system_prompt = (
            "You are a precise Web Data Extraction engine. Extract strictly accurate facts "
            "supported by the provided text matching the JSON Schema.\n"
            "RULES:\n"
            "1. Only extract facts supported by the text. Never hallucinate.\n"
            "2. Fill all available fields; use empty strings if unknown.\n"
            "3. Return ONLY a valid JSON object matching the JSON Schema. No markdown fences or prose."
        )

        merged_items: List[Any] = []
        errors: List[str] = []
        chunks_failed = 0

        for idx, chunk in enumerate(chunks, 1):
            user_prompt = (
                f"SOURCE URL: {source_url}\n"
                f"CHUNK: {idx}/{len(chunks)}\n\n"
                f"EXTRACTION TASK: {instruction_prompt}\n\n"
                f"TARGET JSON SCHEMA:\n{schema_json}\n\n"
                f'CONTENT:\n"""\n{chunk}\n"""\n\n'
                "Return the JSON object now."
            )
            last_error: Optional[Exception] = None
            chunk_ok = False

            for attempt in range(max_retries + 1):
                try:
                    raw_content = self._call_completion(
                        [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ]
                    )
                    cleaned_json = self._clean_llm_json(raw_content)
                    parsed_data = json.loads(cleaned_json)
                    validated = target_schema.model_validate(parsed_data)
                    merged_items.extend(getattr(validated, "items", []))
                    chunk_ok = True
                    break
                except Exception as exc:
                    last_error = exc
                    logger.warning(
                        f"Chunk {idx}/{len(chunks)} attempt {attempt + 1} failed: {exc}"
                    )
                    if isinstance(exc, LLMExtractionError) and (
                        "No API key" in str(exc) or "requires 'litellm'" in str(exc)
                    ):
                        # Don't waste retries on configuration/dependency errors
                        break
                    user_prompt += (
                        f"\n\nPREVIOUS ATTEMPT FAILED WITH ERROR: {exc}\n"
                        "Fix the format so it strictly matches the JSON Schema and return JSON only."
                    )

            if not chunk_ok:
                chunks_failed += 1
                errors.append(f"Chunk {idx}/{len(chunks)} failed: {last_error}")

        merged_model = target_schema.model_validate({"items": merged_items})
        return LLMCallOutcome(
            data=merged_model,
            chunks_processed=len(chunks),
            chunks_failed=chunks_failed,
            errors=errors,
        )

    def extract_batch_raw(
        self,
        text_content: str,
        target_schemas: dict[str, tuple[str, dict[str, Any]]],
        source_url: str = "",
        max_retries: int = 2,
        max_chunk_tokens: int = 12000,
    ) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
        """Extracts multiple target schemas in ONE pass per chunk to cut token usage dramatically."""
        chunks = chunk_text(text_content, max_tokens=max_chunk_tokens, model=self.model)
        aggregated: dict[str, list[dict[str, Any]]] = {k: [] for k in target_schemas}
        errors: list[str] = []

        if not chunks:
            return aggregated, errors

        bundle_spec = {
            key: {"instruction": instr, "item_schema": schema}
            for key, (instr, schema) in target_schemas.items()
        }
        spec_json = json.dumps(bundle_spec, indent=2)

        system_prompt = (
            "You are a precise Web Data Extraction engine. Extract multiple target lists "
            "simultaneously from the provided content.\n"
            "Return ONLY a single JSON object whose top-level keys match the requested target keys, "
            "and each value is a JSON array of item objects matching that target's item_schema. "
            "Never hallucinate; leave arrays empty when nothing matches."
        )

        for idx, chunk in enumerate(chunks, 1):
            user_prompt = (
                f"SOURCE URL: {source_url}\n"
                f"CHUNK: {idx}/{len(chunks)}\n\n"
                f"TARGETS SPECIFICATION:\n{spec_json}\n\n"
                f'CONTENT:\n"""\n{chunk}\n"""\n\n'
                "Return the JSON object with all requested top-level keys now."
            )
            last_error: Optional[Exception] = None
            chunk_ok = False

            for attempt in range(max_retries + 1):
                try:
                    raw = self._call_completion(
                        [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ]
                    )
                    parsed = json.loads(self._clean_llm_json(raw))
                    if not isinstance(parsed, dict):
                        raise ValueError("Expected top-level JSON object.")
                    for key in target_schemas:
                        val = parsed.get(key, [])
                        if isinstance(val, dict) and isinstance(val.get("items"), list):
                            val = val["items"]
                        if isinstance(val, list):
                            aggregated[key].extend(item for item in val if isinstance(item, dict))
                    chunk_ok = True
                    break
                except Exception as exc:
                    last_error = exc
                    if isinstance(exc, LLMExtractionError) and (
                        "No API key" in str(exc) or "requires 'litellm'" in str(exc)
                    ):
                        break
                    user_prompt += (
                        f"\n\nPREVIOUS ATTEMPT FAILED: {exc}\n"
                        "Return valid JSON object with each target key mapped to a list of objects."
                    )

            if not chunk_ok:
                errors.append(f"Batch chunk {idx}/{len(chunks)} failed: {last_error}")

        return aggregated, errors

    def _clean_llm_json(self, raw: str) -> str:
        """Removes Markdown code fences or surrounding commentary from LLM JSON responses."""
        stripped = (raw or "").strip()
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", stripped)
        if match:
            return match.group(1).strip()
        # Fallback: extract outer JSON object if extra prose surrounds it
        first = stripped.find("{")
        last = stripped.rfind("}")
        if first != -1 and last != -1 and last > first:
            return stripped[first : last + 1]
        return stripped
