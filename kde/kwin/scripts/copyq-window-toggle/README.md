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

The script must be installed as a KWin script before the loader helper can
load it. `CopyQ/ensure-copyq-window-toggle` waits for KWin and loads/starts
the installed script through D-Bus; its service definition is in
[`systemd/user`](../../../../systemd/README.md).
Bootstrap links the loader unit but does not install this plugin package.
Full clipboard/paste behavior is documented in
[CopyQ](../../../../CopyQ/README.md).
