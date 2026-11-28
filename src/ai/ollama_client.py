"""Ollama local LLM client — OpenAI-compatible endpoint.

Lets AutoApplier run fully local (privacy-first) without Anthropic/Groq.
Ollama must be running: `ollama serve` (default host: http://localhost:11434).

Pull models before use:
    ollama pull qwen2.5:7b           # cheap tier — scoring
    ollama pull qwen2.5:32b-instruct # quality tier — CV/cover letter
"""

import json
import logging
import time

import httpx

logger = logging.getLogger(__name__)


class OllamaClient:
    """Ollama HTTP client using the /api/chat endpoint."""

    def __init__(self, host: str = "http://localhost:11434", timeout: float = 120.0):
        self.host = host.rstrip("/")
        self.timeout = timeout
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self._client = httpx.Client(timeout=timeout)

    def complete(
        self,
        prompt: str,
        model: str = "qwen2.5:7b",
        max_tokens: int = 1024,
        system_prompt: str = "",
        temperature: float = 0.7,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        for attempt in range(3):
            try:
                r = self._client.post(f"{self.host}/api/chat", json=payload)
                r.raise_for_status()
                data = r.json()
                self.total_input_tokens += data.get("prompt_eval_count", 0)
                self.total_output_tokens += data.get("eval_count", 0)
                return data["message"]["content"]
            except httpx.HTTPError as e:
                if attempt == 2:
                    raise RuntimeError(
                        f"Ollama request failed after 3 retries: {e}. "
                        f"Is `ollama serve` running at {self.host}?"
                    )
                time.sleep(2 ** attempt)

        raise RuntimeError("Ollama API failed after 3 retries")

    def complete_json(
        self,
        prompt: str,
        model: str = "qwen2.5:7b",
        max_tokens: int = 2048,
        system_prompt: str = "",
        temperature: float = 0.3,
    ) -> dict:
        if "JSON" not in system_prompt and "json" not in prompt.lower():
            prompt += "\n\nRespond with valid JSON only, no other text."

        text = self.complete(prompt, model, max_tokens, system_prompt, temperature)

        from src.utils.security import safe_parse_json
        result = safe_parse_json(text)
        if result is None:
            logger.error("Failed to parse JSON from Ollama (%s)", model)
            logger.debug("Raw response: %s", text[:300])
            raise ValueError("Ollama returned unparseable JSON")
        return result

    @property
    def estimated_cost(self) -> float:
        """Local inference — electricity only, return 0 for budgeting."""
        return 0.0

    def close(self) -> None:
        self._client.close()
