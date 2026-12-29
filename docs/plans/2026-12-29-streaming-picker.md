# Stream the file and grep pickers, and filter them fast

Type: perf

## Goal

`space f` in a large folder opens the picker only after `fd` has listed every file, and each
typed key filters every item again. In a folder of 1,000,000 files the picker opens after
0.7 s and each key takes about 290 ms; a home folder of 1.8 to 3.5 million files takes 7 to
25 s to open and 1.3 s a key. The picker must open on the same frame as `space f`, fill while
the lister runs, and a typed key must draw in under 100 ms at 1,000,000 items. No item is
left out to get there.

## Facts

- `filesEffect` (`src/Kite/Editor.sky`) runs `sh -c "fd … || git ls-files -z || find …"`
  through `RunShell`, that is `Process.runCommand` (`src/Kite/Effects.sky`), so the answer is
  the whole output. `onShellDone` splits it on NUL and calls `openPicker`.
- `grepEffect` runs `rg --vimgrep --null` or `grep -rnI --null` the same way. Its first line
  names the format (`vimgrep` or `grep`); `grepItem` reads one line.
- `Picker.setFilter` (`src/Kite/Picker.sky`) runs `String.toLower` and `String.contains` over
  every item for every key. `items` and `shown` are `List`s, and `Render.overlayPicker` and
  `Mcp.stateJson` take `List.length` of both on every frame.
- The terminal front end (`src/Main.sky`) already owns spawned processes for the language
  servers (`LspStart`, `Spawned`, `ProcEvent`, `Process.events` in `subscriptions`).
  `kite mcp` (`src/Kite/Mcp.sky`) owns them in `runEffects` and reads with `readWithin`.
- `Sky.Core.Process` keeps each output stream in a ring (default 1 MiB) that grows lazily and
  overwrites the oldest bytes when full; a chunk read after an overwrite has `dropped = True`.
  The ring keeps the last bytes whether they were read or not (`process_ring.go`), so its
  memory is the smaller of its limit and the whole output until `Process.close`.
  `Process.close` kills the child's whole tree. `Process.events` delivers chunks of at most
  64 KiB, then `Exited` once all output was delivered.
- `Sky.Core.Array` has amortised O(1) `push`, O(1) `length`, O(log32 n) `get` and
  O(end - start) `slice`.
- Measured now (real terminal through `tests/tui/ptykite.py`, 1,000,000 empty files): first
  picker frame 699 ms, each key 270 to 320 ms, RSS 289 MB.

## Design

1. **A lister is a spawned process the front end owns.** Two new effects, `ListerStart { id,
   program, args, env }` and `ListerStop id`, and four messages: `ListerOutput id data
   dropped`, `ListerError id data` (stderr), `ListerEnded id (Result String Int)` (the exit
   code, or why it stopped) and `PickerStep`. The shell scripts, their fallback order
   (fd, then git ls-files, then find; rg, then grep) and their flags do not change.
   The `FilesPicker` and `GrepPicker` purposes of `RunShell` go away.
2. **The picker opens at once.** `file_picker`, `file_picker_dir` and the grep prompt open an
   empty picker with the lister's id as its `source` and `scanning = True`, record the lister
   in the model (`lister : Maybe Lister`, ids from `listerSeq`), and emit `ListerStart`. The
   title shows `files (shown/total…)` while the lister runs or the filter is still working.
3. **Splitting.** The core keeps the unfinished tail of the output (`rest`). Each chunk is
   split on NUL (files) or newline (grep) after `rest ++ data`; the last piece becomes the new
   `rest`, so a name split across two chunks is read whole. The rest is flushed when the
   lister ends. The first grep line sets the format, as today. Pieces that are blank after a
   trim are dropped, as today (`nonEmpty`).
4. **Stopping.** Starting a lister while one is recorded emits `ListerStop` for the old id
   first. At the end of every `update`, when `lister` is set and the picker is gone or
   has another `source`, the core emits `ListerStop id` and clears `lister`. So Esc, Enter, a
   picker that replaces it, or any other close stops the lister. The terminal front end then
   calls `Process.close` (whole process group). A `Spawned` answer for an id that is no
   longer wanted is closed at once, and the front end also closes the process after
   `Exited`, which frees its ring. The core ignores `ListerOutput`, `ListerError` and
   `ListerEnded` whose id is not the current lister (events queued before a stop). The picker
   and its items go with the picker.
5. **End.** `ListerEnded` finishes the picker and says what today's code says: `files: N`;
   `files: <stderr line>` or `nothing to pick` with no items (the picker closes); for grep,
   `no matches for <p>` or `grep: <stderr line>`. A failure to start (`Err`) follows the same
   rules with its reason. The core keeps at most 4 KiB of stderr and shows its first
   non-blank line. A chunk that came `dropped` (the ring overwrote output before it was read)
   is said as an error at the end, never silently. The stdout ring is 16 MiB
   (`withBufferSize`), so the reader may fall about 250,000 paths behind before anything is
   lost, and the ring costs at most 16 MiB while the lister runs; stderr keeps the default.
6. **Fast filtering (`Kite.Picker`).** Items and shown become `Array Entry`, where `Entry =
   { item, lower }` and `lower` is `String.toLower label`, made once at insert. Work still to
   do is a short list of segments (`{ arr, from, to, ofItems }`) to test against the filter;
   matches are pushed onto `shown` in item order.
   - An empty filter (no words) makes `shown` the same array as `items`, with no work.
   - A filter that extends the previous one (it starts with it, so its matches are a subset)
     tests the current `shown` and the segments not yet done. Backspace, C-w and any other
     filter test all items.
   - New items from the lister join `shown` at once with an empty filter, else as a segment
     (merged with the last one when it is the tail of `items`).
   - `step budget` tests at most `budget` entries (0 means all). The terminal sets a budget
     (`pickerBudget`, about 200,000 entries, tuned by measuring); when work is left the core
     emits `Later 0 PickerStep`, at most one at a time, so a key draws the first matches at
     once and the count finishes on the next frames. Keys stay responsive meanwhile.
   - `kite mcp` leaves the budget at 0, so every answer shows the full filter.
   - The flag `pickerStepping` is set when a `PickerStep` is asked for and cleared when one
     arrives. A `PickerStep` steps whatever picker is open then (a stale one from a closed
     picker steps the new one), so a new picker is never left with work and no step coming,
     and at most one step is in flight.
   - Enter while nothing is shown yet and the lister or the filter is still working does
     nothing (the picker stays open); with nothing to show and no work left it closes, as
     today.
7. **`kite mcp`.** It runs `ListerStart` inside the call: it reads stdout to its end with
   `readWithin`, feeding each chunk to the core, then stderr, then waits for the exit. So a
   tool call returns once the lister has finished, as today. At the call's time limit it
   closes the lister and ends it with an error that says so; the picker keeps what arrived.
   `ListerStop` has nothing to stop there.
8. The rest of the picker API stays (`new`, `move`, `selected`, `filterKey`, `setFilter`), now
   over arrays; the references picker rebuilds its entries with `Picker.mapItems`, which
   makes `lower` again and runs the filter again; the caller keeps `index`.
9. **Grep lines.** The format is lister state, unknown until the first complete line (a
   header split across chunks waits in `rest`). A trailing `\r` is stripped from each line,
   as `String.lines` does today.

## Risks and rollback

- A front end that misses `ListerStop` leaves a child running: the terminal front end closes
  any lister on a newer start, and the Sky runtime kills children at exit.
- Item order: matches keep item order because segments are kept in item order (shown first,
  then the newer segments).
- Memory: each entry keeps a lowercase copy only when the label has upper-case letters
  (`strings.ToLower` returns the same string otherwise). RSS at 1,000,000 items is measured
  before and after and reported in the PR.
- Rollback: revert the merge.

## Tests

Written first, each failing on main.

- `tests/bench/picker_budget.py` (pty): 300,000 empty files in a temp dir, made and removed by
  the test. The first picker frame after `space f` within 100 ms (scaled by `budget_scale`),
  the median typed key within 100 ms, backspace within 100 ms, RSS reported.
- `tests/tui/picker_stream.py` (pty), with a fake `fd` on `PATH` that prints entries in
  pieces with pauses (a NUL split across two writes, a name split across writes): the picker
  shows before the lister ends, items arrive, a filter typed during the scan keeps only
  matching new items, the split names read whole, and Esc stops the lister (its marker
  process is gone, no orphan).
  Also: Esc at once after `space f` (before the spawn answers) leaves no process; a picker
  that replaces it (`space f` again) and `:q!` stop the old lister, including a grandchild of
  `sh` (the fake lister starts a `sleep` with a marker); a UTF-8 name split in the middle of a
  character reads whole; Enter typed during the scan with no match yet keeps the picker open.
- `tests/e2e/test_files.py` (kite mcp): the same fake lister, the call returns with every
  item, the NUL split across writes reads whole, a filter and Enter typed in the same call
  work, a lister that fails says `files: <its stderr line>`, a lister slower than
  `KITE_MCP_CALL_MS` is closed (no process left) with an error that says so, and grep
  streams the same way.
- `tests/EditorTest.sky`: a `dropped` chunk ends with an error; output, stderr and end for
  an old lister id change nothing; starting a second lister stops the first; stderr is
  bounded. (A real overwrite needs a reader more than 16 MiB behind, which a test cannot
  make happen on demand, so the core rule is tested here.)
- `tests/PickerTest.sky`: extend versus recompute give the same `shown` as a full filter, a
  budgeted step gives the same result after enough steps, appends during a filter keep
  order.
- The existing picker tests in `tests/e2e/test_kite.py` and the profile tests stay green.

## Done criteria

- `scripts/test.sh unit`, the new pty and bench tests, and `test_kite.py` / `test_files.py`
  pass locally; CI `test (ubuntu-latest)` and `test (macos-latest)` and `piv/validate` are
  green on the pull request (`gh pr checks <number>`).

## Progress log

- 2026-12-29: design review round 1 asked for changes 1-8; all taken in.
- 2026-12-29: baseline measured at 1,000,000 files (699 ms open, about 290 ms a key, 289 MB).
- 2026-12-29: the `Process.events` Sub fell behind `fd` and the 16 MiB ring overwrote output
  (the error said so). The lister now has a pump task that copies its output into a
  `Std.Sync` queue as it comes, and the editor takes up to 1 MiB a batch; the ring stays at
  4 MiB and nothing is lost. `Sky.Core.Array` push copies its tail, so the picker keeps its
  entries as blocks of `List` (slices) instead.
- 2026-12-29: measured on the M1 (open / key p50 / RSS, before -> after): 100k files 416 ms /
  58 ms / 78 MB -> 14 ms / 15 ms / 88 MB; 630k 1815 ms / 243 ms / 285 MB -> 8 ms / 15 ms /
  283 MB; 1M 777 ms / 287 ms / 291 MB -> 8 ms / 9 ms / 319 MB; 3.5M 7376 ms / 1301 ms /
  1948 MB -> 16 ms / 19 ms / 1780 MB.
- 2026-12-29: CI macOS failed twice, each in a different test. `tests/tui/lsp_idle.py` once
  (the last edit of a 120,000-line file did not reach pylsp; not reproduced in 3 local runs,
  filed as #27). Then `picker_stream.py` "the lister waits in its child": the test slept
  without reading the pty, and its checks could pass with no lister ever started. The test now
  reads the pty while it waits, waits for the lister's child before Esc, and checks that no
  process of the fake lister (sh, fd, sleep) is left.
- 2026-12-29: CI Linux then failed once in `test_lsp_servers.py` (rust-analyzer `gd`: "the
  server is still working (Roots Scanned)"). The test waited until the server reported no work,
  but rust-analyzer reports its work as steps one after the other, so a step could start after
  the check. The test now asks `gd` again while Kite says the server is still working, within
  the same 60 s bound. Not caused by this change; fixed here.
- 2026-12-29: not written as planned: a pty test that `:q!` or a second `space f` stops the
  lister. In the picker every key goes to the filter, so neither can be typed while it scans.
  The unit test "a second picker stops the first lister", the replace-by-another-picker unit
  test and the SIGTERM pty test cover those paths.
