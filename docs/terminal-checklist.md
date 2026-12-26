# Terminal checklist

Kite talks to the terminal with plain escape sequences. The automatic tests
use a pseudo-terminal (`tests/tui/smoke.py`, `tests/tui/idle.py`) and tmux
(`tests/tui/tmux.py`). A real terminal application can still differ: its key
encoding, its paste, its colours, its cursor shapes. This page is the check to
run by hand in each terminal before a launch, and the record of each run.

## How to run the check

1. Install the latest release (`install.sh`) and note `kite --version`.
2. Make a test folder with three files:
   ```sh
   mkdir -p /tmp/kite-term && cd /tmp/kite-term
   printf 'def f(x):\n    return x  # comment\n' > a.py
   printf 'wide: 日本語 e\xcc\x81 👨‍👩‍👧 x\n' > u.txt
   head -c 1048576 /dev/urandom | base64 > paste.txt
   ```
3. Run `kite a.py` and go through the table. Tick a row only when it does
   what the "expected" column says.

| # | Check | Keys to try | Expected |
|---|---|---|---|
| 1 | True colour | open `a.py` | `def`, the string and the comment have distinct colours, not the 16 basic ones. `echo $COLORTERM` says `truecolor` or `24bit`. |
| 2 | Esc | `i`, type `abc`, `Esc` | The mode goes back to Normal at once (no delay of a second). |
| 3 | Alt keys | `i`, then `Alt-:` | The command line opens from Insert mode. |
| 4 | Ctrl-C | `Ctrl-C` in Normal mode, on a selection, in the `:` line | Kite does not quit. On the lines it toggles the comment. In the `:` line it cancels. |
| 5 | Ctrl-Z | `Ctrl-Z`, then `fg` | Kite stops, the shell prompt shows, `fg` brings Kite back with the screen redrawn. |
| 6 | Paste, small | copy two lines with indent, then paste in Normal mode | The text goes in once. The indent is not doubled. |
| 7 | Paste, 1 MiB | copy `paste.txt` (`pbcopy < paste.txt` or `xclip`), paste in Normal mode, then `u` | The paste goes in whole (`:set` shows the line count), with no hang. One `u` takes all of it out. |
| 8 | Mouse wheel | scroll up and down over the text | The view scrolls three lines a step. |
| 9 | Mouse click | click a word | The cursor moves to that cell. |
| 10 | Resize | make the window smaller and larger | Kite redraws at the new size. The status line is on the last row. |
| 11 | Cursor shape | Normal, `i` (Insert), `v` (select), `R` (Replace) | A blinking block in Normal, select and Replace, a blinking underline in Insert. On `:q` the terminal's own cursor comes back. |
| 12 | Unicode width | `kite u.txt`, move with `l` along the line | Each of `日`, `本`, `語` is two cells, `é` (e and a combining mark) is one, the family emoji is one cluster. The cursor never lands inside one. |
| 13 | Quit | `:q` | The terminal shows the shell as before (no leftover colours, the alternate screen gone, mouse reporting off). |

## Results

A row is filled in only after a person has run the check in that terminal.
"manual, not yet checked" means nobody has run it yet.

| Terminal | Version | OS | Kite | Result | Date |
|---|---|---|---|---|---|
| Ghostty | | macOS | | manual, not yet checked | |
| iTerm2 | | macOS | | manual, not yet checked | |
| kitty | | macOS or Linux | | manual, not yet checked | |
| WezTerm | | macOS or Linux | | manual, not yet checked | |
| Alacritty | | macOS or Linux | | manual, not yet checked | |
| tmux | 3.7b (flake) | Linux and macOS (CI) | each pull request | automatic for rows 1 (an SGR colour), 3, 6, 10 and 13 (`:q` ends the pane): `tests/tui/tmux.py` in CI. The other rows: manual, not yet checked | |
| Windows Terminal (WSL 2) | | Windows 11 | | manual, not yet checked | |

When a row fails, open an issue with the **Bug report** form, and put the
issue link in the Result column.
