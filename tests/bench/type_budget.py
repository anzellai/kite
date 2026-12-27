"""`kite mcp` type and call budget.

Usage: python3 -B -I tests/bench/type_budget.py <kite-binary>

1. `type` puts text in as one paste: 40,000 lines of "a" and a 1 MB Python
   file each go in within TYPE_BUDGET_S, exactly as given (no auto-indent, no
   auto-pairs, a tab stays a tab), and one `u` takes all of it out again.
   Before this guard `type` ran one update per character: 10,000 lines took
   11 s and 40,000 lines over 200 s (each character cost the whole line count).
2. No call answers later than its limit (KITE_MCP_CALL_MS): a `keys` call of
   300,000 keys and a `type` call with `keys: true` of 400,000 characters,
   with the limit set to LIMIT_MS, both stop at it and answer an error that
   says how many ran; a [commands] entry that sleeps 30 s stops at it too.
"""
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "e2e"))
from kite_mcp import Kite  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_scale import SCALE  # noqa: E402

TYPE_BUDGET_S = round(5.0 * SCALE, 2)
LIMIT_MS = 2000
# The limit, plus the one key that runs when it passes, plus the answer.
LIMIT_SLACK_S = 2.0


def python_source(size):
    unit = "".join(
        f"def f{i}(x, y):\n    if x > {i}:\n        return [x, y, {{'k': \"v{i}\"}}]\n"
        f"    \treturn (x + y) * {i}  # (note)\n\n" for i in range(50))
    out = []
    n = 0
    while n < size:
        out.append(unit)
        n += len(unit)
    return "".join(out)[:size]


def main():
    binary = os.path.abspath(sys.argv[1])
    bad = []
    d = tempfile.mkdtemp(prefix="kite-type-budget-")
    try:
        cases = [
            ("40,000 lines", "a.txt", "a\n" * 40000),
            ("1 MB Python file", "b.py", python_source(1_000_000)),
        ]
        # No language server for b.py: the budget is Kite's own (#19).
        no_lsp = os.path.join(d, "no-lsp.toml")
        with open(no_lsp, "w") as f:
            f.write("[lsp.python]\nenabled = false\n")
        for label, name, text in cases:
            k = Kite(binary, d, files=[name], size="40x120", config=no_lsp)
            try:
                t0 = time.perf_counter()
                k.call("type", text=text)
                took = time.perf_counter() - t0
                got = k.text()
                # Into an empty buffer (one empty line): the text, then that line.
                want = text + "\n"
                ok = got == want
                print(f"type {label}: {took:.2f} s, exact={ok}")
                if took > TYPE_BUDGET_S:
                    bad.append(f"type {label}: {took:.2f} s, budget {TYPE_BUDGET_S} s")
                if not ok:
                    bad.append(f"type {label}: the text is not exactly what was typed")
                s = k.keys("u")
                if k.text() not in ("", "\n"):
                    bad.append(f"type {label}: one u does not take it all out ({s['message']!r})")
            finally:
                k.close()
        # The call limit.
        k = Kite(binary, d, files=["c.txt"], size="40x120",
                 env={"KITE_MCP_CALL_MS": str(LIMIT_MS)})
        try:
            for label, call in [
                ("keys 300,000 keys", lambda: k.request("tools/call", {
                    "name": "keys", "arguments": {"keys": "ia<esc>" * 100000}})),
                ("type keys: true 400,000 characters", lambda: k.request("tools/call", {
                    "name": "type", "arguments": {"text": "ab\n" * 133334, "keys": True}})),
            ]:
                t0 = time.perf_counter()
                reply = call()
                took = time.perf_counter() - t0
                result = reply["result"]
                msg = result["content"][0]["text"]
                print(f"{label}: {took:.2f} s, error={result.get('isError')}: {msg[:110]}")
                if took > LIMIT_MS / 1000.0 + LIMIT_SLACK_S:
                    bad.append(f"{label}: {took:.2f} s, past the limit of {LIMIT_MS} ms")
                if not result.get("isError") or "time limit" not in msg:
                    bad.append(f"{label}: no time-limit error: {msg[:200]}")
                s = k.state()
                if s["mode"] != "normal":
                    k.keys("<esc>")
            s = k.call("keys", keys="ggdG")
            if s["mode"] != "normal":
                bad.append("after a cut call the editor still works")
        finally:
            k.close()
        # A command that runs past the limit stops at it too.
        cfg = os.path.join(d, "kite.toml")
        with open(cfg, "w") as f:
            f.write("[commands]\nslow = 'sleep 30'\n")
        k = Kite(binary, d, files=["c.txt"], size="40x120", config=cfg,
                 env={"KITE_MCP_CALL_MS": str(LIMIT_MS)})
        try:
            t0 = time.perf_counter()
            reply = k.request("tools/call", {"name": "command", "arguments": {"command": "slow"}})
            took = time.perf_counter() - t0
            result = reply["result"]
            msg = result["content"][0]["text"]
            print(f"command sleep 30: {took:.2f} s, error={result.get('isError')}: {msg[:110]}")
            if took > LIMIT_MS / 1000.0 + LIMIT_SLACK_S:
                bad.append(f"command sleep 30: {took:.2f} s, past the limit of {LIMIT_MS} ms")
            if not result.get("isError") or "time limit" not in msg:
                bad.append(f"command sleep 30: no time-limit error: {msg[:200]}")
            if k.call("keys", keys="ix<esc>")["mode"] != "normal":
                bad.append("after a command past the limit the editor still works")
        finally:
            k.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if bad:
        for b in bad:
            print("FAIL:", b)
        sys.exit(1)
    print("type and call budget: ok")


if __name__ == "__main__":
    main()
