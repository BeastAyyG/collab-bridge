# Collab Bridge

> Connect **Collaborator** + **LM Studio** + **LangGraph** / **DeerFlow** into one local AI stack — runs fully offline, zero cloud.

---

## What it does

```
  LangGraph / DeerFlow Agent
       │
       │  reasons with
       ▼
  LM Studio  (local LLM, OpenAI-compat API)
       │
       │  controls via JSON-RPC named pipe
       ▼
  Collaborator Electron App
    • opens terminals / files on the canvas
    • shows live agent session indicator
    • sends desktop notifications
```

---

## Requirements

| Requirement | Where to get it |
|---|---|
| Python 3.11+ | https://python.org |
| [Collaborator](https://github.com/collaborator-ai/collab-public) | Must be **running** |
| [LM Studio](https://lmstudio.ai) | Must have a model loaded + **Start Server** pressed |

---

## Install

### Option A — pip (recommended)

```bash
pip install collab-bridge
collab-bridge          # launches the TUI dashboard
```

### Option B — clone and run

```bash
git clone https://github.com/BeastAyyG/collab-bridge
cd collab-bridge
pip install -r requirements.txt
python app.py
```

### Option C — Windows double-click

Download the repo as a ZIP, extract it, then **double-click `launch.bat`**.  
It installs dependencies automatically and opens the dashboard.

---

## Dashboard

```
┌─────────────────────────────────────────────────────────────────────┐
│  collab-bridge  ✅ Collaborator: online    ✅ LM Studio: online     │
├──────────────────────┬──────────────────────────────────────────────┤
│  CANVAS TILES        │  AGENT LOG                                   │
│                      │                                              │
│  [TERMINAL] ~        │  01:48:31  ▶ Agent start  session=a1b2      │
│  [NOTE] README.md    │  You: Open a terminal in my project dir      │
│  ⟳ Refresh          │  ─────────────────────────────────────────   │
│                      │  🤖 Agent: Terminal opened at C:\project     │
│                      │                                              │
│                      │  01:48:45  Agent finished.                   │
├──────────────────────┴──────────────────────────────────────────────┤
│  Prompt: Ask the agent anything…                        ▶ Run       │
└─────────────────────────────────────────────────────────────────────┘
```

**Keyboard shortcuts:**  `Ctrl+R` — refresh tiles  |  `Ctrl+Q` — quit  |  `Enter` — run agent

---

## DeerFlow integration

Add **one line** to the top of your DeerFlow `main.py` or `server.py`:

```python
import deerflow_patch   # redirects LLM → LM Studio, injects canvas tools
```

DeerFlow now runs on your local model and can control the Collaborator canvas.

---

## Embed in your own LangGraph graph

```python
from collab_bridge import build_collaborator_graph, AgentState
from langchain_core.messages import HumanMessage
import asyncio, uuid, os

graph = build_collaborator_graph()

result = asyncio.run(graph.ainvoke({
    "messages": [HumanMessage("Open a terminal and list my Desktop files")],
    "session_id": str(uuid.uuid4()),
    "cwd": os.getcwd(),
}))
print(result["messages"][-1].content)
```

---

## Available Collaborator Tools

The LLM can call any of these during a run:

| Tool | What it does |
|---|---|
| `collaborator_ping` | Check Collaborator is reachable |
| `collaborator_notify` | Send a native desktop notification |
| `collaborator_open_terminal` | Open a terminal tile on the canvas |
| `collaborator_open_file` | Open a file viewer tile |
| `collaborator_list_tiles` | List all tiles on the canvas |
| `collaborator_remove_tile` | Remove a tile by ID |
| `collaborator_move_tile` | Move a tile to canvas coordinates |
| `collaborator_agent_start` | Register an agent session in the UI |
| `collaborator_agent_file_touched` | Log a file read/write live |
| `collaborator_agent_end` | Close the agent session |

---

## Configuration

| Environment variable | Default | Description |
|---|---|---|
| `LM_STUDIO_BASE_URL` | `http://localhost:1234/v1` | Change if LM Studio runs on a different port |

---

## License

MIT
