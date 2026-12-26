"""Seeded random keys on a large file through `kite mcp`: no error, no hang,
and the editor still answers.

The keys come from the real Normal-mode table of the hybrid profile
(`defaultNormal` in src/Kite/Keymap.sky, read at run time), less the keys
that leave the editor's own text (pickers, the clipboard, LSP jumps, `gf`,
`ZZ`). A key that waits for more input gets it: a char after `f` `t` `r`
`ms` `"` `q` `@`, a text object after `mi` `ma`, a pattern and Enter after
`/` `?` `s`, text and Esc after a key that enters Insert mode. Counts come
before some keys. A few `:` command lines are mixed in.

Each call must answer within KITE_RANDOM_CALL_S seconds (default 10), the
whole run within KITE_RANDOM_BUDGET_S (default 150). At the end the editor
must still answer, and `:w` must write exactly the text the `buffer` tool
gives.

Seed: KITE_RANDOM_SEED (default 20261226, the one CI uses). Keys:
KITE_RANDOM_KEYS (default 5000 actions). A failure prints the seed and the
keys of the failing call and of the calls before it.

Usage: python3 -B -I tests/e2e/test_random_keys.py <kite-binary>
"""
import os
import random
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("KITE_E2E_CALL_TIMEOUT", "60")
from kite_mcp import Kite  # noqa: E402

SEED = int(os.environ.get("KITE_RANDOM_SEED", "20261226"))
ACTIONS = int(os.environ.get("KITE_RANDOM_KEYS", "5000"))
CALL_S = float(os.environ.get("KITE_RANDOM_CALL_S", "10"))
BUDGET_S = float(os.environ.get("KITE_RANDOM_BUDGET_S", "150"))
LINES = 200_000
PER_CALL = 8
# Past this many lines a `:e!` puts the file back, so a run of `%y` and `p`
# cannot grow the buffer without bound (a whole-buffer key on a larger
# buffer takes longer, which is the budgets' business, not a hang).
MAX_LINES = 400_000

# Keys of the table that leave the buffer: pickers, the tree, the clipboard,
# a write and quit, LSP requests, opening the file under the cursor, the
# terminal suspend.
EXCLUDE_PREFIX = ("space ",)
EXCLUDE = {"Z Z", "Z Q", "g f", "g d", "g y", "g i", "g r", "K", "C-z",
           "] d", "[ d", "g n", "g p", ":"}

WAIT_CHAR = {"f", "t", "F", "T", "r", "m s", "m d", "\""}
WAIT_OBJECT = {"m i", "m a"}
WAIT_PATTERN = {"/", "?", "s"}
INSERTS = {"i", "a", "I", "A", "o", "O", "c", "C", "S", "R"}
COUNTED = {"h", "j", "k", "l", "w", "b", "e", "W", "B", "E", "x", "X", "}",
           "{", "J", "u", "U", "C-r", ">", "<", "n", "N", "~", "+", "-",
           "C-d", "C-u", "f", "t", ";", ",", "d", "y", "p", "P", "."}
NAMED = {"esc": "<esc>", "ret": "<ret>", "tab": "<tab>", "left": "<left>",
         "right": "<right>", "up": "<up>", "down": "<down>", "home": "<home>",
         "end": "<end>", "pageup": "<pageup>", "pagedown": "<pagedown>"}

WORDS = ["alpha", "beta", "gamma", "delta", "x", "(", ")", "{", "}", "\"",
         "'", "42", "-7", "foo_bar", "Hello", "WORLD", " ", "\t", "<lt>"]
COMMANDS = [":noh<ret>", ":s/a/b/g<ret>", ":12345<ret>", ":set wrap<ret>",
            ":set nowrap<ret>", ":1<ret>", ":$<ret>", ":%s/zz/zy/g<ret>"]


def hybrid_keys():
    """The key sequences of `defaultNormal`, as kite mcp key strings."""
    src = open(os.path.join(HERE, "..", "..", "src", "Kite", "Keymap.sky")).read()
    body = src.split("defaultNormal =", 1)[1].split("\n\n", 1)[0]
    keys = re.findall(r'\(\s*"((?:[^"\\]|\\.)*)",\s*"[a-z_]+"\s*\)', body)
    keys = [k.replace('\\"', '"') for k in keys]
    assert len(keys) > 100, f"read only {len(keys)} keys from defaultNormal"
    return [k for k in keys if k not in EXCLUDE and not k.startswith(EXCLUDE_PREFIX)]


def notation(seq):
    """A table sequence ("g g", "C-d", "esc") as kite mcp keys."""
    out = []
    for part in seq.split(" "):
        if part in NAMED:
            out.append(NAMED[part])
        elif part.startswith("C-") and len(part) == 3:
            out.append(f"<{part}>")
        elif part == "<":
            out.append("<lt>")
        else:
            out.append(part)
    return "".join(out)


def text_piece(rng):
    return "".join(rng.choice(WORDS) for _ in range(rng.randint(1, 4)))


def action(rng, table):
    """One random action: a count, a key, and what the key waits for."""
    r = rng.random()
    if r < 0.02:
        return rng.choice(COMMANDS)
    if r < 0.04:
        return "<esc>"
    seq = rng.choice(table)
    keys = notation(seq)
    count = ""
    if seq in COUNTED and rng.random() < 0.25:
        count = str(rng.randint(2, 9 if seq not in ("p", "P", ".") else 3))
    if seq in WAIT_CHAR:
        keys += rng.choice("abexo(){}\"'0 ")
    elif seq == "m r":
        keys += rng.choice("({[\"") + rng.choice("({[\"")
    elif seq in WAIT_OBJECT:
        keys += rng.choice(["w", "W", "p", "(", "[", "{", "<lt>", "\"", "'", "`"])
    elif seq in WAIT_PATTERN:
        keys += rng.choice(["alpha", "be", "x", "[0-9]+", "ta", "zz"]) + "<ret>"
    elif seq in ("q", "@"):
        keys += rng.choice("ab")
    if seq in INSERTS:
        keys += text_piece(rng) + rng.choice(["<ret>", "", "<bs>", ""]) + text_piece(rng) + "<esc>"
    return count + keys


def make_file(path, rng):
    words = ["alpha", "beta", "gamma", "delta", "(x)", "{y}", "[z]", "\"q\"",
             "42", "foo_bar", "Hello"]
    with open(path, "w") as f:
        for i in range(LINES):
            if i % 97 == 0:
                f.write("\n")
                continue
            indent = "    " * (i % 4)
            f.write(indent + " ".join(rng.choice(words) for _ in range(1 + i % 7)) + f" {i}\n")


def main():
    binary = os.path.abspath(sys.argv[1])
    rng = random.Random(SEED)
    table = hybrid_keys()
    d = tempfile.mkdtemp(prefix="kite-random-")
    path = os.path.join(d, "big.txt")
    make_file(path, random.Random(SEED + 1))
    actions = [action(rng, table) for _ in range(ACTIONS)]
    calls = [actions[i:i + PER_CALL] for i in range(0, len(actions), PER_CALL)]
    nkeys = sum(len(re.findall(r"<[^>]+>|.", a, re.S)) for a in actions)
    print(f"seed {SEED}: {ACTIONS} actions ({nkeys} keys) in {len(calls)} calls on {LINES} lines, "
          f"{len(table)} keys of the hybrid table", flush=True)

    sent = []
    failure = None
    slowest = (0.0, "", 0, 0)
    began = time.monotonic()
    k = Kite(binary, d, files=["big.txt"])
    try:
        for n, batch in enumerate(calls):
            keys = "".join(batch)
            t0 = time.monotonic()
            try:
                st = k.keys(keys)
            except Exception as e:  # an error result, a closed or killed kite
                failure = f"call {n} failed: {e}"
                sent.append(keys)
                break
            dt = time.monotonic() - t0
            sent.append(keys)
            if dt > slowest[0]:
                slowest = (dt, keys, n, st.get("lineCount"))
            if dt > CALL_S:
                failure = f"call {n} took {dt:.1f} s (limit {CALL_S:.0f} s)"
                break
            if st.get("lineCount", 0) > MAX_LINES:
                k.keys("<esc><esc>:e!<ret>")
            if n % 25 == 0:
                k.state()
                k.screen()
            if time.monotonic() - began > BUDGET_S:
                failure = f"the run took over {BUDGET_S:.0f} s at call {n} of {len(calls)}"
                break
        if failure is None:
            # The editor still answers, and :w writes what `buffer` shows.
            st = k.keys("<esc><esc>")
            if st.get("mode") != "normal":
                k.keys("<C-c><esc>")
            text = k.text()
            st = k.keys(":w!<ret>")
            with open(path, newline="") as f:
                disk = f.read()
            if st.get("dirty"):
                failure = f"still dirty after :w! ({st.get('message')!r})"
            elif disk != text:
                failure = f"the file on disk ({len(disk)} chars) is not the buffer ({len(text)} chars)"
            elif k.keys("gg").get("cursor", {}).get("line") != 1:
                failure = "gg after the run did not go to line 1"
    finally:
        alive = k.proc.poll() is None
        err = ""
        k.close()
        if k.proc.stderr:
            try:
                err = k.proc.stderr.read()[-2000:]
            except Exception:
                pass
        if failure is None and not alive:
            failure = "kite mcp exited during the run"
        took = time.monotonic() - began
        if failure:
            print(f"  FAIL  {failure}")
            print(f"  seed {SEED} (rerun: KITE_RANDOM_SEED={SEED} python3 -B -I tests/e2e/test_random_keys.py kite-out/kite)")
            for i, keys in list(enumerate(sent))[-4:]:
                print(f"  call {i}: {keys!r}")
            if err:
                print("  stderr: " + err)
        else:
            print(f"  ok    {len(calls)} calls in {took:.1f} s, slowest {slowest[0]:.2f} s "
                  f"(call {slowest[2]}, {slowest[3]} lines): {slowest[1]!r}")
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failure else 'passed'}: {1 if failure else 0} failure(s)")
    sys.exit(1 if failure else 0)


if __name__ == "__main__":
    main()
