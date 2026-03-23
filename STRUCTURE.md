
# collab-bridge — File Structure & Data Flow

## Folder Layout

```
collab-bridge/
│
├── STRUCTURE.md              ← you are here — visual map of every file
├── README.md                 ← quickstart guide, embedding instructions
│
├── collaborator_rpc.py       ← [LAYER 1] Raw transport
│                               Connects to the Collaborator named pipe.
│                               Knows nothing about LangChain or LangGraph.
│
├── lm_studio.py              ← [LAYER 1] LLM factory
│                               Returns a LangChain ChatOpenAI pointed at
│                               LM Studio (http://localhost:1234/v1).
│
├── collaborator_tools.py     ← [LAYER 2] LangChain @tools
│                               Wraps every RPC call as a standard
│                               LangChain tool. COLLABORATOR_TOOLS list
│                               is exported for any consumer.
│                               Depends on: collaborator_rpc.py
│
├── langgraph_node.py         ← [LAYER 3] Full standalone graph
│                               Builds a complete LangGraph ReAct agent:
│                                 START → session_open
│                                       → agent (LM Studio)
│                                       ↔ tools (Collaborator canvas)
│                                       → session_close → END
│                               Run with: python langgraph_node.py
│                               Depends on: lm_studio.py, collaborator_tools.py
│
└── deerflow_patch.py         ← [LAYER 3] DeerFlow integration
                                One-import patch:
                                  import deerflow_patch
                                Redirects DeerFlow's LLM → LM Studio
                                Injects COLLABORATOR_TOOLS into DeerFlow
                                Depends on: lm_studio.py, collaborator_tools.py
```

---

## Data-Flow Diagram

```
  ┌──────────────────────────────────────────────────────────────┐
  │                       YOUR MACHINE                           │
  │                                                              │
  │   ┌────────────────────┐   ┌─────────────────────────────┐  │
  │   │  DeerFlow / Your   │   │       LM Studio             │  │
  │   │  LangGraph Graph   │↔──│  local OpenAI-compat API    │  │
  │   └────────┬───────────┘   │  http://localhost:1234/v1   │  │
  │            │               └─────────────────────────────┘  │
  │            │ uses COLLABORATOR_TOOLS                         │
  │            ▼                                                 │
  │   ┌────────────────────┐                                     │
  │   │  collaborator_     │                                     │
  │   │  tools.py          │  @tool wrappers (LangChain)         │
  │   └────────┬───────────┘                                     │
  │            │ calls                                           │
  │            ▼                                                 │
  │   ┌────────────────────┐                                     │
  │   │  collaborator_     │                                     │
  │   │  rpc.py            │  JSON-RPC client                    │
  │   └────────┬───────────┘                                     │
  │            │                                                 │
  │     Named Pipe (Windows)  /  Unix Socket (macOS/Linux)       │
  │     \\.\pipe\collaborator-json-rpc-<username>                │
  │     ~/.collaborator/ipc.sock                                 │
  │            │                                                 │
  │            ▼                                                 │
  │   ┌─────────────────────────────────────────────────────┐   │
  │   │            Collaborator Electron App                │   │
  │   │                                                     │   │
  │   │  canvas.tileAdd  →  opens terminal / file tile      │   │
  │   │  agent.sessionStart → live session indicator        │   │
  │   │  agent.fileTouched  → real-time file access feed    │   │
  │   │  app.notify         → desktop notification          │   │
  │   └─────────────────────────────────────────────────────┘   │
  └──────────────────────────────────────────────────────────────┘
```

---

## Dependency Graph (which file imports which)

```
langgraph_node.py
    └── lm_studio.py            (get_lm_studio_llm)
    └── collaborator_tools.py
            └── collaborator_rpc.py    (core transport)

deerflow_patch.py
    └── lm_studio.py
    └── collaborator_tools.py
            └── collaborator_rpc.py
```

---

## Available RPC Methods (what the LLM can call)

| Tool name | RPC method | What it does |
|---|---|---|
| `collaborator_ping` | `ping` | Health-check |
| `collaborator_notify` | `app.notify` | Desktop notification |
| `collaborator_open_terminal` | `canvas.tileAdd` | New terminal tile on canvas |
| `collaborator_open_file` | `canvas.tileAdd` | New file viewer tile |
| `collaborator_list_tiles` | `canvas.tileList` | List all visible tiles |
| `collaborator_remove_tile` | `canvas.tileRemove` | Remove a tile by ID |
| `collaborator_move_tile` | `canvas.tileMove` | Reposition a tile |
| `collaborator_agent_start` | `agent.sessionStart` | Register agent session |
| `collaborator_agent_file_touched` | `agent.fileTouched` | Log file read/write |
| `collaborator_agent_end` | `agent.sessionEnd` | Close agent session |

---

## How to Run

```bash
cd collab-bridge

# 1. Make sure Collaborator is open
# 2. Make sure LM Studio has a model loaded and "Start Server" is pressed

# Standalone quick test
python langgraph_node.py

# Or as a DeerFlow patch — add ONE line to your DeerFlow main.py:
import deerflow_patch
```
