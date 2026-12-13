"""Minimal MCP stdio client for the official Microsoft Power BI modeling server.

It lets build and validation scripts call the same tools an AI assistant would,
so the checks are repeatable. Accept Microsoft's EULA once before using it
(see docs/POWER_BI_SETUP.md); this client never accepts it for you.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
from queue import Empty, Queue
from typing import Any

PACKAGE = "@microsoft/powerbi-modeling-mcp@1.0.1"


class McpError(RuntimeError):
    pass


class PowerBIMcp:
    def __init__(self, timeout: float = 120) -> None:
        npx = shutil.which("npx")
        if not npx:
            raise McpError("Node.js (npx) is not installed")
        self.timeout = timeout
        self.next_id = 0
        self.responses: Queue[dict] = Queue()
        self.process = subprocess.Popen(
            [npx, "-y", PACKAGE, "--start"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
        )
        threading.Thread(target=self._read, daemon=True).start()
        self.server = self.request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {"elicitation": {}},
                "clientInfo": {"name": "fundlens-build", "version": "1.0"},
            },
        )["serverInfo"]
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _read(self) -> None:
        assert self.process.stdout
        for line in self.process.stdout:
            if line.startswith("{"):
                self.responses.put(json.loads(line))

    def _send(self, message: dict) -> None:
        assert self.process.stdin
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def request(self, method: str, params: dict | None = None) -> dict[str, Any]:
        self.next_id += 1
        wanted = self.next_id
        self._send({"jsonrpc": "2.0", "id": wanted, "method": method, "params": params or {}})
        while True:
            try:
                message = self.responses.get(timeout=self.timeout)
            except Empty:
                raise McpError(f"{method} timed out") from None
            if message.get("id") == wanted and "method" not in message:
                if "error" in message:
                    raise McpError(json.dumps(message["error"]))
                return message["result"]
            if "method" in message and "id" in message:
                # The server asks before the first write. The scripts only open a
                # local folder in memory, and print the question for the record.
                print("server asked:", json.dumps(message.get("params", {}))[:300])
                self._send({"jsonrpc": "2.0", "id": message["id"], "result": {"action": "decline"}})

    def tools(self) -> list[dict]:
        return self.request("tools/list")["tools"]

    def call(self, tool: str, **arguments: Any) -> Any:
        result = self.request("tools/call", {"name": tool, "arguments": arguments})
        content = "\n".join(c.get("text", "") for c in result.get("content", []))
        if result.get("isError"):
            raise McpError(content)
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return content

    def close(self) -> None:
        if self.process.stdin:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()

    def __enter__(self) -> PowerBIMcp:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
