# Wayland Window Management (KDE Plasma 6)

Wayland input and window-management helpers for KDE Plasma. The daemon reads
evdev input, selectively grabs the physical mouse, forwards required events
through a virtual device, and invokes KWin actions. Keyboard normalization and
launch mappings are documented separately in [xremap](../xremap/README.md).

```text
wayland/
|-- wayland_scroll_daemon.py
|-- meta-wheel-minimize-wayland
|-- meta-wheel-restore-wayland
|-- meta-wheel-close-wayland
`-- README.md
```

## The Architecture

The system consists of a single **Unified Python Daemon** that acts as the "brain," and several specialized **Action Scripts** that perform the actual window manipulations.

### 1. The Daemon (`wayland_scroll_daemon.py`)
This is the core background process. It performs the following roles:
*   **Keyboard Tracking**: Waits for `xremap normalized keyboard` and watches it for shortcut modifiers (`Ctrl`, `Meta`, `Shift`). At mouse-action time it also reads the physical modifier state directly, avoiding ordering races between xremap's virtual keyboard and the mouse endpoint.
*   **Hotplug Recovery**: Tracks the current `/dev/input/event*` topology, rediscovers physical modifier devices after keyboard or mouse hotplug, and force-reopens any descriptor that reports an input error. Changed event numbers therefore do not require hard-coded updates.
*   **Dynamic Mouse Grab**: To preserve 1000Hz gaming mouse performance, it only "grabs" the mouse when a modifier key (`Meta` or `Shift`) is held down and no physical mouse button is already pressed. Clicks that start before the modifier are left on the normal compositor path. Grab and ungrab transitions are serialized, roll back partial grabs, and publish the successful state only after the kernel operation completes.
*   **Stable Mouse Selection**: Opens the real wheel/button endpoint through `/dev/input/by-id/usb-04d9_USB_Gaming_Mouse-event-mouse`, so it does not matter whether the kernel assigns the mouse endpoint to `event3`, `event4`, or another number.
*   **Wheel Normalization**: Resolves wheel data at each input report boundary, prefers ordinary `REL_WHEEL` steps when both formats are present, and accumulates `REL_WHEEL_HI_RES` units as a fallback for high-resolution-only devices.
*   **Input Swallowing**: It prevents grabbed mouse events such as modifier scroll and `Ctrl+Meta+Middle Click` from reaching the active application. Meta wheel actions are suppressed whenever Ctrl is also held. Terminal back/forward clicks are converted to `Alt+Left` / `Alt+Right` only in `xfce4-terminal`; otherwise ungrabbed clicks remain on the compositor path without a duplicate virtual event. `Ctrl+Meta+1-9` is handled by the separate `xremap-meta-keyboard` service, which normalizes the split keyboard endpoints and launches the numbered taskbar app directly.
*   **Cleanup Logic**: Releases tracked virtual mouse buttons when modifier-driven mouse grabbing is dropped, and force-releases common modifiers/buttons on daemon shutdown so the desktop does not stay stuck in a grabbed state.

### 2. The Action Scripts
These scripts are triggered by the daemon and use `kdotool` to interact with KWin's internal window IDs.

*   **`meta-wheel-minimize-wayland`**: Minimizes the window ID captured by the daemon at the wheel event boundary, then records its validated ID in a locked, deduplicated stack. It retains a cursor lookup fallback when invoked directly.
*   **`meta-wheel-restore-wayland`**: Validates the newest stacked ID, un-minimizes that specific window, and removes the entry only after restoration succeeds.
*   **`meta-wheel-close-wayland`**: Requests closure of the window ID captured by the daemon at middle-click time, retrying that same target briefly. It retains a cursor lookup fallback when invoked directly; application close confirmation can still apply.
*   **`~/Dev/config/kwin/launch-taskbar-app.sh`**: Parses your KDE task manager configuration and launches a **fresh instance** of the application at the specified position.
*   **`~/Dev/config/firefox/firefox-new-window-fast`**: Opens Google in a Firefox window through the running profile's D-Bus remote endpoint, avoiding secondary Firefox startup and profile-lock validation. It starts Firefox normally when no remote endpoint exists.

## Inputs, State, And Setup

```text
physical keyboard endpoints -> xremap normalized keyboard -> modifier tracking
physical mouse + current modifiers -> conditional grab and event forwarding
  -> Meta wheel: captured window ID -> minimize/restore helpers
  -> Ctrl+Meta+middle: captured window ID -> close helper
  -> Shift wheel: KWin desktop Zoom action
  -> terminal back/forward: virtual Alt+Left/Right -> Fish prevd/nextd
```

The minimize and restore helpers share
`$XDG_RUNTIME_DIR/meta-wheel-min-stack` and its lock. Only validated window
IDs are stored; this is not a persisted cross-login window history. The daemon
publishes modifier state in `$XDG_RUNTIME_DIR/wayland_modifier_state.env` for
consumers such as the CopyQ paste guard. It does not log the text being typed.

The service runs `/usr/bin/python3`, which must be able to import `evdev`.
It also needs the configured `~/.cargo/bin/kdotool`, KDE D-Bus tools, access
to the physical input devices and `/dev/uinput`, and the loaded uinput module.
The by-id selectors and absolute helper paths describe this workstation;
changed event numbers are handled automatically, but different hardware needs
the selectors reviewed.

Install/link the [user units](../systemd/README.md), ensure the
[uinput configuration and permissions](../etc/README.md), then start xremap
before the scroll daemon; its unit expresses that dependency. The packaged
ydotool user service is also used by the complete shortcut/clipboard stack.
The current setup does not require imwheel, xbindkeys, or keyd.

## KWin Monitor Change Recovery

[`etc/udev/kwin-monitor-change-reinit`](../etc/udev/kwin-monitor-change-reinit)
requests compositor reinitialization when the observed display identity
changes, as a recovery measure for monitor/input swaps and associated display
state problems. It does not measure VRAM or establish the cause of a driver or
KWin allocation problem.

The udev rule `etc/udev/rules.d/99-kwin-reinit-on-hotplug.rules` starts the helper for DRM hotplug events. The helper:

1. Waits for the hotplug burst to settle and queries `kscreen-doctor --outputs`.
2. Builds a fingerprint from the connected output connector and KScreen hardware UUID.
3. Compares that fingerprint with `~/.cache/kwin-monitor-reinit/connected-displays`.
4. Does nothing when the connected monitor identity is unchanged. On the first observation, it records the fingerprint without restarting KWin.
5. When the identity changes, requests compositor reinitialization with:

   `qdbus6 org.kde.KWin /Compositor org.kde.kwin.Compositing.reinitialize`

The cached fingerprint survives reboot, so a changed monitor or connector can
be detected in a later session. An unchanged single-monitor wake does not
trigger reinitialization; the helper deliberately avoids acting on every DRM
notification. A stable nonempty sample must be seen twice. A fixed transient
unit and runtime lock coalesce concurrent starts. The rule contains this
workstation's user/runtime paths and must be reviewed before use elsewhere.
Bootstrap currently snapshots this helper/rule from the live system rather
than installing them from the repository.

## PowerDevil Lock Recovery

`systemd/user/kde-refresh-powerdevil-after-lock` is the helper launched by `kde-refresh-powerdevil-after-lock.service`. It watches KDE's `org.freedesktop.ScreenSaver` D-Bus `ActiveChanged` signal so it can repair PowerDevil state after the display locks and wakes.

It records validated brightness changes while unlocked and freezes tracking
around locking. On unlock it reparses PowerDevil's configuration, restarts
`plasma-powerdevil.service`, waits two seconds, and restores the saved
brightness. A ten-second cooldown suppresses repeated refreshes; it is not a
ten-second unlock delay. The saved value is kept in
`$XDG_RUNTIME_DIR/kde-refresh-powerdevil-after-lock.brightness`. This recovery
targets brightness/power-management state, separately from monitor-identity
reinitialization. See [systemd](../systemd/README.md).

## Configured Shortcuts

| Shortcut | Action | Logic |
| :--- | :--- | :--- |
| **Meta + Scroll Down** | Minimize Window | Targets the window under the cursor and coalesces same-direction events within one 200ms wheel burst. |
| **Meta + Scroll Up** | Restore Window | Un-minimizes the last window in our stack. |
| **Ctrl + Meta + Middle Click** | Close Window | Captures the window under the cursor, then retries that same ID briefly until KWin removes it. |
| **Mouse Back/Forward in `xfce4-terminal`** | Directory History | Emits `Alt+Left` / `Alt+Right`, which fish binds to `prevd` / `nextd`. |
| **Mouse DPI button (mouse-originated launcher combination)** | Desktop Depth Preview | The mouse keyboard endpoint's Meta + Grave, Ctrl + Grave, and Ctrl + Meta + Grave combinations invoke KWin's existing `ToggleDesktopDepthPreview` action, the same action as Meta + Z. |
| **Meta + Grave, Ctrl + Grave, or Ctrl + Meta + Grave on the keyboard** | Application Launcher | Opens `~/.local/bin/applicationlauncher` through the environment-scoped xremap launcher wrapper. |
| **Numpad Enter** | Toggle Audio Mute | xremap emits `KEY_MUTE`, handled by KDE's Audio Volume mute shortcut. |
| **Ctrl + Meta + [1-9]** | Launch New App | Handled directly by `xremap-meta-keyboard.service`. Slot 4 uses `firefox-new-window-fast` to open Google in a new Firefox window; the other slots run `launch-taskbar-app.sh N` to open a fresh instance of the Nth pinned app. |
| **Ctrl + [1-9]** | Launch New App | Runs the generic taskbar helper for the selected slot, including slot 4. |
| **Shift + Scroll** | Desktop Zoom | Triggers KWin Desktop Zoom via DBus; zero throttle (smooth). |
| **Meta + Ctrl + Scroll** | No Action | Deliberately ignored so Ctrl-modified scrolling cannot minimize, restore, or zoom through the Meta wheel path. |

## Management

The system is managed as a standard **systemd user service**.

*   **Restart Service**: `systemctl --user restart wayland-scroll-daemon.service`
*   **Restore Full Shortcut Stack**: If shortcut handling stops working after stopping services or probing input devices, restart the whole user-service chain with `systemctl --user restart xremap-meta-keyboard.service wayland-scroll-daemon.service ydotool.service`
*   **Check Status**: `systemctl --user status wayland-scroll-daemon.service`
*   **View Logs**: `journalctl --user -u wayland-scroll-daemon.service -f`
*   **Reload xremap Keyboard Normalizer Config**: Edits to `xremap/meta-keyboard.yml` reload automatically through `--watch=config,device`; no service or compositor restart is needed. The mouse-only override precedes the shared map and does not remap Meta itself, wheel events, or other mouse buttons.
*   **Boot Ordering**: `wayland-scroll-daemon.service` has `Requires=` and `After=` on `xremap-meta-keyboard.service`, so the scroll daemon waits for the normalized keyboard before selecting devices. Both units disable systemd's start-rate limit and continue retrying when the configured keyboard or mouse is absent during boot.
*   **Process Ownership**: `xremap-meta-keyboard.service` uses `KillMode=control-group`, while its launch mappings call `xremap/xremap-launch-scoped`. The wrapper places each newly launched GUI application in a transient user service, preventing future application windows from becoming xremap service children. Those transient services use `ExitType=cgroup`, so a launcher may exit after backgrounding the GUI without systemd terminating that child. Windows launched by an older service instance remain in that old cgroup until closed or the session is restarted, so apply the unit change at a planned restart rather than during active work.

## File Locations
*   **Wayland Scripts**: `~/Dev/config/wayland/`
*   **Taskbar Launcher**: `~/Dev/config/kwin/launch-taskbar-app.sh`.
*   **Browser Launchers**: Chrome's helpers live in `~/Dev/config/chrome/`; Firefox's new-window helper is `~/Dev/config/firefox/firefox-new-window-fast`.
*   **Service File**: `~/Dev/config/systemd/user/wayland-scroll-daemon.service`, installed to `~/.config/systemd/user/wayland-scroll-daemon.service`.
*   **xremap Keyboard Normalizer Config**: `~/Dev/config/xremap/meta-keyboard.yml`
*   **xremap Shortcut Regression Tests**: `~/Dev/config/xremap/test_meta_keyboard.py`. From the repository root, run `UV_CACHE_DIR=/data/.cache/uv uv run --no-project --python /usr/bin/python3 python xremap/test_meta_keyboard.py` (uses the system PyYAML package). Checks device scope, rule precedence, exact combinations, and unchanged shared shortcuts without reading input devices or invoking actions.
*   **xremap Keyboard Normalizer Service**: `~/Dev/config/systemd/user/xremap-meta-keyboard.service`, installed to `~/.config/systemd/user/xremap-meta-keyboard.service`.
*   **xremap Launcher Wrapper**: `~/Dev/config/xremap/xremap-launch-scoped`, which starts GUI launch actions in transient `systemd --user` services.
