"""
deerflow_patch.py
Minimal patch to wire an existing DeerFlow project to LM Studio + Collaborator.

─── WHAT THIS DOES ──────────────────────────────────────────────────────────
1.  Monkey-patches the DeerFlow LLM factory so every node in the DeerFlow graph
    uses LM Studio instead of OpenAI/Anthropic.

2.  Appends COLLABORATOR_TOOLS to DeerFlow's tool list so the agent can:
      • open terminals / files on the Collaborator canvas
      • send desktop notifications
      • track file access live in the Collaborator UI

─── HOW TO USE ──────────────────────────────────────────────────────────────
At the top of your DeerFlow entrypoint (e.g. main.py or server.py) add:

    import deerflow_patch  # noqa: F401 — must be imported before DeerFlow graph

Then run DeerFlow as usual.

─── REQUIREMENTS ────────────────────────────────────────────────────────────
pip install langgraph langchain-openai langchain-core

LM Studio must be running with "Start Local Server" enabled (port 1234).
Collaborator must be running (the named-pipe server starts automatically).
"""

from __future__ import annotations

import sys
import os

# ── Make bridge modules importable ────────────────────────────────────────────
_bridge_dir = os.path.dirname(os.path.abspath(__file__))
if _bridge_dir not in sys.path:
    sys.path.insert(0, _bridge_dir)


# ── 1.  LLM patch — point DeerFlow at LM Studio ──────────────────────────────

from lm_studio import get_lm_studio_llm

try:
    import src.llms.llm as _deer_llm          # DeerFlow's central LLM factory

    _orig_factory = _deer_llm.get_llm_by_type  # type: ignore[attr-defined]

    def _patched_factory(llm_type: str):
        """Replace any DeerFlow LLM with the local LM Studio model."""
        print(f"[collaborator_bridge] LLM '{llm_type}' → LM Studio (localhost:1234)")
        return get_lm_studio_llm()

    _deer_llm.get_llm_by_type = _patched_factory       # type: ignore[attr-defined]
    print("[collaborator_bridge] ✅ DeerFlow LLM patched → LM Studio")

except ImportError:
    print("[collaborator_bridge] ⚠️  DeerFlow LLM module not found — skipping LLM patch")


# ── 2.  Tool patch — append Collaborator tools to DeerFlow ───────────────────

from collaborator_tools import COLLABORATOR_TOOLS

try:
    import src.tools as _deer_tools           # DeerFlow's tool registry

    # DeerFlow stores tools in a list or a registry depending on version.
    # Try common attribute names used in the DeerFlow codebase.
    _injected = False
    for _attr in ("tools", "all_tools", "TOOLS", "default_tools"):
        if hasattr(_deer_tools, _attr):
            existing = getattr(_deer_tools, _attr)
            if isinstance(existing, list):
                existing.extend(COLLABORATOR_TOOLS)
                _injected = True
                break

    if not _injected:
        # Fallback: expose as a module-level list that graph builders can import
        _deer_tools.COLLABORATOR_TOOLS = COLLABORATOR_TOOLS   # type: ignore[attr-defined]

    print(f"[collaborator_bridge] ✅ {len(COLLABORATOR_TOOLS)} Collaborator tools injected into DeerFlow")

except ImportError:
    print("[collaborator_bridge] ⚠️  DeerFlow tools module not found — tools not auto-injected")
    print("   Manually add COLLABORATOR_TOOLS from collaborator_tools.py to your tool list.")
