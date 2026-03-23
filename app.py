"""
app.py — Collab Bridge Dashboard (Textual TUI)

A fully self-contained terminal application that:
  • Shows live connection status for Collaborator and LM Studio
  • Lists all tiles currently on the Collaborator canvas
  • Lets you type a prompt and run an AI agent (LangGraph + LM Studio)
  • Streams agent reasoning live to the screen
  • Sends notifications and opens tiles in Collaborator as the agent works

Run:  python app.py
"""
from __future__ import annotations

import asyncio
import getpass
import os
import sys
import uuid
from datetime import datetime

import httpx
from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, ScrollableContainer, Vertical
from textual.reactive import reactive
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    Log,
    RichLog,
    Static,
)

# Add the bridge directory to path so imports always resolve
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import collaborator_rpc as rpc
from langgraph_node import build_collaborator_graph
from langchain_core.messages import HumanMessage


# ── Helpers ───────────────────────────────────────────────────────────────────

async def check_lm_studio() -> bool:
    url = os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get(f"{url}/models")
            return r.status_code == 200
    except Exception:
        return False


def check_collaborator() -> bool:
    try:
        return rpc.ping()
    except Exception:
        return False


def format_tile(t: dict) -> str:
    tile_type = t.get("type", "?").upper()
    tile_id = t.get("id", "?")[:8]
    path = t.get("filePath") or t.get("folderPath") or t.get("url", "")
    label = os.path.basename(path) if path else f"id:{tile_id}"
    x = int(t.get("x", 0))
    y = int(t.get("y", 0))
    return f"[{tile_type}] {label}  @({x},{y})"


# ── Widgets ───────────────────────────────────────────────────────────────────

STATUS_OK  = "✅"
STATUS_ERR = "❌"
STATUS_CHK = "⏳"


class StatusBar(Static):
    """Top-of-screen connection status panel."""
    collab_ok: reactive[bool | None] = reactive(None)
    lmstudio_ok: reactive[bool | None] = reactive(None)

    def _render_status(self, name: str, ok: bool | None) -> str:
        icon = STATUS_CHK if ok is None else (STATUS_OK if ok else STATUS_ERR)
        state = "checking…" if ok is None else ("online" if ok else "offline")
        return f"{icon} {name}: {state}"

    def render(self) -> str:
        collab = self._render_status("Collaborator", self.collab_ok)
        lm = self._render_status("LM Studio", self.lmstudio_ok)
        return f"  {collab}      {lm}"


class TilePanel(Static):
    """Live list of tiles on the canvas."""
    tiles: reactive[list[dict]] = reactive([])

    def render(self) -> str:
        if not self.tiles:
            return "[dim]No tiles on canvas.[/dim]"
        lines = [f"  {format_tile(t)}" for t in self.tiles]
        return "\n".join(lines)


# ── Main App ──────────────────────────────────────────────────────────────────

CSS = """
Screen {
    background: rgb(5, 8, 5);
    color: rgb(51, 255, 51);
}

Header {
    background: rgb(10, 20, 10);
    color: rgb(51, 255, 51);
    text-style: bold;
}

Footer {
    background: rgb(10, 20, 10);
    color: rgb(30, 150, 30);
}

#status-bar {
    background: rgb(10, 20, 10);
    color: rgb(51, 255, 51);
    height: 1;
    padding: 0 1;
}

#left-panel {
    width: 36;
    border-right: solid rgb(51, 255, 51);
}

#tile-header {
    background: rgb(10, 20, 10);
    color: rgb(51, 255, 51);
    text-style: bold;
    padding: 0 1;
    height: 1;
}

#tile-list {
    padding: 1;
    color: rgb(51, 255, 51);
}

#right-panel {
    border: none;
}

#agent-log {
    border: solid rgba(51, 255, 51, 0.4);
    background: rgb(5, 8, 5);
    color: rgb(51, 255, 51);
    height: 1fr;
    margin: 0 0 1 0;
}

#input-row {
    height: 3;
    background: rgb(10, 20, 10);
}

#prompt-input {
    background: rgb(5, 8, 5);
    color: rgb(51, 255, 51);
    border: solid rgba(51, 255, 51, 0.6);
    width: 1fr;
}

#prompt-input:focus {
    border: solid rgb(51, 255, 51);
}

#run-btn {
    background: rgb(51, 255, 51);
    color: rgb(5, 8, 5);
    text-style: bold;
    width: 12;
    margin-left: 1;
}

#run-btn:hover {
    background: rgb(30, 210, 30);
}

#run-btn:disabled {
    background: rgb(15, 60, 15);
    color: rgb(30, 100, 30);
}

#refresh-btn {
    background: transparent;
    color: rgb(51, 255, 51);
    border: solid rgba(51, 255, 51, 0.4);
    width: 12;
    margin: 0 1 1 1;
    height: 1;
}

#section-label {
    color: rgb(30, 150, 30);
    text-style: bold;
    padding: 0 1;
    height: 1;
}
"""


class CollabBridgeApp(App):
    """Collab Bridge — AI Agent Dashboard"""

    TITLE = "collab-bridge"
    SUB_TITLE = "Collaborator × LM Studio × LangGraph"
    CSS = CSS

    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit", priority=True),
        Binding("ctrl+r", "refresh_tiles", "Refresh tiles"),
        Binding("enter", "run_agent", "Run agent", show=False),
    ]

    _agent_running: reactive[bool] = reactive(False)

    # ── Layout ────────────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Header()
        yield StatusBar(id="status-bar")
        with Horizontal():
            with Vertical(id="left-panel"):
                yield Static("  CANVAS TILES", id="tile-header")
                yield Button("⟳ Refresh", id="refresh-btn", variant="default")
                yield ScrollableContainer(TilePanel(id="tile-list"))
            with Vertical(id="right-panel"):
                yield Static("  AGENT LOG", id="section-label")
                yield RichLog(id="agent-log", highlight=True, markup=True, wrap=True)
                with Horizontal(id="input-row"):
                    yield Input(
                        placeholder="Ask the agent anything… (Enter to run)",
                        id="prompt-input",
                    )
                    yield Button("▶ Run", id="run-btn", variant="success")
        yield Footer()

    # ── Startup ───────────────────────────────────────────────────────────────

    def on_mount(self) -> None:
        self.check_connections()
        self.refresh_tiles_poll()

    @work(exclusive=False)
    async def check_connections(self) -> None:
        status = self.query_one(StatusBar)
        collab = await asyncio.to_thread(check_collaborator)
        status.collab_ok = collab

        lm = await check_lm_studio()
        status.lmstudio_ok = lm

        log = self.query_one(RichLog)
        if collab:
            log.write("[green]✅ Collaborator connected[/green]")
        else:
            log.write("[red]❌ Collaborator not reachable — is the app running?[/red]")

        if lm:
            log.write("[green]✅ LM Studio connected[/green]")
        else:
            log.write("[yellow]⚠️  LM Studio offline — start it and load a model[/yellow]")

    @work(exclusive=False)
    async def refresh_tiles_poll(self) -> None:
        """Poll tiles every 5 seconds."""
        while True:
            await self._load_tiles()
            await asyncio.sleep(5)

    async def _load_tiles(self) -> None:
        try:
            tiles = await asyncio.to_thread(rpc.list_tiles)
            self.query_one(TilePanel).tiles = tiles or []
        except Exception:
            pass

    # ── Actions ───────────────────────────────────────────────────────────────

    @on(Button.Pressed, "#refresh-btn")
    async def action_refresh_tiles(self) -> None:
        await self._load_tiles()

    @on(Button.Pressed, "#run-btn")
    async def on_run_btn(self) -> None:
        await self._start_agent()

    async def action_run_agent(self) -> None:
        await self._start_agent()

    @on(Input.Submitted, "#prompt-input")
    async def on_prompt_submitted(self) -> None:
        await self._start_agent()

    async def _start_agent(self) -> None:
        if self._agent_running:
            return
        prompt = self.query_one("#prompt-input", Input).value.strip()
        if not prompt:
            return
        self.query_one("#prompt-input", Input).value = ""
        self._run_agent(prompt)

    @work(exclusive=True, thread=False)
    async def _run_agent(self, prompt: str) -> None:
        log = self.query_one(RichLog)
        btn = self.query_one("#run-btn", Button)
        self._agent_running = True
        btn.disabled = True

        session_id = str(uuid.uuid4())[:8]
        cwd = os.getcwd()
        ts = datetime.now().strftime("%H:%M:%S")

        log.write(f"\n[dim]{ts}[/dim] [bold green]▶ Agent start[/bold green]  session={session_id}")
        log.write(f"[dim]  You:[/dim] {prompt}")
        log.write("[dim]─────────────────────────────────────────[/dim]")

        try:
            graph = build_collaborator_graph()
            result = await graph.ainvoke(
                {
                    "messages": [HumanMessage(content=prompt)],
                    "session_id": session_id,
                    "cwd": cwd,
                }
            )
            final = result["messages"][-1]
            log.write(f"[bold green]🤖 Agent:[/bold green] {final.content}")
        except Exception as e:
            log.write(f"[bold red]✗ Error:[/bold red] {e}")
        finally:
            btn.disabled = False
            self._agent_running = False
            await self._load_tiles()
            ts2 = datetime.now().strftime("%H:%M:%S")
            log.write(f"[dim]{ts2}  Agent finished.[/dim]\n")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    app = CollabBridgeApp()
    app.run()


if __name__ == "__main__":
    main()
