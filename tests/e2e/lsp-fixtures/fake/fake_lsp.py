"""A language server that never settles: it answers `initialize`, then never
answers another request, and sends a log notification every millisecond.
A kite mcp call must still answer within its wait (KITE_LSP_WAIT_MS)."""
import json
import sys
import threading
import time

out = sys.stdout.buffer
lock = threading.Lock()


def send(msg):
    body = json.dumps(msg).encode()
    with lock:
        out.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        out.flush()


def flood():
    n = 0
    while True:
        n += 1
        send({"jsonrpc": "2.0", "method": "window/logMessage",
              "params": {"type": 4, "message": "tick %d" % n}})
        time.sleep(0.001)


def main():
    inp = sys.stdin.buffer
    started = False
    while True:
        length = 0
        while True:
            line = inp.readline()
            if not line:
                return
            line = line.strip()
            if not line:
                break
            if line.lower().startswith(b"content-length:"):
                length = int(line.split(b":")[1])
        msg = json.loads(inp.read(length))
        if msg.get("method") == "initialize":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {"capabilities": {
                "textDocumentSync": 1, "hoverProvider": True,
                "definitionProvider": True, "documentFormattingProvider": True}}})
        elif msg.get("method") == "initialized" and not started:
            started = True
            threading.Thread(target=flood, daemon=True).start()
        elif msg.get("method") in ("shutdown",):
            send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
        elif msg.get("method") == "exit":
            return
        # Every other request: no answer, ever.


main()
