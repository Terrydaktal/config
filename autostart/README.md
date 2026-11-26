# Desktop Autostart

Login-time desktop entries, separate from the user service units in
[`../systemd/user`](../systemd/README.md).

```text
autostart/
|-- com.github.hluk.copyq.desktop
|-- import-environment.desktop
`-- README.md
```

`com.github.hluk.copyq.desktop` launches the custom CopyQ build at
`~/repos/CopyQ/build/copyq`, with an icon from the same source tree. The build
must already exist. This entry is not a package installation or the
[CopyQ window-toggle desktop launcher](../applications/README.md).

`import-environment.desktop` runs only in KDE and executes
`dbus-update-activation-environment --systemd DISPLAY WAYLAND_DISPLAY XDG_CURRENT_DESKTOP`.
It imports those session values into D-Bus/systemd activation environments; it
does not import every session variable or launch a terminal.

`bootstrap.sh` migrates/links both files to `~/.config/autostart/`. The desktop
reads them during login; editing them does not itself start a process or
retroactively change an already running service's environment.
