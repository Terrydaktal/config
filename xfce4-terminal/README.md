# Xfce Terminal

Preferences for the locally modified Xfce Terminal build. The configuration
enables features implemented in that build; installing these files alone does
not add the patches to a stock terminal.

```text
xfce4-terminal/
|-- accels.scm              GTK action accelerators
|-- terminalrc              Menubar and word-selection settings
|-- xfce4-terminal.xml      Xfconf preferences
`-- README.md
```

## Configuration Locations

| Repository file | Desktop location |
| --- | --- |
| `accels.scm` | `~/.config/xfce4/terminal/accels.scm` |
| `terminalrc` | `~/.config/xfce4/terminal/terminalrc` |
| `xfce4-terminal.xml` | `~/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-terminal.xml` |

These files need their own links or installation; `../bootstrap.sh` does not
currently link them. Xfconf owns the live XML state, so do not replace its file
while the channel is being written. A single live preference can instead be
set through Xfconf, for example:

```sh
xfconf-query -c xfce4-terminal -p /misc-prefer-mouse-selection -n -t bool -s false
```

## Appearance And Session

- Runs `~/.local/bin/fish` as a custom command, not as a login shell.
- Uses `Hack Tight 11`; the font asset is in [Fish's font folder](../fish/fonts/hack-tight/).
- Solid black background, white foreground, an explicit 16-color palette,
  bright bold colors, and no theme-derived colors.
- Non-blinking I-beam cursor, no scrollbar, and 50,000 lines of terminal history.
- Hidden menubar, slim tabs, and a tab bar that is not always visible.
- Bell, close confirmation, and the unsafe-paste dialog are disabled.
- Word selection includes `-A-Za-z0-9_./?%&#+_~`.
- The patched resize hints retain minimum/base sizes without character-cell
  resize increments, allowing pixel-level window resizing.

## Keyboard And Clipboard

Only uncommented entries in `accels.scm` override accelerators. Copy is
`Ctrl+C`, paste is `Ctrl+V`, and new-tab, zoom-in, and zoom-out are explicitly
unbound there. Commented entries are not active overrides.

| Input | Patched terminal behavior |
| --- | --- |
| `Ctrl+C` with a native or attached local tmux history selection | Copies without clearing the selection or jumping to the bottom. |
| `Ctrl+C` without either selection | Reaches the foreground application's own handler or interrupt handling. |
| `Ctrl+Shift+C` | Remains available for SIGINT. |
| `Ctrl+V` with text | Pastes the clipboard text. |
| `Ctrl+V` without terminal-pasteable text in a detected Codex-like agent | Sends the encoded Ctrl+V to the application so it can handle richer clipboard formats, such as images. |
| `Ctrl+Backspace` | Sends `ESC DEL`, the same sequence as Alt+Backspace, globally. Fish binds it to backward word deletion. |
| `Shift+Enter`, `Ctrl+Enter`, or `Alt+Enter` in detected Codex/Gemini/agy sessions | Sends LF (`Ctrl+J`). |
| Those modified Enter combinations with tmux in the foreground | Preserves the modifier using CSI-u so tmux can choose behavior for its active pane. |

The clipboard fallback does not convert images to text. The receiving agent
must support reading the clipboard itself. [CopyQ](../CopyQ/README.md) uses
Ctrl+V for its automatic paste, so it follows this same path.

## Mouse And Hyperlinks

Standard terminal behavior includes double-clicking to select text and then
middle-clicking to paste that selection, and Ctrl+left-clicking a hyperlink to
open it in its associated application. These are not additions from this fork.

The modified build adds middle-click hyperlink insertion and opening an
existing local path by double-clicking to select it and then Ctrl+clicking it.
The selected-path fallback accepts `file://` URIs, absolute paths, `~/...`, and
paths relative to the terminal's current directory; nonexistent paths do not
open. URI activation uses the actual click timestamp when available.

Configured hyperlink actions are Ctrl+left-click to open, Ctrl+Shift+left-click
to insert, and middle-click to insert. Middle-click does not open a URI. On
blank terminal space, the patched selection-paste fallback requires an active
selection rather than blindly pasting an unrelated selection.

`misc-prefer-mouse-selection=false` lets mouse-aware applications receive
ordinary mouse events. Shift+drag remains available for native terminal
selection. Automatic local-path detection is enabled and hyperlink tooltips
are disabled.

## Fish Integration

Directory hyperlink insertion produces this input stream:

```text
directory hyperlink -> __XFCE_CLICK__:<directory><byte 0x1f>
                    -> Fish xfce_click_handler
```

The suffix is the actual unit-separator byte, not the literal text `\x1f`.
With an otherwise empty command buffer, Fish changes directory using its
directory-history-aware helper and repaints the prompt. With text already in
the buffer, it removes the marker/control bytes and inserts the path without
changing directory. See [Fish](../fish/README.md) for Ctrl+Up picking and the
other navigation bindings.

Mouse back/forward is translated to Alt+Left/Alt+Right only when this terminal
is the target application, by the [Wayland daemon](../wayland/README.md).
Fish then calls `prevd`/`nextd` and repaints the prompt. This translation is not
a terminal accelerator or a global replacement for browser back/forward.

## Tmux Integration

The [tmux configuration](../tmux/README.md) provides application mouse
forwarding, retained history, explicit Ctrl+C copying, and terminal titles.
It requires the patched native tmux backend and its installed integration
helpers. Selection does not automatically copy to the clipboard.

Keep application mouse forwarding enabled in the terminal. The terminal,
tmux, and Fish are separate layers; their READMEs describe their respective
settings rather than treating tmux behavior as an Xfce preference.
