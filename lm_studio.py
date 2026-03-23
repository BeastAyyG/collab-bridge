"""
lm_studio.py
Convenience factory for an LM Studio–backed LangChain chat model.

LM Studio exposes a local OpenAI-compatible REST API at http://localhost:1234/v1.
Drop this in as a replacement for any ChatOpenAI / ChatAnthropic instance.
"""

from __future__ import annotations

import os

from langchain_openai import ChatOpenAI


def get_lm_studio_llm(
    model: str = "local-model",          # Model name as shown in LM Studio
    base_url: str | None = None,         # Override only if LM Studio runs on a different port
    temperature: float = 0.3,
    max_tokens: int = 4096,
    streaming: bool = True,
) -> ChatOpenAI:
    """
    Return a LangChain ChatOpenAI wired to the local LM Studio server.

    Usage::

        from lm_studio import get_lm_studio_llm
        llm = get_lm_studio_llm()

    Works transparently with LangGraph, DeerFlow, and any other
    LangChain-compatible graph/chain.
    """
    resolved_url = (
        base_url
        or os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
    )
    return ChatOpenAI(
        base_url=resolved_url,
        api_key="lm-studio",             # LM Studio ignores this but OpenAI client requires it
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        streaming=streaming,
    )
