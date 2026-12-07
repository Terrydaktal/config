# CopyQ

CopyQ preferences, clipboard-persistence overrides, Wayland paste support,
and KWin window-toggle helpers.

```text
CopyQ/
|-- copyq.conf
|-- copyq-commands.ini
|-- copyq_script_override.js
|-- copyq-wayland-paste.sh
|-- copyq-toggle-window
|-- ensure-copyq-window-toggle
|-- test_wayland_paste.sh
|-- test_wayland_image.sh
|-- test_script_override.js
|-- test-tools/                 Mock tools and focus/image test cases
|-- build-support/              Standalone helper version reporting
`-- README.md
```

## Files

- `copyq.conf`: main CopyQ preferences, symlinked from `~/.config/copyq/copyq.conf`.
- `copyq-commands.ini`: CopyQ command list, including the Enter/paste override, symlinked from `~/.config/copyq/copyq-commands.ini`.
- `copyq-wayland-paste.sh`: helper used by the command override to paste with `ydotool`.
- `copyq_script_override.js`: source for the JavaScript override embedded in `copyq-commands.ini`.
- `copyq-toggle-window`: shows, focuses or minimizes CopyQ through KWin; called by `applications/net.local.copyq.desktop`.
- `ensure-copyq-window-toggle`: loads the CopyQ KWin script when needed; called by `systemd/user/copyq-window-toggle-loader.service`.
- `test_wayland_paste.sh` and `test-tools/`: regression test and mock input recorder; never send real keyboard events.
- `test_wayland_image.sh`: verifies selected-image readiness, transfer failures, fingerprints and modifiers using a mock clipboard reader.
- `test_script_override.js`: checks that the override fingerprints the activation payload rather than reading a changing clipboard, and that its embedded copy matches the source.
- `test-tools/paste-focus-cases.json` and `test-tools/paste-image-cases.json`: behavior inventories and expected results for target-focus and clipboard-image conditions.

## Paste Flow

Single-clicking an item or pressing Enter on a selected CopyQ item calls the `global.paste()` override in `copyq-commands.ini`. The patched native main-window and tray activation paths pass the original exported item as the script's `data()` context. For PNG, JPEG, WebP, BMP and GIF payloads, the override supplies the helper with the image MIME type and SHA256 fingerprint through `COPYQ_PASTE_MIME` and `COPYQ_PASTE_SHA256`. It does not infer the selected image from whichever item or clipboard content happens to be current later. The override hides CopyQ, then runs `copyq-wayland-paste.sh` with `YDOTOOL_SOCKET` set to the user runtime socket.

The helper uses `flock` so repeated activations do not overlap. It ensures `ydotoold` is reachable, starting either `ydotool.service` or `ydotoold.service` if needed, then checks for held modifiers before releasing potentially stuck virtual keys. Instead of assuming a 30 ms sleep is long enough to restore focus, it asks KWin through `kdotool` until a non-CopyQ application is active. Empty focus and the Plasma desktop are not accepted as paste targets. Focus queries have a 200 ms timeout and the readiness loop has a two-second deadline for ordinary pastes or five seconds for image pastes. Image pastes additionally read the requested MIME data with `wl-paste` (one-second transfer timeout) and require its SHA256 to match the selected payload. Empty offers, failed transfers and different images are retried without sending Ctrl+V. Failure cancels with exit code 6 for missing target focus or 7 for an unverified image. The helper checks the [Wayland daemon's modifier state](../wayland/README.md) again after the wait and cancels with exit code 5 if a modifier is held at either check.

Once target focus and, where supplied, the selected-image fingerprint are confirmed, the helper sends exactly one `Ctrl+V`. This matches an ordinary clipboard paste, including XFCE Terminal's image-only fallback for Codex. `Shift+Insert` can select PRIMARY instead, so it is not used. The helper hashes image bytes without saving their contents to files or logs. The guard does not identify a particular text field, prevent another application from replacing the clipboard after the check, or prove that the receiving application accepted the paste. A manual `paste()` call without image data in its script context retains the focus-only behavior.

This Wayland override bypasses CopyQ's native `window_paste_with_ctrl_v_regex` setting. The helper is executed on each paste, so editing it takes effect without restarting CopyQ. Native activation-context changes require rebuilding/restarting CopyQ, and the embedded command-list override must be reloaded when changed. Run `bash CopyQ/test_wayland_paste.sh`, `bash CopyQ/test_wayland_image.sh` and `node CopyQ/test_script_override.js` from the config repository root. These tests use mock clipboard, focus and input tools; they do not send real keystrokes or replace end-to-end verification with the actual fork, compositor and receiving application.

## Preferences And Window Toggle

`copyq.conf` monitors the clipboard but not mouse selections, allows up to
100,000 items, activates/pastes an item on single click, closes on loss of
focus, and enables image, text, notes, pinned, tagged, encrypted, and sync item
handlers. It contains UI/shortcut preferences, not the clipboard-history data.

```text
Ctrl+Shift+Up / Ctrl+Shift+Meta+Up -> xremap F24
  -> KWin CopyQ toggle script -> show/focus/minimize existing CopyQ window
  -> no window: copyq-show-window.service -> ~/.local/bin/copyq show
desktop launcher -> copyq-toggle-window -> kdotool show/focus/minimize
  -> no window: copyq --start-server show
Enter/single-click item -> embedded paste override -> Wayland paste helper -> Ctrl+V
```

The KWin script is in
[`../kde/kwin/scripts/copyq-window-toggle`](../kde/kwin/scripts/copyq-window-toggle/).
`ensure-copyq-window-toggle` runs in the user loader service. It waits for
KWin and loads/starts the tracked script if it is not already loaded. The
desktop wrapper uses `kdotool` directly, not the F24 script. The entry is
tracked in [`../applications`](../applications/README.md); the custom CopyQ
binary used at login is selected by [`../autostart`](../autostart/README.md).

## Installation

Keep `copyq.conf` and `copyq-commands.ini` linked at the paths in the file list,
with CopyQ closed while replacing its preferences. The JavaScript source and
the command-list's embedded override must agree; CopyQ runs the embedded copy,
not `copyq_script_override.js` directly.

Bootstrap links/enables the loader service and links the on-demand show
service and the autostart entry. The loader uses the KWin script straight from
the checkout, so no separate KWin script package is required for this path.
The custom CopyQ executable, the two CopyQ preference links, and the CopyQ
desktop entry are separate setup. See [systemd](../systemd/README.md) for the
unit paths and [xremap](../xremap/README.md) for keyboard translation.

## Clipboard Persistence

The script override makes CopyQ the Wayland clipboard provider after every valid external copy. It preserves all captured non-internal MIME formats, including images, so clipboard contents remain pasteable after the source application exits.

This persistence handling applies only to explicit clipboard copies. Mouse selections use CopyQ's original callback, so highlighting text in an X11 application such as Mousepad cannot replace the copied clipboard contents, even briefly.

Temporary dictation offers carry `application/x-assistant-dictation-transient`.
CopyQ skips history recording, automatic commands, and clipboard republication
for those offers. The two dictation launchers are documented in
[Desktop Application Entries](../applications/README.md).

If another application publishes a genuinely zero-byte clipboard offer, the override republishes the latest stored CopyQ item. A queued empty notification is ignored if the current clipboard already carries CopyQ's ownership marker, so an old notification cannot replace a newer owned offer during paste. This also means that applications cannot intentionally clear the clipboard to remove sensitive data; copy different content or clear CopyQ history before clearing the clipboard when that behavior is required.

## Requirements

- `ydotool`, `kdotool`, `wl-paste`, `sha256sum`, `timeout` and `flock` installed; `jq`, `rg`, `base64` and Node.js are also required for the mock regression tests.
- The helper resolves `kdotool` from PATH or `~/.cargo/bin/kdotool`, since Plasma autostart does not necessarily inherit the interactive shell's Cargo PATH. The mock tests cover this desktop-service environment as well as a genuinely missing tool.
- A working user service named `ydotool.service` or `ydotoold.service`.
- The user must have permission to use uinput/input devices.

## Troubleshooting

- `copyq-wayland-paste failed`: check that `ydotoold` is running and that `$XDG_RUNTIME_DIR/.ydotool_socket` accepts connections.
- Stale socket after killing services: restart the ydotool user service.
- `target focus was not confirmed`: KWin did not report a usable non-CopyQ target before the deadline, or `kdotool` was unavailable or unresponsive. No Ctrl+V was sent; check `kdotool getactivewindow getwindowclassname` rather than increasing an arbitrary sleep.
- `selected image was not readable on the clipboard`: the requested image bytes were empty, unavailable or different from the activated item until the deadline. No Ctrl+V was sent. Confirm that the current CopyQ build passes item data to the paste override and that `wl-paste` is installed.
- For `copyq-wayland-paste.sh --version`, generate the local version stamp using the [script versioning instructions](../build-support/README.md).
