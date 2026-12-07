# KWin Taskbar Launch Helper

Shared helper for launching a pinned Plasma taskbar application, preferring
its new-window action. KWin preferences and plugin sources live in
[`../kde`](../kde/README.md), not in this helper folder.

```text
kwin/
|-- launch-taskbar-app.sh
`-- README.md
```

## Inputs And Outputs

`launch-taskbar-app.sh N` takes a one-based taskbar slot, normally 1-9. It
reads the first `launchers=` list in
`~/.config/plasma-org.kde.plasma.desktop-appletsrc`, resolves the desktop entry
from the user/system application directories, and prefers its `new-window`
desktop action over the main `Exec` command. Preferred browser/file-manager
entries are resolved using the configured default handler.

Desktop field codes are removed before launching. The helper logs the selected
slot, desktop entry and resolved command (or an unresolved desktop ID) to
`$XDG_RUNTIME_DIR/launch-taskbar-app.log`, or `/tmp/launch-taskbar-app.log`
when no runtime directory is set. The background command's output is discarded.
Desktop entries are trusted command inputs; this is not a launcher for untrusted
`.desktop` files. Whether an application actually creates a new window depends
on its launch command and single-instance behavior.

```text
Ctrl+1-9 or Ctrl+Meta+1-3,5-9 -> xremap scoped launcher
  -> launch-taskbar-app.sh N -> pinned entry -> new-window Exec or main Exec
Ctrl+Meta+4 -> Firefox's dedicated new-window helper instead
```

The helper does not focus/cycle existing windows and does not require a
`launch-taskbar-app@.service` template. It is called directly by
[xremap](../xremap/README.md). Chrome's ordinary Meta+5 activation/cycling is
handled separately by [Chrome's helper](../chrome/README.md).

No installation or service is defined in this directory. The xremap YAML
references the repository script directly; taskbar order remains in Plasma's
config, not in applicationlauncher's independent pins.
