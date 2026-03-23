"""
collaborator_tools.py
LangChain/LangGraph Tool wrappers for every Collaborator RPC method.

These are standard @tool functions — they work with:
  - LangGraph ToolNode / react-agent patterns
  - DeerFlow's tool registry (drop into src/tools/)
  - Any LangChain agent (create_tool_calling_agent, etc.)

Usage (LangGraph):
    from collaborator_tools import COLLABORATOR_TOOLS
    graph = create_react_agent(llm, tools=COLLABORATOR_TOOLS)

Usage (DeerFlow):
    Copy this file into your DeerFlow tools/ directory.
    The COLLABORATOR_TOOLS list will be picked up automatically
    if you add it to src/tools/__init__.py exports.
"""

from __future__ import annotations

import os
from typing import Annotated, Optional

from langchain_core.tools import tool

from collaborator_rpc import (
    add_file,
    add_terminal,
    agent_end,
    agent_file_touched,
    agent_start,
    list_tiles,
    move_tile,
    notify,
    ping,
    remove_tile,
)


# ── Canvas tiles ──────────────────────────────────────────────────────────────

@tool
def collaborator_open_terminal(
    cwd: Annotated[str, "Absolute path to the working directory for the new terminal"],
) -> str:
    """Open a new terminal tile on the Collaborator canvas.

    Use this whenever you need to run shell commands and want the user to
    see them visually in the Collaborator canvas.
    Returns the tile ID assigned by Collaborator.
    """
    result = add_terminal(cwd=cwd)
    tile_id = (result or {}).get("id", "unknown")
    return f"Terminal tile created (id={tile_id}) at cwd={cwd}"


@tool
def collaborator_open_file(
    file_path: Annotated[str, "Absolute path to the file to open on the canvas"],
) -> str:
    """Open a file as a viewer tile on the Collaborator canvas.

    Use this when you have read or written a file and want the user to
    immediately see its contents in the visual workspace.
    Returns the tile ID.
    """
    result = add_file(file_path=file_path)
    tile_id = (result or {}).get("id", "unknown")
    return f"File tile created (id={tile_id}) for {file_path}"


@tool
def collaborator_list_tiles() -> str:
    """Return a JSON list of all currently visible tiles on the Collaborator canvas.

    Each tile has: id, type, x, y, width, height, and optional filePath/url.
    Use this to check what's on screen before deciding where to place new tiles.
    """
    tiles = list_tiles()
    if not tiles:
        return "No tiles currently on canvas."
    return str(tiles)


@tool
def collaborator_remove_tile(
    tile_id: Annotated[str, "ID of the tile to remove (get from collaborator_list_tiles)"],
) -> str:
    """Remove a tile from the Collaborator canvas by its ID."""
    remove_tile(tile_id)
    return f"Tile {tile_id} removed."


@tool
def collaborator_move_tile(
    tile_id: Annotated[str, "ID of the tile to move"],
    x: Annotated[int, "Canvas x coordinate"],
    y: Annotated[int, "Canvas y coordinate"],
) -> str:
    """Move a tile to a new position on the Collaborator canvas."""
    move_tile(tile_id, x, y)
    return f"Tile {tile_id} moved to ({x}, {y})."


# ── Notifications ─────────────────────────────────────────────────────────────

@tool
def collaborator_notify(
    body: Annotated[str, "Notification body text to surface to the user"],
    title: Annotated[str, "Short title for the notification"] = "AI Agent",
) -> str:
    """Send a native desktop notification to the user via the Collaborator app.

    Use this to alert the user when a long-running task finishes, when you
    need approval, or when something unexpected happened.
    """
    notify(body=body, title=title)
    return f"Notification sent: [{title}] {body}"


# ── Agent session tracking ────────────────────────────────────────────────────

@tool
def collaborator_agent_start(
    session_id: Annotated[str, "Unique ID for this agent run (e.g. a UUID)"],
    cwd: Annotated[str, "Working directory the agent is operating in"],
) -> str:
    """Register the start of an agent session with Collaborator.

    Call this at the very beginning of every agent run so Collaborator can
    display a live session indicator in the UI.
    """
    agent_start(session_id=session_id, cwd=cwd)
    return f"Agent session '{session_id}' registered with Collaborator."


@tool
def collaborator_agent_file_touched(
    session_id: Annotated[str, "Agent session ID (from collaborator_agent_start)"],
    tool_name: Annotated[str, "Name of the tool that accessed the file"],
    file_path: Annotated[str, "Absolute path to the file that was read or written"],
) -> str:
    """Notify Collaborator that an agent tool read or wrote a file.

    This lets the Collaborator UI show a live file-access feed for the current
    agent session, giving the user transparency into what the agent is doing.
    """
    agent_file_touched(session_id=session_id, tool_name=tool_name, file_path=file_path)
    return f"Logged: {tool_name} → {file_path}"


@tool
def collaborator_agent_end(
    session_id: Annotated[str, "Agent session ID to close"],
) -> str:
    """Signal to Collaborator that the agent session has ended.

    Call this when the agent finishes its run (success or failure) so the
    Collaborator UI can close the live session indicator.
    """
    agent_end(session_id=session_id)
    return f"Agent session '{session_id}' closed."


# ── Health ────────────────────────────────────────────────────────────────────

@tool
def collaborator_ping() -> str:
    """Check whether the Collaborator app is running and reachable.

    Returns 'Collaborator is online' or an error string.
    """
    try:
        return "Collaborator is online." if ping() else "Collaborator ping returned false."
    except Exception as e:
        return f"Collaborator offline or unreachable: {e}"


# ── Public list of all tools (for LangGraph / DeerFlow) ──────────────────────

COLLABORATOR_TOOLS = [
    collaborator_ping,
    collaborator_notify,
    collaborator_open_terminal,
    collaborator_open_file,
    collaborator_list_tiles,
    collaborator_remove_tile,
    collaborator_move_tile,
    collaborator_agent_start,
    collaborator_agent_file_touched,
    collaborator_agent_end,
]
