"""Minimal stdio MCP client that drives Pare's structured dev-tool servers.

Pare (Dave-London/Pare) wraps common dev commands (pytest, ripgrep, fd, git,
...) in MCP servers that return schema-validated, compact summaries instead of
raw terminal output. A real coding agent calls e.g. the ``pytest`` tool of
``@paretools/python`` instead of running ``pytest`` in a shell. We do exactly
that here: start each needed server once via ``npx``, call the tools the
benchmark tasks specify, and capture the textual results.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Dict, Optional

# server alias -> npm package
SERVERS = {
    "python": "@paretools/python",
    "search": "@paretools/search",
}


class _Stdio:
    """One running MCP server over newline-delimited JSON-RPC."""

    def __init__(self, package: str) -> None:
        env = dict(os.environ)
        env["PATH"] = f"{Path.home()}/.local/bin:" + env.get("PATH", "")
        self.proc = subprocess.Popen(
            ["npx", "-y", package],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1, env=env,
        )
        threading.Thread(target=self._drain, daemon=True).start()
        self._id = 0
        rid = self._send("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "token-benchmark", "version": "0"},
        })
        self._read_until(rid)
        self._send("notifications/initialized", {}, notify=True)

    def _drain(self) -> None:
        assert self.proc.stderr
        for _ in self.proc.stderr:
            pass

    def _send(self, method: str, params=None, notify: bool = False) -> Optional[int]:
        assert self.proc.stdin
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        rid = None
        if not notify:
            self._id += 1
            rid = self._id
            msg["id"] = rid
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        return rid

    def _read_until(self, want_id: int, timeout: float = 300.0) -> dict:
        assert self.proc.stdout
        deadline = time.time() + timeout
        while time.time() < deadline:
            line = self.proc.stdout.readline()
            if not line:
                time.sleep(0.02)
                continue
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("id") == want_id:
                return obj
        raise TimeoutError(f"pare: no response to id={want_id}")

    def call(self, tool: str, args: dict) -> str:
        rid = self._send("tools/call", {"name": tool, "arguments": args})
        resp = self._read_until(rid)
        if "error" in resp:
            raise RuntimeError(f"pare tool {tool} error: {resp['error']}")
        parts = resp["result"].get("content", [])
        return "\n".join(p.get("text", "") for p in parts)

    def stop(self) -> None:
        self.proc.terminate()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


class PareClient:
    """Lazily start the Pare servers a task needs and route tool calls."""

    def __init__(self) -> None:
        self._servers: Dict[str, _Stdio] = {}

    def call(self, server: str, tool: str, args: dict) -> str:
        if server not in self._servers:
            self._servers[server] = _Stdio(SERVERS[server])
        return self._servers[server].call(tool, args)

    def stop(self) -> None:
        for s in self._servers.values():
            s.stop()
        self._servers.clear()
