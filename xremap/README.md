# xremap Keyboard Normalization

xremap combines input state from the Corsair keyboard's two interfaces and the
gaming mouse's keyboard interface. It handles keyboard shortcuts and emits normal
or remapped keys through one virtual keyboard named `xremap normalized keyboard`.
The mouse's wheel/button interface is handled separately by the Wayland scroll
daemon, not by this xremap configuration.

## Files

Paths below are relative to the configuration repository root:

```text
xremap/
|-- README.md
|-- meta-keyboard.yml
|-- test_meta_keyboard.py
`-- xremap-launch-scoped
systemd/user/
`-- xremap-meta-keyboard.service
```

| File | Purpose, Inputs And Outputs |
|---|---|
| [meta-keyboard.yml](meta-keyboard.yml) | Matches physical key combinations and device filters; produces remapped keys, suppressed input or launch commands. |
| [xremap-launch-scoped](xremap-launch-scoped) | Takes a command and its arguments; starts it in a separate transient systemd user service. |
| [test_meta_keyboard.py](test_meta_keyboard.py) | Reads the YAML configuration; checks device scope, rule ordering, exact combinations and executable repository launch targets without reading input devices or invoking actions. |
| [xremap-meta-keyboard.service](../systemd/user/xremap-meta-keyboard.service) | Runs xremap against the three explicit `/dev/input/by-id/` keyboard interfaces and the repository YAML file; watches configuration changes and device hotplug. |

The service unit is installed at
`~/.config/systemd/user/xremap-meta-keyboard.service`. Its stable device paths avoid
depending on changing `/dev/input/eventN` numbers.

## Input Flow

**Shortcut matching happens inside xremap before keyboard events are emitted
through the virtual keyboard. It does not happen after device identity has been
discarded.**

1. xremap reads events from the selected physical keyboard-capable interfaces.
2. It maintains shared modifier state across those interfaces.
3. It matches shortcuts using that shared state and the triggering key's source
   device, applying the mouse-only rule before the shared rule.
4. A match can launch a command, suppress input or emit replacement keys. Normal
   unmatched keyboard input is forwarded through the same virtual keyboard.
5. KWin, applications and the scroll daemon receive the resulting virtual keyboard
   events. Launch commands are a separate action, not keys replayed to an application.

```text
Corsair keyboard interfaces + mouse keyboard interface
                         |
                         v
          xremap: shared modifier state
             + source-aware shortcut matching
                         |
             +-----------+-----------+
             |                       |
             v                       v
      launch / suppress       normal / remapped keys
                                     |
                                     v
                       xremap normalized keyboard
                                     |
                                     v
                       KWin / apps / scroll daemon
```

The [upstream event handler](https://github.com/xremap/xremap/blob/master/src/event_handler.rs)
keeps modifier state while passing the input device into shortcut matching.

## Device Scoping

Combining input state does not prevent device-specific mappings:

- Holding Meta on the mouse and pressing Ctrl+1 on the keyboard can form one
  Ctrl+Meta+1 shortcut because modifiers are shared inside xremap.
- The first keymap rule restricts its backtick combinations to the mouse's keyboard
  interface. It invokes KWin's desktop depth preview action.
- Backtick combinations triggered on the physical keyboard reach the shared rule
  instead and open applicationlauncher. Holding the mouse's Meta button does not
  make a backtick key pressed on the keyboard count as a mouse-originated trigger.

- A mouse-only `modmap` hook records when its left Meta is down, forwarding the
  original press and release. Only in that mode does keyboard Escape with Meta
  undo a move or resize, or redo with Alt. Keyboard Meta+Escape still reaches KDE System Monitor.

The keymap rules use `exact_match: true`: extra held modifiers do not automatically match
a less-specific shortcut. The virtual keyboard output is a single device; it does
not expose the original physical device identity to downstream shortcut consumers.

## Configured Shortcuts

`Super` in the YAML means Meta; `grave` means the backtick key.

There are three distinct outcomes: run a command, block the combination, or emit a
different key through `xremap normalized keyboard`.

### Direct Actions

These mappings run commands using YAML `launch:` actions. **They do not translate
the combination into a replacement key on the virtual keyboard.** The triggering
key is consumed instead of being forwarded to the application.

| Input | Command Action |
|---|---|
| Keyboard Meta+grave, Ctrl+grave or Ctrl+Meta+grave | Launch `~/.local/bin/applicationlauncher` through `xremap-launch-scoped`. |
| Mouse-originated Meta+grave, Ctrl+grave or Ctrl+Meta+grave | Invoke KWin's `ToggleDesktopDepthPreview` action through D-Bus. No synthetic keyboard shortcut is sent. |
| Mouse Meta held + keyboard Escape | Undo the last move or resize via KWin's `UndoLastWindowResize` action. |
| Mouse Meta held + Alt+Escape | Redo a move or resize via KWin's `RedoLastWindowResize` action. |
| Numpad `*` or `/` (`KEY_KPASTERISK` or `KEY_KPSLASH`) | Run `~/Dev/dictation/rambler/toggle.sh --cancel` to discard active Whisper or Rambler dictation without pasting. Idle presses do nothing. |
| Ctrl+numpad `/` | Retry the latest cancelled recording through the local transcription server and paste into the focused application. Ignored while recording or already retrying. |
| Meta+5 | Run `chrome/activate-or-launch-chrome.sh` to launch Chrome, activate it or cycle its existing windows. |
| Ctrl+1-9 | Run `kwin/launch-taskbar-app.sh N` to launch the Nth pinned taskbar app, preferring its new-window action. |
| Ctrl+Meta+1-3 or Ctrl+Meta+5-9 | Run `kwin/launch-taskbar-app.sh N` for the corresponding pinned application. |
| Ctrl+Meta+4 | Run `firefox/firefox-new-window-fast` to open Google in a new Firefox window. |

### Blocked Shortcuts

These mappings discard the triggering key without running a command or emitting
a replacement key.

| Input | YAML Mapping | Virtual Keyboard Replacement |
|---|---|---|
| Ctrl+W | `C-w: null` | None. W is consumed, so the original Ctrl+W shortcut does not reach the application. |

### Virtual Keyboard Translations

These mappings do not launch commands directly. **They replace the input
combination with the exact output key below**, emitted through
`xremap normalized keyboard`. KWin or KDE then handles that output key.

| Physical Input Combination | Virtual Keyboard Output | Downstream Action |
|---|---|---|
| Numpad Enter (`KEY_KPENTER`) | `KEY_MUTE` | KDE's Audio Volume mute action toggles audio mute. |
| Ctrl+Shift+Up (`C-Shift-Up`) | `F24` | KWin's `copyq-window-toggle` shortcut shows, focuses or minimizes CopyQ. |
| Ctrl+Meta+Shift+Up (`C-Shift-Super-Up`) | `F24` | The same KWin CopyQ shortcut. |

### Unmatched Input

Other keyboard input is forwarded unchanged through the virtual keyboard. These
rules use exact modifier matching, so, for example, Ctrl+Shift+W is not blocked by
the Ctrl+W rule. Command actions and blocked combinations suppress their triggering
key, not every modifier event: a held Ctrl or Meta key can still be visible in the
virtual keyboard's modifier state.

## Downstream Responsibilities

KWin handles F24 and the depth-preview action invoked through D-Bus. KDE's Audio
Volume shortcut handles `KEY_MUTE`. These final actions are distinct from xremap's
earlier shortcut matching.

The separate [Wayland scroll daemon](../wayland/README.md) reads the normalized
virtual keyboard for modifier state and handles Meta-scroll minimize/restore,
Shift-scroll desktop zoom, Ctrl+Meta+middle-click window closing and terminal-only
back/forward navigation. It also checks physical modifiers for mouse-action races.
Those mouse actions are not mappings in `meta-keyboard.yml`.

Startup order matters: xremap creates the normalized keyboard before the scroll
daemon selects its input devices. The scroll service declares `Requires=` and
`After=` on `xremap-meta-keyboard.service`.

The final KDE shortcuts and plugin configuration are documented in
[KDE](../kde/README.md). Direct launch implementations are documented alongside
[the taskbar helper](../kwin/README.md), [Chrome](../chrome/README.md),
[Firefox](../firefox/README.md), and
[applicationlauncher](../applicationlauncher/README.md). The
[CopyQ README](../CopyQ/README.md) follows the emitted F24 through its KWin
toggle and clipboard-paste paths; [systemd](../systemd/README.md) indexes the
installed user units.

## Launcher Ownership

`xremap-launch-scoped COMMAND ARG...` normally starts each GUI launch in its own
transient user service, outside xremap's service cgroup. `ExitType=cgroup` allows a
launcher to exit while its background GUI child stays alive. If the user manager
is unavailable, the wrapper falls back to executing the command directly; that
fallback does not provide separate service ownership.

## Management And Tests

YAML edits reload automatically through `--watch=config,device`; an ordinary
mapping edit does not require restarting xremap, KWin or the scroll daemon.

Inspect the service and its logs:

```sh
systemctl --user status xremap-meta-keyboard.service --no-pager
journalctl --user -u xremap-meta-keyboard.service -n 50 --no-pager
```

If shortcut handling needs recovery after stopping services or probing devices,
restart the existing shortcut stack:

```sh
systemctl --user restart xremap-meta-keyboard.service wayland-scroll-daemon.service ydotool.service
```

That is recovery, not a required step after editing YAML. Restarting xremap can
terminate applications still owned by its service cgroup, including applications
launched through the direct-execution fallback; prefer automatic configuration
reload during active work.

From the repository root, run the regression tests using the system PyYAML package:

```sh
UV_CACHE_DIR=/data/.cache/uv uv run --no-project --python /usr/bin/python3 python xremap/test_meta_keyboard.py
```
