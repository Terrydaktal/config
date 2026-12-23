# Systemd User Services

User-session service units and the PowerDevil helper. Machine-wide units are
kept under [`../etc/systemd/system`](../etc/README.md), matching their distinct
installation scope.

The [optional Nebula installer](../nebula/README.md) copies `nebula-https.service`, `nebula-expiry.service` and `nebula-expiry.timer` to the user unit directory. The timer runs the certificate check once a day.

```text
systemd/
|-- user/
|   |-- build-support/script_runtime.py
|   |-- xremap-meta-keyboard.service
|   |-- wayland-scroll-daemon.service
|   |-- copyq-window-toggle-loader.service
|   |-- copyq-show-window.service
|   |-- kde-refresh-powerdevil-after-lock.service
|   |-- kde-refresh-powerdevil-after-lock
|   `-- krfb-tunnel.service
`-- README.md
```

## Units And Data Flow

| Unit | Starts/consumes | Purpose |
| --- | --- | --- |
| `xremap-meta-keyboard.service` | `xremap/meta-keyboard.yml`, configured by-id keyboard endpoints | Normalizes input, maps keys, blocks Ctrl+W, and launches scoped actions. Watches config/device changes. |
| `wayland-scroll-daemon.service` | `wayland/wayland_scroll_daemon.py`; requires/starts after xremap | Modifier-wheel, mouse close, and terminal back/forward handling. |
| `copyq-window-toggle-loader.service` | `CopyQ/ensure-copyq-window-toggle` | Waits for KWin's scripting interface and loads the tracked [CopyQ toggle script](../kde/kwin/scripts/copyq-window-toggle/README.md) directly if not already loaded. A oneshot loader, not a second CopyQ process. |
| `copyq-show-window.service` | `~/.local/bin/copyq show` | On-demand fallback when the KWin toggle finds no CopyQ window; not enabled as a login target. |
| `kde-refresh-powerdevil-after-lock.service` | `~/.local/bin/kde-refresh-powerdevil-after-lock` | Tracks brightness/lock signals and refreshes PowerDevil after unlock. |
| `krfb-tunnel.service` | `~/repos/krfb/install/bin/krfb` and its Qt plugins | Starts the custom Krfb build; the unit allows localhost and denies other IP addresses for SSH-tunnel use. |

The input units include this workstation's graphical/session environment.
xremap launch commands go through a scoped launcher so newly started GUI
applications normally belong to their own transient user services rather than
the remapper's cgroup. See [xremap](../xremap/README.md) for fallback limitations
and safe restart considerations.

`ydotool.service` is a dependency of the overall input/paste setup but its
definition comes from the installed package, not this folder. Obsolete
`xremap-wheel.service`, `xremap-keyboard.service`, and
`launch-taskbar-app@.service` are not part of this layout.

## PowerDevil Helper

`kde-refresh-powerdevil-after-lock` watches KDE brightness and lock signals
with `dbus-monitor` and reads/restores brightness through `qdbus6`.
It remembers validated brightness while unlocked, freezes tracking around
locking, and on unlock reparses configuration, restarts
`plasma-powerdevil.service`, waits two seconds, and restores the saved value.
A ten-second cooldown rate-limits repeated refreshes; it is not an additional
ten-second delay on every unlock. Its state file is
`$XDG_RUNTIME_DIR/kde-refresh-powerdevil-after-lock.brightness` (or the same
basename under `/run/user/$UID` when `XDG_RUNTIME_DIR` is unset).

Use the [script versioning instructions](../build-support/README.md) to stamp
the helper for standalone `--version` queries, which use the adjacent
`build-support/script_runtime.py`.

This is independent of the monitor-identity/compositor recovery helper
described in [Wayland](../wayland/README.md).

## Installation And Management

`bootstrap.sh` migrates/links these units at `~/.config/systemd/user/` and
links the PowerDevil helper into `~/.local/bin/`. It reloads the user manager
and enables the available startup units, including packaged ydotool, without
starting or restarting those units immediately. `copyq-show-window.service` is
linked but not enabled. The programs, plugins, Python
dependencies, input-device permissions, and kernel uinput support must also
exist. Krfb and CopyQ builds are not installed by linking service definitions.

After editing units, reload their definitions:

```sh
systemctl --user daemon-reload
```

To recover the full shortcut stack after stopping/probing devices:

```sh
systemctl --user restart xremap-meta-keyboard.service wayland-scroll-daemon.service ydotool.service
```

That restarts running input processes; it is not needed for a README change.
YAML edits are watched by xremap. Restarting xremap can terminate applications
still owned by an older/fallback remapper service cgroup; save work first.
Inspect a unit without restarting anything using `systemctl --user status UNIT`
and `journalctl --user -u UNIT -b`.
