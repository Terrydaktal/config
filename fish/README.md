# Fish

Interactive shell functions, application aliases, path picking, directory
history, and color configuration.

```text
fish/
|-- config.fish
|-- agents.fish
|-- test_agents.py
|-- test_sudo.py
|-- fish_frozen_theme.fish
|-- ls_colours.dircolors
|-- print_extension_groups.sh
|-- fonts/hack-tight/HackTight-Regular.ttf
`-- README.md
```

## Installation And Dependencies

`config.fish` belongs at `~/.config/fish/config.fish` and
`ls_colours.dircolors` at `~/.config/fish/ls_colours.dircolors`, normally as
links to this repository. `bootstrap.sh` creates these links and links the
frozen theme and Hack Tight font. The color-file path is hard-coded, even when Fish reads `config.fish`
from another directory. The theme file is Fish's generated frozen theme; the
bundled font is used by [Xfce Terminal](../xfce4-terminal/README.md), not
installed by sourcing the shell configuration.

The interactive functions depend on the configured local tools, notably
zoxide, unearth, friz, twig, `~/.local/bin/copy`, and the local tree command.
File opening uses `xdg-open` and the desktop's MIME associations. The tmux
Fish wrapper is installed separately by [tmux/link.sh](../tmux/README.md).

## Environment And Startup

- De-duplicates inherited `PATH`, placing `~/.local/bin` first when present.
  Interactive startup adds missing local-bin, Cargo-bin, and Java-bin paths.
- Exports `JAVA_HOME=/usr/lib/jvm/java-17-openjdk`,
  `HF_HOME=/data/.cache/huggingface`, and
  `TRASH_EXCEPTIONS="paru makepkg yay trigger.sh"`.
- Exports the redacted `PASSGEN_PEPPER` placeholder only when unset. A real
  value must come from private environment configuration, not this repository.
- Generates `LS_COLORS` from the configured dircolors file if empty or when
  its recorded file modification time changes; sets `EZA_COLORS` to the same value.
- Initializes zoxide only if its generated `__zoxide_z` function is absent.
- Expands the anywhere abbreviation `*` to `{.,}*`.
- If available, runs `nvidia-settings` PowerMizer configuration in the
  background, guarded by `$XDG_RUNTIME_DIR/fsx-nvidia-powermizer`. A failed
  launch removes the guard so another shell can retry.

Most functions and bindings below are interactive-only. The PCManFM alias is
defined outside the interactive block.

## Aliases

| Alias | Expansion |
| --- | --- |
| `mv` | `~/.local/bin/copy --move` |
| `cp` | `~/.local/bin/copy` |
| `tree` | `~/.local/bin/tree -FaG -L 3 -T 10 --hyperlink=auto --color=auto` |
| `mkdir` | `mkdir -p` |
| `ls` | `twig -FU --almost-all` |
| `la` | `ls -la` |
| `which` | `command twig --which --color always --hyperlink=auto` |
| `pwd` | `ls -lnX` |
| `dust` | `ls -Sa --sort size --reverse` |
| `tile` | `tile_windows 3` |
| `lt`, `t` | `tree`, `lt` respectively |
| `l` | `la` |
| `pcmanfm` | `env GDK_DPI_SCALE=1.5 pcmanfm` |
| `f` | `unearth --index-if-watched -CH -F --color=always --hyperlink` |
| `ff` | `unearth --index-if-watched "*" -CHl -F --color=always --hyperlink --sort date desc --reverse` |

There is no ordinary `rm` alias in this Fish file. The alias-aware `sudo` wrapper
redirects elevated `rm` to Trash.

### Chat Sessions

Typing `codex`, `agy`, or `pi` in an
interactive Fish terminal on this host opens a session on the same tmux server
from the desktop, Mosh, SSH, or a local console. The name is the physical working
directory followed by the app, for example `~/Dev/netmgr-codex` or `~/Dev/netmgr-pi`. The desktop
`pi` command uses the current fork with `--no-install --thinking xhigh --session last`.
`pi-stock` runs the previous standalone CLI directly.
Path characters that would interfere with tmux targeting are percent-encoded.
In XFCE Terminal, Ctrl+C in Codex only copies a selection. Ctrl+Shift+C
keeps Codex's editing and interrupt actions but detaches instead of quitting.
Use Ctrl+C for those actions from Mosh. In agy, Ctrl+C detaches immediately.
Launch the same agent in the same directory to reattach. Ctrl+Alt+C passes
Ctrl+C through to the agent. See [tmux shortcuts](../tmux/README.md).
Automatic Codex sessions also opt into viewer-aware quit when both forks
support it: `/exit` and `/quit` detach a shared viewer and quit for the last one.
During a live upgrade, if the private `tmux-codex-rollout/server.sock` under the
login runtime directory supports viewer-aware quit, new Codex chats use it while
the default server is still old. Existing chats stay on their original server.
After the default server is upgraded, the rollout socket is only used to reattach
to chats it already owns. It is not a second default for other apps.
Symlinks and their targets share a session for the same agent. On each server,
the physical path wins; if only an older symlink-based name exists and it still
resolves to this directory, the launcher reuses it. Attaching does not relaunch
the app or apply new app arguments. A match on a private
tmux recovery socket takes priority over the default socket. If multiple
recovery sockets have the same match, the launcher lists them and lets you
choose rather than starting another chat. Closing the XFCE tab detaches it.
When the chat process actually exits, tmux closes its automatic session and
returns to the original Fish prompt. Previously named sessions are not renamed.

Already inside tmux, or when running a script, pipe, help command, or
supported non-interactive mode, the app runs normally without
creating a session. Use `command codex` or `command agy` to run
the underlying executable directly. These bypass
the Fish defaults too: the Codex function retains its existing approval and
sandbox bypass, and the agy function still removes the SSH variables.
For a direct desktop Pi launch, use `env -u DESKTOP_AGENT_TMUX_FISH pi`.

New Fish shells load this automatically. In an existing prompt, run
`source ~/Dev/config/fish/agents.fish` to enable it there without reopening the
terminal. From a Mosh shell, go to the project directory and run the usual app
command, for example `codex resume --last`. A plain `tmux ls` only lists the
default server's sessions.

## Commands And Functions

| Function | Behavior |
| --- | --- |
| `cd PATH...` | Delegates explicit arguments to zoxide's `__zoxide_z`. `cd .` does not launch a picker. |
| Plain `cd` | Picks recursive directories rooted at the current directory using the friz source command below, then navigates through zoxide. |
| `cdi` | Calls zoxide's interactive `__zoxide_zi`. |
| `mkcd PATH...` | Runs `mkdir -p --` for the arguments and, on success, changes into the first one. |
| `nano ARGS...` | Runs the real nano command. |
| Plain `nano` | Picks from a nonempty `/tmp/fzf-history-$USER/universal-last-files-$fish_pid`, otherwise invokes friz without that history input, then opens the selection. |
| `expose PATH [NAME]` | Resolves a path and symlinks it into `~/.local/bin`, using the basename unless a name is supplied. |
| `unexpose NAME` | Removes the corresponding local-bin symlink, refusing a non-symlink. |
| `sudo COMMAND ...` | Resolves literal Fish aliases and their chains before invoking sudo; see below. |
| `clipboard [FILE]` | Copies stdin if it is not a terminal; otherwise reads the supplied file. Both use `fish_clipboard_copy`. |

### Alias-aware sudo

The resolver and wrapper stay in `config.fish`. There is no separate command
registry: the resolver identifies Fish-generated aliases, reads their single
command body and tokenizes it using Fish's `read --tokenize-raw` and
`read --tokenize`. Nested aliases such as `l -> la -> ls ->
twig`, self-wrappers such as `mkdir`, and explicit `command` wrappers share this
mechanism. Binary paths are selected before elevation and made absolute without
following symlinks; quoted arguments, empty arguments and literal metacharacters
remain separate argv elements. No alias body is evaluated as shell source and
no additional Fish process is started.

Examples:

```fish
sudo ls /root
sudo la -S /root
sudo -u root f pattern /root
sudo ff /root
sudo -- rm -- 'a file'
```

Two elevated-command policies apply after expansion:

- `rm` uses `~/.local/bin/trash`, including after sudo options or a `command`
  decorator. Failed trashing never falls back to permanent deletion. An explicit
  executable path such as `/usr/bin/rm` deliberately bypasses this substitution.
- Unearth's `--index-if-watched` option becomes `--live`, so elevated `f`/`ff`
  do not use the daemon or create root-owned indexes. Rewriting stops at the
  command's `--` boundary; explicit `unearth --index` remains explicit.

Sudo flags and leading environment assignments are preserved. Native edit,
shell, login, list, validation, version and help modes pass through unchanged;
their operands are not interpreted as aliases. Simple `env NAME=value COMMAND`
wrappers are supported, including the PCManFM alias; `env` executes an external
command, not a Fish function. With an explicit `env PATH=...`, inner-command
lookup is left to env. Other env option forms and unknown sudo options fail
with an explanation rather than guessing command boundaries.

Cycles, multi-command aliases, substitutions and dynamic shell syntax are
rejected. Parent-shell operations such as `cd` cannot be elevated equivalently;
other arbitrary functions require an explicit external command. `sudo nano`
uses the external editor, not the user's interactive picker.

The former `~/.config/fish/functions/sudo.fish` wrapper was disabled as
`sudo.fish.disabled`; it must not be re-enabled alongside this implementation.
Sourcing the main config also erases a previously loaded wrapper/event handler.
Reload an existing shell with `source ~/.config/fish/config.fish`.

Verification (behavior IDs: `SUDO-ALIAS`, `SUDO-ARGV`, `SUDO-POLICY`,
`SUDO-OPTIONS`, `SUDO-REJECT`):

```sh
python3 -B -m unittest discover -s fish -p test_sudo.py -v
```

Tests load the production aliases and marked dispatcher, replacing only the
final elevation boundary in memory with an exact-argv capture. They run in
private HOME/XDG/PATH fixtures with no sudo executable or runnable target tools,
so no privileged command is executed. A negative control confirms that the
oracle rejects bypassed alias expansion.

Plain `cd` uses this source pipeline; friz owns launching and refreshing
unearth rather than consuming a shell pipe or the directory-history file:

```sh
friz --height 40% --reverse --refresh-source-once --header="Select path" \
  --source unearth --index "*" -d -H --color=never .
```

The selected directory is passed to `__zoxide_z`. If a non-directory result is
returned, the wrapper uses its parent directory. Cancelling an empty selection
does not navigate. There is no `--timeout 60` or `--live-source` in this command.

## Ctrl+Up Picker

The search root starts as the current directory. If the current token names
an existing directory, it searches there; if the token's parent exists, it
searches that parent. A leading `~` is expanded to the home directory, so
`nano ~` searches home. The whole current path token is replaced, including
the `/etc` in a token under the cursor, rather than appending another path.

| Command buffer at invocation | Results | Selecting a result |
| --- | --- | --- |
| Empty or whitespace-only | Files and directories | A directory changes the current directory; an existing file opens with `xdg-open` in its preferred application. The buffer is cleared and repainted. |
| Starts with `cd` | Directories (`-d`) | Inserts an escaped path, replacing a nonempty current token. Does not execute the command. |
| Starts with `nano` or `cat` | Files (`-f`) | Inserts an escaped path without executing. |
| Other nonempty input | Files and directories | Inserts an escaped path without executing. |

All modes use `--height 40% --reverse --refresh-source-once`, the `Select path`
header, and `--source unearth --index "*" -H --color=never SEARCH_ROOT`.
Only the command-specific file/directory filters vary. An invalid nonempty
result in the empty-buffer branch falls back to insertion instead of opening.

## Navigation And Bindings

| Input | Handler |
| --- | --- |
| Enter (`\r`), insert/default modes | `smart_enter`: executes the command; no history-file flushing. |
| Ctrl+Up (`ESC [1;5A`) | `smart_ctrl_up`. |
| Alt+Left / Alt+Right, insert/default modes | `smart_prevd` / `smart_nextd`: Fish `prevd` / `nextd`, followed by prompt repaint. Named keys and legacy escape sequences are both bound. |
| Alt+Backspace or `ESC DEL`, insert/default modes | `backward-kill-word`. The patched terminal also sends this sequence for Ctrl+Backspace. |
| Unit separator (`0x1f`), insert/default modes | `xfce_click_handler`. |

The [terminal's directory hyperlink insertion](../xfce4-terminal/README.md)
uses `__XFCE_CLICK__:<path>` followed by byte `0x1f`. An otherwise empty
command buffer and a directory result trigger `__zoxide_cd`. Existing command
text instead keeps the path as input after markers/control bytes are removed.
The handler repaints after navigation so the displayed directory is current.

[Wayland mouse back/forward handling](../wayland/README.md) emits Alt+Left /
Alt+Right only for Xfce Terminal. Fish's directory stack is distinct from
zoxide's database: `__zoxide_auto_report` runs after commands and adds valid
directory arguments and parents of existing file arguments to zoxide in one
batch; that reporting does not navigate or build the `prevd` stack itself.

## Prompt Hooks And Color Tooling

`show_timestamp_after_command` prints the timestamp and elapsed milliseconds
from `CMD_DURATION_NS` after execution, falling back to zero if the shell does
not supply a valid value. Its six fractional digits are the remaining
nanoseconds within the millisecond. The separate `fish_prompt`
hook `__restore_ibeam_cursor` prints `ESC [6 q` with builtin printf only when
stdout is a terminal; it does not alter the recorded command duration.

`print_extension_groups.sh` reads `LS_COLOURS_FILE` if set, otherwise probes
the normal Fish dircolors path and script-relative paths. It parses extension,
file-type, and named-file styles and prints colored groups/swatches to stdout;
errors go to stderr. It does not modify the color file or shell environment.
