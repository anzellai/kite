"""A small client for `kite mcp` (JSON-RPC 2.0, one message per line)."""
import json
import os
import subprocess
import tempfile
import threading

# The longest one call may take; past it the process is killed and the call
# fails, so a test never hangs.
CALL_TIMEOUT = float(os.environ.get("KITE_E2E_CALL_TIMEOUT", "120"))


class Kite:
    def __init__(self, binary, cwd, files=(), config=None, env=None, size="24x80"):
        e = dict(os.environ)
        # Never read the user's own config.
        e["HOME"] = cwd
        e["XDG_CONFIG_HOME"] = os.path.join(cwd, ".no-config")
        e.pop("KITE_CONFIG", None)
        e["KITE_SIZE"] = size
        # Recovery files go to a cache outside the project (so the tree and
        # the pickers never see them); a test may pass its own.
        e["XDG_CACHE_HOME"] = tempfile.mkdtemp(prefix="kite-cache-")
        if env:
            e.update(env)
        self.cache = e["XDG_CACHE_HOME"]
        self.recover_dir = os.path.join(self.cache, "kite", "recover")
        args = [binary, "mcp"]
        if config:
            args += ["--config", config]
        args += list(files)
        self.proc = subprocess.Popen(
            args, cwd=cwd, env=e, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1)
        self.next_id = 0
        self.initialize = self.request("initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "kite-e2e", "version": "0"}})
        self.notify("notifications/initialized")

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def request(self, method, params=None):
        self.next_id += 1
        msg = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        timer = threading.Timer(CALL_TIMEOUT, self.proc.kill)
        timer.start()
        try:
            line = self.proc.stdout.readline()
        finally:
            timer.cancel()
        if not line:
            raise RuntimeError(f"kite mcp closed or took over {CALL_TIMEOUT:.0f} s (killed)")
        reply = json.loads(line)
        assert reply.get("id") == self.next_id, reply
        return reply

    def call(self, name, **arguments):
        reply = self.request("tools/call", {"name": name, "arguments": arguments})
        result = reply["result"]
        if result.get("isError"):
            raise RuntimeError(f"tool {name} failed: {result['content'][0]['text']}")
        return result["structuredContent"]

    # Shorthands.
    def keys(self, k):
        return self.call("keys", keys=k)

    def state(self):
        return self.call("state")

    def text(self):
        return self.call("buffer")["text"]

    def lines(self):
        return self.text().split("\n")

    def line(self, n):
        return self.call("buffer", start=n, end=n)["text"]

    def screen(self, rows=None, cols=None):
        args = {}
        if rows:
            args["rows"] = rows
        if cols:
            args["cols"] = cols
        return self.call("screen", **args)

    def recovery_files(self):
        d = self.recover_dir
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()
            self.proc.wait(timeout=10)
