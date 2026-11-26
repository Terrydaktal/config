# Desktop Application Entries

Desktop launchers and overrides, not application binaries or source code.

```text
applications/
|-- net.local.copyq.desktop
|-- net.local.linux-dictation-rambler.desktop
|-- net.local.linux-dictation-whisper.desktop
|-- org.xfce.mousepad.desktop
`-- README.md
```

| Entry | Input/action | Consumer |
| --- | --- | --- |
| `net.local.copyq.desktop` | Runs `CopyQ/copyq-toggle-window` | Hidden KGlobalAccel launcher for the CopyQ window toggle. |
| `net.local.linux-dictation-rambler.desktop` | Runs `~/Dev/linux-dictation/rambler/toggle.sh` | Numpad minus toggles Rambler. |
| `net.local.linux-dictation-whisper.desktop` | Runs `~/Dev/linux-dictation/whisper/toggle.sh` | Numpad plus toggles Whisper. |
| `org.xfce.mousepad.desktop` | Opens supplied URLs/files with `env GDK_BACKEND=x11 mousepad %U` | User override for Mousepad, including its preferences action and MIME declarations. |

## Installation And Associations

Their user installation location is `~/.local/share/applications/`.
`bootstrap.sh` links the Mousepad entry only; CopyQ and dictation entry
installation is separate. These entries reference programs/scripts that must
already exist. The absolute workstation paths need review on another machine.

Desktop entries advertise launch actions and supported MIME types; the default
handler selections live in [KDE's mimeapps.list](../kde/README.md). Login
startup entries are in [autostart](../autostart/README.md), not here.
See [CopyQ](../CopyQ/README.md) and [Mousepad](../mousepad/README.md) for their
complete configuration flows.
