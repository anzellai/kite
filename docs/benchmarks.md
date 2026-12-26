# Benchmarks

This page gives the start-up time, the key latency and the memory of Kite,
Helix, Neovim and Kakoune, measured the same way on the same files. It gives
the method, the machine and the commands, so you can run it again. Read
[What the numbers do not show](#what-the-numbers-do-not-show) before you
compare them.

Measured on 2026-12-26.

## The machine

| | |
|---|---|
| CPU | Apple M1, 8 cores (`sysctl -n machdep.cpu.brand_string`, `hw.ncpu`) |
| Memory | 16 GB (`sysctl -n hw.memsize`) |
| OS | macOS 27.3.1, build 26C91 (`sw_vers`) |
| Python | 3.13.15, from the Kite dev shell |

Other programs ran on the machine at the same time (the load average was
3.3 to 4.8 on 8 cores during the main runs, and up to 11 at the start of
the Neovim runs). Only one benchmark ran at a time.
The numbers are noisier than on an idle machine. The tables give the median
of five runs, and the range of the start-up times, so you can see the noise.

## The editors

| Editor | Version | Command | Config |
|---|---|---|---|
| Kite | `kite 0.1.0-dev`, a build of commit `0738776` (after v0.1.2) | `kite-out/kite FILE` | none (the `hybrid` keys) |
| Helix | 25.07.1 | `hx FILE` | none |
| Neovim | 0.12.4 | `nvim --clean FILE` | `--clean`: the built-in plugins, no user config |
| Kakoune, `-n` | 2026.04.12 | `kak -n FILE` | `-n`: no kakrc, so also no built-in highlighters or file types |
| Kakoune | 2026.04.12 | `kak FILE` | the default kakrc (it loads the files in Kakoune's `autoload` folder) |

Helix, Neovim and Kakoune come from the nixpkgs that Kite's `flake.lock`
pins. For Neovim and Kakoune the harness runs the unwrapped binaries
(`neovim-unwrapped`, `kakoune-unwrapped`), because their nixpkgs wrappers
are bash scripts, and the start of bash would count as the editor's
start-up. Kite was built with `nix develop -c ./scripts/build.sh`.

## The files

`python3 -B -I tests/bench/compare.py --make DIR` writes them. They are
plain text (`.txt`), so no editor starts a language server or a syntax
highlighter for them. The first word of each file is a marker, and the files
hold no `z`.

| File | Size | Lines | What it is |
|---|---|---|---|
| `small.txt` | 5 KB | 100 | 100 lines of 7 random words |
| `lines-200k.txt` | 10 MB | 200,000 | 200,000 lines of 49 characters |
| `line-10mb.txt` | 10 MB | 1 | one line of random words, as a minified file |

## The method

`tests/bench/compare.py` runs one editor in a pseudo-terminal of 50 rows by
160 columns, with `TERM=xterm-256color` and `HOME` and `XDG_CONFIG_HOME` in
an empty temporary folder. Each editor gets a copy of the file in a
temporary folder. The harness answers the terminal queries an editor can
wait for at start-up (device attributes, cursor position, background
colour), as a terminal does. For each run it measures:

- **Start-up**: the time from `fork()` to the first output that holds the
  marker word, after the escape sequences are taken out. This is the time
  to the first screen with the file on it.
- **RSS**: the resident memory 1 s after the first screen, from `ps -o rss`,
  added up over the editor's process and the processes under it. Neovim is
  two processes (its terminal UI and its core). The others are one.
- **Key latency**: `i` for Insert mode, then 100 times `z`. For each key,
  the time from `write()` to the first output that holds a `z`. After each
  key the harness waits until the output is quiet for 40 ms, so a key never
  sees the output of the key before it. The keys are typed on the first
  line, at its start.

Only Neovim waits for an answer at start-up: it sends a device status
query (`ESC [ 5 n`) and, with no answer, waits and then shows `E1568:
Terminal did not respond to DSR request`. A first run of the harness did not
answer that query, and Neovim's start-up was about 0.2 s. The harness now
answers it, and Neovim was measured again (the Neovim rows below). The other
editors send no such query (a check run of each, with the `queries` field
that lists the queries an editor sent, shows it), so their runs stand.

Each case has one warm-up run that is not counted, then five runs. The
tables give the median of the five runs: of the start-up times, of the RSS,
and of each run's median (p50) and 95th percentile (p95) key latency.

## The commands

```sh
nix develop -c ./scripts/build.sh
python3 -B -I tests/bench/compare.py --make /tmp/bench-files
tests/bench/compare.sh /tmp/bench-files 5 > results.jsonl
```

`compare.sh` finds the other editors in the pinned nixpkgs, prints their
versions, and runs `compare.py` for every editor and file. Each line of
`results.jsonl` is one run, as JSON. The line with `median_of` is the median
of a case. One editor alone:

```sh
python3 -B -I tests/bench/compare.py helix /tmp/bench-files/small.txt --runs 5 -- hx
```

## Results

The raw runs, one JSON line each: [`tests/bench/results-2026-12-26.jsonl`](../tests/bench/results-2026-12-26.jsonl).
The lines with `check_run` are the one-run checks of the queries, not part
of the medians.

Times in milliseconds, memory in MB (1 MB = 1,048,576 bytes). The median of
five runs.

### small.txt (100 lines)

| Editor | Start-up | Start-up range | RSS | Key p50 | Key p95 |
|---|---|---|---|---|---|
| Kite | 38 | 30 to 40 | 30.0 | 2.74 | 5.13 |
| Helix | 39 | 24 to 41 | 21.6 | 1.67 | 2.95 |
| Neovim | 58 | 38 to 60 | 20.8 | 1.37 | 1.98 |
| Kakoune `-n` | 17 | 12 to 19 | 3.5 | 0.44 | 0.77 |
| Kakoune | 170 | 138 to 179 | 6.1 | 0.40 | 0.74 |

### lines-200k.txt (200,000 lines, 10 MB)

| Editor | Start-up | Start-up range | RSS | Key p50 | Key p95 |
|---|---|---|---|---|---|
| Kite | 77 | 62 to 78 | 129.3 | 3.06 | 5.94 |
| Helix | 42 | 33 to 47 | 31.5 | 1.64 | 2.93 |
| Neovim | 69 | 51 to 70 | 31.6 | 1.28 | 1.98 |
| Kakoune `-n` | 36 | 22 to 39 | 17.3 | 0.39 | 0.74 |
| Kakoune | 376 | 326 to 606 | 18.8 | 0.34 | 5.73 |

### line-10mb.txt (one line of 10 MB)

| Editor | Start-up | Start-up range | RSS | Key p50 | Key p95 |
|---|---|---|---|---|---|
| Kite | 91 | 52 to 216 | 77.1 | 1.25 | 4.18 |
| Helix | 453 | 449 to 491 | 31.5 | 811.97 | 882.48 |
| Neovim | 186 | 185 to 188 | 105.6 | 68.38 | 69.18 |
| Kakoune `-n` | 29 | 27 to 48 | 13.0 | 1.75 | 2.86 |
| Kakoune | 171 | 153 to 187 | 15.7 | 1.74 | 2.83 |

What these runs show, plainly:

- Kakoune with `-n` starts first and uses the least memory on every file.
- Kite uses the most memory on the small file and on the 200,000-line file.
  On the 200,000-line file it holds about 4 times what Helix and Neovim hold.
- Kite's key latency is the highest of the four on the small file and on the
  200,000-line file, at about 3 ms for p50 and 5 to 6 ms for p95.
- On the 10 MB line, Kite and Kakoune answer a key in under 2 ms (p50),
  Neovim in about 68 ms and Helix in about 0.8 s.

## What the numbers do not show

Some of these numbers cannot be compared fairly. The reasons:

- **The configs are not equal.** Kakoune `-n` loads no highlighters and no
  file types, so it does less work than the others. Kakoune with its kakrc
  loads many script files, and each `%sh{...}` in them starts a shell, which
  is most of its start-up time. Neovim `--clean` loads its built-in plugins.
  Helix and Kite run with their defaults.
- **Plain text only.** With `.txt` files no editor highlights or starts a
  language server. Helix's tree-sitter, Neovim's syntax files and Kite's
  language server colours cost nothing here. A source file would give other
  numbers.
- **A different amount of output per key.** Kite writes the whole frame
  when it changes (README, "Known limits"). Helix, Neovim and Kakoune write
  only the cells that changed. The harness stops the clock at the first
  output that holds the `z`, so an editor that writes more bytes first is
  slower in this measure, also when it computes the frame as fast.
- **Through a pty, not a terminal.** The latency is the time until the
  editor writes, not until a terminal draws. A real terminal adds its own
  time, the same for every editor.
- **RSS is not live data.** Kite is a Go program: its RSS includes the Go
  runtime and heap that the garbage collector has not given back yet. On
  macOS, `ps` also counts shared library pages that are resident. The RSS
  is taken 1 s after the first screen, and it can change later.
- **Neovim is two processes.** Its RSS is the sum of its UI process and its
  core. The start-up includes the time for the two to connect.
- **One place in the file.** All keys go at the start of the first line. On
  the 10 MB line, a key at its end can cost other times, in any editor.
- **A shared, busy machine.** See [The machine](#the-machine). The
  start-up ranges show the noise. The key latencies of under 1 ms are close
  to what this harness can measure.

## Kite's own budgets

`tests/bench/*_budget.py` check Kite alone against fixed limits (for
example, 15 ms a key and 400 MB RSS on a 10 MB line), and `make bench
FILE=...` (`tests/bench/bench.py`) gives Kite's latency for more keys (`j`,
`o`, `u`, `U`, `x d`) on a large file. They measure to the end of Kite's
frame, not to the first `z`, so their numbers are not the ones above. See
[testing.md](testing.md).

The time limits are set on the Apple M1 of this page. CI runs them on shared
GitHub runners, which are slower, so each time limit is multiplied by the
measured speed of the runner against the M1 (`tests/bench/budget_scale.py`),
at most 2x. A memory limit is not scaled. Each CI run writes the scale and
every budgeted time against its scaled limit to the job summary, so a slow
change shows as a trend from run to run.
