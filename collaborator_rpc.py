"""
collaborator_rpc.py
Low-level client for Collaborator's named-pipe JSON-RPC server.

Works on Windows (named pipe) and macOS/Linux (unix socket).
"""

from __future__ import annotations

import getpass
import json
import os
import socket as _socket
import sys
from typing import Any


# ── Socket path resolution ────────────────────────────────────────────────────

def _pipe_path() -> str:
    """Return the platform-appropriate socket/pipe path."""
    socket_file = os.path.join(os.path.expanduser("~"), ".collaborator", "socket-path")
    if os.path.exists(socket_file):
        with open(socket_file) as f:
            return f.read().strip()
    # Fallback defaults
    if sys.platform == "win32":
        return rf"\\.\pipe\collaborator-json-rpc-{getpass.getuser()}"
    return os.path.join(os.path.expanduser("~"), ".collaborator", "ipc.sock")


# ── Transport ─────────────────────────────────────────────────────────────────

class CollaboratorRPC:
    """Thread-safe, reconnecting JSON-RPC client for Collaborator."""

    def __init__(self, timeout: float = 8.0):
        self.timeout = timeout
        self._req_id = 0

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        """Send a JSON-RPC request and return the result or raise on error."""
        pipe = _pipe_path()
        payload = json.dumps({
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
            **({"params": params} if params else {}),
        }) + "\n"

        if sys.platform == "win32":
            return self._call_win32(pipe, payload)
        return self._call_unix(pipe, payload)

    def _call_win32(self, pipe: str, payload: str) -> Any:
        with open(pipe, "r+t", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            raw = f.readline().strip()
        return self._parse(raw)

    def _call_unix(self, sock_path: str, payload: str) -> Any:
        with _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM) as sock:
            sock.settimeout(self.timeout)
            sock.connect(sock_path)
            sock.sendall(payload.encode())
            chunks: list[bytes] = []
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)
                if b"\n" in chunk:
                    break
            raw = b"".join(chunks).decode().strip()
        return self._parse(raw)

    @staticmethod
    def _parse(raw: str) -> Any:
        resp = json.loads(raw)
        if "error" in resp:
            raise RuntimeError(f"RPC error {resp['error']['code']}: {resp['error']['message']}")
        return resp.get("result")


# Singleton used by all higher-level helpers
_rpc = CollaboratorRPC()


# ── High-level helpers ────────────────────────────────────────────────────────

def ping() -> bool:
    result = _rpc.call("ping")
    return bool(result and result.get("pong"))

def notify(body: str, title: str = "Collaborator Agent") -> None:
    _rpc.call("app.notify", {"title": title, "body": body})

def add_terminal(cwd: str | None = None) -> dict:
    params: dict = {"type": "terminal"}
    if cwd:
        params["folderPath"] = cwd
    return _rpc.call("canvas.tileAdd", params)

def add_file(file_path: str) -> dict:
    return _rpc.call("canvas.tileAdd", {"type": "note", "filePath": file_path})

def list_tiles() -> list[dict]:
    return _rpc.call("canvas.tileList") or []

def remove_tile(tile_id: str) -> None:
    _rpc.call("canvas.tileRemove", {"tileId": tile_id})

def move_tile(tile_id: str, x: int, y: int) -> None:
    _rpc.call("canvas.tileMove", {"tileId": tile_id, "position": {"x": x, "y": y}})

def agent_start(session_id: str, cwd: str) -> None:
    _rpc.call("agent.sessionStart", {"session_id": session_id, "cwd": cwd})

def agent_file_touched(session_id: str, tool_name: str, file_path: str) -> None:
    _rpc.call("agent.fileTouched", {
        "session_id": session_id,
        "tool_name": tool_name,
        "file_path": file_path,
    })

def agent_end(session_id: str) -> None:
    _rpc.call("agent.sessionEnd", {"session_id": session_id})
