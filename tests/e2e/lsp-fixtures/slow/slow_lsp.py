"""A slow language server, like a large project's server under load: it
answers `initialize` at once, then takes SLOW_READ seconds over every
document change before it reads the next message (so its input pipe fills
while it works), and answers a completion, semantic tokens, hover or format
request only after ANSWER_DELAY seconds. A kite mcp edit or undo must not wait
for it, and no call may pass its limit."""
import json
import sys
import threading
import time

SLOW_READ = 1.0
ANSWER_DELAY = 30.0

out = sys.stdout.buffer
lock = threading.Lock()


def send(msg):
    body = json.dumps(msg).encode()
    with lock:
        out.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        out.flush()


def later(msg_id, result):
    def run():
        time.sleep(ANSWER_DELAY)
        send({"jsonrpc": "2.0", "id": msg_id, "result": result})
    threading.Thread(target=run, daemon=True).start()


def main():
    inp = sys.stdin.buffer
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
        method = msg.get("method")
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {"capabilities": {
                "textDocumentSync": 1, "hoverProvider": True,
                "completionProvider": {"triggerCharacters": ["."]},
                "semanticTokensProvider": {
                    "legend": {"tokenTypes": ["variable"], "tokenModifiers": []},
                    "full": True, "range": True},
                "documentFormattingProvider": True}}})
        elif method in ("textDocument/didOpen", "textDocument/didChange"):
            time.sleep(SLOW_READ)
        elif method == "shutdown":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
        elif method == "exit":
            return
        elif "id" in msg:
            later(msg["id"], None)


main()
