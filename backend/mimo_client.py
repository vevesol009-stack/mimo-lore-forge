"""MiMo API client with thinking-mode bypass.

Pitfall fixed here: MiMo v2.5-pro returns reasoning_content in the response
and expects it back on subsequent turns. Most clients don't handle that
roundtrip and get HTTP 400. We sidestep by passing
chat_template_kwargs.enable_thinking=False which routes through the same
deep model but emits content directly.
"""
from __future__ import annotations
import os
import httpx
from typing import Any


class MiMoClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 600.0,
    ):
        self.api_key = api_key or os.getenv("MIMO_API_KEY", "")
        if not self.api_key:
            raise RuntimeError("MIMO_API_KEY not set")
        self.base_url = base_url or os.getenv(
            "MIMO_BASE_URL", "https://token-plan-sgp.xiaomimimo.com/v1"
        )
        self.timeout = timeout

    async def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        enable_thinking: bool = False,
        response_format: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            # Critical: bypass the reasoning_content roundtrip bug.
            # When True, MiMo emits reasoning_tokens you can read but doesn't
            # require you to echo them back next turn.
            "chat_template_kwargs": {"enable_thinking": enable_thinking},
        }
        if response_format:
            payload["response_format"] = response_format

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            r.raise_for_status()
            return r.json()

    @staticmethod
    def extract(response: dict[str, Any]) -> tuple[str, str, int, int]:
        """Return (content, reasoning, total_tokens, reasoning_tokens)."""
        msg = response["choices"][0]["message"]
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning_content") or ""
        usage = response.get("usage", {})
        total = usage.get("total_tokens", 0)
        reasoning_tokens = usage.get("completion_tokens_details", {}).get(
            "reasoning_tokens", 0
        )
        return content, reasoning, total, reasoning_tokens
