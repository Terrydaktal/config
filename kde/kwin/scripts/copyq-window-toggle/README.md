# CopyQ Window Toggle

KWin script for showing, focusing, or minimizing the existing CopyQ window.

```text
copyq-window-toggle/
|-- metadata.json
|-- contents/code/main.js
`-- README.md
```

`metadata.json` identifies the plugin. `main.js` registers the
`copyq-window-toggle` shortcut (F24), searches KWin's window list, minimizes
CopyQ when it is already active, or unminimizes/focuses it otherwise. With no
CopyQ window it requests the user `copyq-show-window.service`, which runs
`~/.local/bin/copyq show`.

```text
xremap -> F24 -> KWin script -> existing window toggle
                            -> no window: systemd user show service
```

`CopyQ/ensure-copyq-window-toggle` waits for KWin and checks whether the
script is already loaded. If needed, it passes this checkout's
`contents/code/main.js` to KWin through D-Bus, starts scripting, and verifies
that the script remains loaded. Bootstrap links and enables the
[loader unit](../../../../systemd/README.md) and links the on-demand show unit.
No separate plugin-package install is required for the loader path.
Full clipboard/paste behavior is documented in
[CopyQ](../../../../CopyQ/README.md).
