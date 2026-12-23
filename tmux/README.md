# Tmux

Prefix-free controls for the patched native tmux backend. This is not a
configuration for unmodified upstream tmux: options, selection behavior, and
integration helpers depend on the local tmux build.

```text
tmux/
|-- tmux.conf          Controls, history, mouse behavior, and titles
|-- integration.conf   Clipboard/environment and Mosh hooks
|-- tmux.fish          Private-socket selection wrapper
|-- link.sh            Configuration symlink installer
|-- test_palette.py    Private-server test for desktop colours across viewer changes
`-- README.md
```

## Installation Order

1. Install the patched tmux executable and its companion helpers from the tmux
   project. This directory does not build or install them.
2. Ensure `~/.local/libexec/tmux/integration.conf`, `clipboard.sh`, and
   `attach-environment.sh`, plus `~/.local/bin/tmux-mosh`, are installed.
   The checked-in `integration.conf` describes that integration, but `link.sh`
   does not install it into libexec.
3. Run `bash tmux/link.sh` for the three configuration links below, or use
   the full `bootstrap.sh`. Bootstrap also links `integration.conf` and, if
   present, `~/repos/tmux/build/runtime/tmux`, the two helpers from
   `~/repos/tmux/scripts/` and `~/Dev/tmux-mosh/tmux-mosh`.
4. Use the Fish wrapper for new tmux commands. Linking configuration does not
   restart existing servers, replace their running configuration, or close sessions.

`link.sh` creates these links. The paths shown under `~/.config` use
`XDG_CONFIG_HOME` instead when it is set to an absolute path:

| Target | Source |
| --- | --- |
| `~/.tmux.conf` | `tmux/tmux.conf` |
| `~/.config/tmux-simple/tmux.conf` | The same `tmux/tmux.conf`, as a compatibility alias |
| `~/.config/fish/functions/tmux.fish` | `tmux/tmux.fish` |

The installer accepts missing targets and recognized links to this repository,
including the old tmux-simple locations and the legacy main config. It refuses
foreign files/links instead of removing them. The XDG compatibility path is
not a second configuration to source. [Legacy tmux](../legacy/tmux/README.md)
is retained separately and is not included by the active config.

## Controls And History

The shared pane uses the white foreground and black background from the
[desktop profile](../xfce4-terminal/xfce4-terminal.xml). With these defaults
in `window-style`, applications can query the desktop colours even when the
first viewer is Mosh or there are no viewers. Attaching XFCE later does not
require an application to detect its colours again. Both viewers see the same
application styling; the terminal's 16-colour palette is not rewritten.
White is specified as the fixed 256-colour cube entry 231 so VTE applies
faint text styling just as it does to the default foreground outside tmux.
Literal RGB white answers the same palette query but does not dim in VTE.
If you change the desktop foreground or background, update `window-style` to match.

- No status bar, prefix, or inherited root/copy-mode bindings; history is
  100,000 lines and the window follows the latest interacting/resizing viewer.
- Ordinary clicks reach mouse-aware applications. Drag, double-click, and
  triple-click select tmux history when the application does not own the mouse.
- Ctrl+drag selects a rectangle; mouse-aware applications keep their gestures.
- Ctrl+C copies a tmux selection without clearing it. In XFCE Terminal,
  Ctrl+C in Codex only copies: it leaves the draft and running work alone
  when nothing is selected. Use Ctrl+Shift+C to clear a draft, interrupt
  work or detach at an idle prompt. From Mosh, use Ctrl+C for those actions.
  A quit through this shortcut detaches only the requesting viewer, even
  the last one. Older Codex sessions without viewer support detach immediately
  on that shortcut.
- In Pi use Ctrl+Shift+C in XFCE Terminal or Ctrl+C over Mosh. The shortcut
  interrupts a running turn, clears an idle draft, or detaches that viewer
  at an empty idle prompt. Desktop Ctrl+C and a distinct shifted shortcut
  over Mosh do nothing during live Pi input. Without viewer support, the
  mobile shortcut detaches directly and the desktop shortcut uses native clear.
- In automatic Codex sessions and Pi with the viewer extension, submitting
  `/quit` or `/exit` detaches just the viewer pressing Enter, even the last
  viewer. The agent keeps running. This requires an editor with tagged
  Enter support. Outside tmux these commands still quit the application.
- In agy Ctrl+C detaches immediately and Ctrl+Shift+C does nothing.
- Ctrl+Alt+C sends Ctrl+C to the agent from live input. In automatic Codex
  sessions it can quit Codex at an empty idle prompt on the last viewer.
  In agy a typed `/exit` can still close the application for everyone.
- Typing returns to live input with the patched backend. Wheel history uses
  the local XFCE terminal's **Rows per wheel notch** while smooth wheel scrolling
  is enabled. Fractional rows accumulate separately in each direction for each
  attached client. Other clients default to five rows per notch. Scrolling
  explicitly refreshes the client to avoid stale rows.
  With copy-mode line numbers off, wheel browsing also refreshes a stale copy
  of the pane history before scrolling, but leaves a selection's backing grid
  intact. Scrolling a completed selection to the bottom preserves it until the
  next downward wheel event.
- Shift+PageUp/Down explicitly browse history, including in mouse-aware apps.
- Truecolor, hyperlinks, clipboard integration, and CSI-u extended keys are enabled.

Keep [Xfce Terminal](../xfce4-terminal/README.md)'s
`misc-prefer-mouse-selection=false` so applications receive their mouse input.
Shift+drag still selects in the terminal itself.

## Titles

Directory-named chat sessions such as `~/tasks/phone-management-agy` use the
short title `tmux - agy - ~/tasks/phone-management`. It shows the pane's
working directory rather than the encoded session name. XFCE adds its usual
`- Terminal` suffix. While Codex is working, its spinner appears next to
the app label, for example `tmux - codex ⠙ - ~/repos/codex`.

The app label follows the pane, not the session-name suffix. When an agent
exits and Fish returns to its prompt, the same session shows
`tmux - fish - ~/tasks/phone-management`. Recognized agent markers in the
pane title, including the outdated-version strike and the yellow restart
marker, remain authoritative
while a wrapper shell owns the foreground process group.

Ordinary names still show the session and pane title. Codex-aware formatting
in these sessions includes the real working directory, task, activity spinner,
attention state and outdated-version marker when present. All title formatting
runs inside tmux without starting an external command.

## Socket And Environment Flow

```text
Fish tmux ARGS -> explicit -S/-L or inherited TMUX? -> native tmux unchanged
              -> otherwise private socket -> native tmux -S .../server.sock ARGS
client attach -> attach-environment.sh + tmux-mosh ensure
new session   -> import client environment only if a client exists
              -> tmux-mosh ensure
selection copy -> clipboard.sh -> desktop clipboard
```

`tmux.fish` preserves the original arguments and selects
`tmux-simple-UID/server.sock` under an absolute `$XDG_RUNTIME_DIR`. If that
variable is missing or relative, it tries the user-owned, non-symlink
`/run/user/UID` before falling back to `/tmp`. This lets remote shells find the
desktop server. The socket directory must be user-owned, not a symlink, and
mode 0700.

The integration avoids importing a detached client's nonexistent environment
and does not blindly overwrite the desktop display variables with a headless
client's values. The external clipboard helper preserves desktop clipboard
access; `tmux-mosh` supplies sizing integration when Mosh is detected.

## Palette Check

From the repository root, run `python3 -B tmux/test_palette.py` with the
patched tmux on `PATH`, or set `TMUX_BIN` to the binary to test. It starts a
private server with the production `window-style` but no desktop hooks,
checks the OSC 10/11 color replies before and after viewers attach, and
removes the private server. Add `--render` to compare normal and faint text
in VTE; that mode needs PyGObject, GTK 3, VTE 2.91, and a graphical session.
