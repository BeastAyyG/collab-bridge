"""
langgraph_node.py
A plug-and-play LangGraph node that:
  1. Routes tool calls to Collaborator's canvas (visuals/terminal/files)
  2. Calls LM Studio for all LLM inference
  3. Tracks agent sessions + file access live in the Collaborator UI
  4. Is compatible with DeerFlow's graph structure

─────────────────────────────────────────────────────────────
Quick start — standalone ReAct agent:

    python langgraph_node.py

─────────────────────────────────────────────────────────────
Embed into DeerFlow or any existing LangGraph graph:

    from langgraph_node import build_collaborator_graph, AgentState

    graph = build_collaborator_graph()
    result = graph.invoke({"messages": [HumanMessage("Summarise foo.py")]})

─────────────────────────────────────────────────────────────
DeerFlow drop-in:

    In src/graph/builder.py (or wherever you build the graph), replace
    the LLM creation line and add COLLABORATOR_TOOLS to your tool list:

    from collaborator_bridge.lm_studio import get_lm_studio_llm
    from collaborator_bridge.collaborator_tools import COLLABORATOR_TOOLS

    llm = get_lm_studio_llm()
    all_tools = your_existing_tools + COLLABORATOR_TOOLS
"""

from __future__ import annotations

import uuid
import os
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from lm_studio import get_lm_studio_llm
from collaborator_tools import COLLABORATOR_TOOLS
import collaborator_rpc as rpc


# ── State ─────────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    """Shared state passed between every node in the graph."""
    messages: Annotated[list[BaseMessage], add_messages]
    session_id: str          # Unique ID for this agent run; shown in Collaborator UI
    cwd: str                 # Working directory the agent operates in


# ── LLM ───────────────────────────────────────────────────────────────────────

llm = get_lm_studio_llm()
llm_with_tools = llm.bind_tools(COLLABORATOR_TOOLS)


# ── Nodes ─────────────────────────────────────────────────────────────────────

async def agent_node(state: AgentState, config: RunnableConfig) -> dict:
    """Core reasoning node — calls LM Studio and returns tool calls or a final answer."""
    response = await llm_with_tools.ainvoke(state["messages"], config)
    return {"messages": [response]}


async def session_open_node(state: AgentState, config: RunnableConfig) -> dict:
    """Register the session with Collaborator so it shows up in the UI."""
    try:
        rpc.agent_start(
            session_id=state["session_id"],
            cwd=state["cwd"],
        )
        rpc.notify(
            body=f"Agent session started in {state['cwd']}",
            title="🤖 Collaborator Agent",
        )
    except Exception as e:
        print(f"[collaborator] Could not register session: {e}")
    return {}


async def session_close_node(state: AgentState, config: RunnableConfig) -> dict:
    """Close the session in the Collaborator UI when the agent finishes."""
    try:
        rpc.agent_end(session_id=state["session_id"])
        rpc.notify(
            body="Agent session completed.",
            title="✅ Collaborator Agent",
        )
    except Exception as e:
        print(f"[collaborator] Could not close session: {e}")
    return {}


# ── Router ────────────────────────────────────────────────────────────────────

def route_after_agent(state: AgentState) -> str:
    """Continue to tool execution if the LLM issued tool calls, else finish."""
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "tools"
    return "session_close"


# ── Graph assembly ────────────────────────────────────────────────────────────

def build_collaborator_graph() -> Any:
    """
    Build and compile the LangGraph agent graph.

    Returns a compiled graph ready to call with:
        graph.invoke({"messages": [...], "session_id": "...", "cwd": "..."})

    or as a streaming graph:
        async for event in graph.astream(...):
            ...
    """
    tool_node = ToolNode(COLLABORATOR_TOOLS)

    builder = StateGraph(AgentState)

    builder.add_node("session_open", session_open_node)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", tool_node)
    builder.add_node("session_close", session_close_node)

    builder.add_edge(START, "session_open")
    builder.add_edge("session_open", "agent")
    builder.add_conditional_edges("agent", route_after_agent, {
        "tools": "tools",
        "session_close": "session_close",
    })
    builder.add_edge("tools", "agent")   # loop back after tools
    builder.add_edge("session_close", END)

    return builder.compile()


# ── CLI quick-test ────────────────────────────────────────────────────────────

async def main() -> None:
    import asyncio

    cwd = os.getcwd()
    session_id = str(uuid.uuid4())

    graph = build_collaborator_graph()

    print(f"\n🚀  Collaborator Agent starting (session={session_id})")
    print(f"   LM Studio → http://localhost:1234/v1")
    print(f"   CWD       → {cwd}\n")

    user_message = input("You: ").strip()
    if not user_message:
        user_message = "List the tiles on the canvas and open a terminal in my home directory."

    result = await graph.ainvoke({
        "messages": [HumanMessage(content=user_message)],
        "session_id": session_id,
        "cwd": cwd,
    })

    final_msg = result["messages"][-1]
    print(f"\n🤖 Agent: {final_msg.content}\n")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
