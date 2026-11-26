# Applicationlauncher

Saved preferences for the separately built applicationlauncher. This folder
contains user data, not its source, executable, daemon, or Firefox audio bridge.

```text
applicationlauncher/
|-- settings.txt       Key/value UI and behavior preferences
|-- pinned_apps.txt    Ordered desktop-entry paths
|-- window_size.txt    Saved width and height
`-- README.md
```

## State And Behavior

`settings.txt` enables icon mode, system-settings modules, run-in-terminal and
cd-in-terminal actions, last-activation display, and automatic Enter on
attention. Paths and icon labels are hidden; the I-beam is not disabled.
Application/window scroll sensitivity is 2.50 and UI scale is 1.00.

Window rows use 28-pixel icons, 17-pixel row height, 19-pixel line height,
15.3-point titles, 12.2-point path text, and zero padding/text spacing.
Application tiles use 41-pixel icons in 48-pixel tiles, 15-pixel horizontal
padding, zero vertical padding, and a stored label size of 10.5.

`pinned_apps.txt` supplies the ordered pinned applications as absolute
`.desktop` paths. Their packages/desktop files must exist on the destination
machine. `window_size.txt` stores width 1022 and height 776 on separate lines.
These pins are distinct from Plasma's taskbar launcher list.

## Installation And Shortcut Flow

`bootstrap.sh` links each file to the same name under
`~/.config/applicationlauncher/`. Its migration helper can import differing
existing active files into the repository before linking; review local state
before using the full bootstrap as a restore operation.

```text
physical keyboard Meta+Grave / Ctrl+Grave / Ctrl+Meta+Grave
  -> xremap scoped launcher -> ~/.local/bin/applicationlauncher
applicationlauncher -> reads/writes ~/.config/applicationlauncher/*
```

The executable and any services must be installed from the applicationlauncher
project. The equivalent mouse-originated combinations deliberately trigger
KWin Desktop Depth Preview instead; see [xremap](../xremap/README.md).
The optional [Firefox audio bridge](../firefox/README.md) is installed by
applicationlauncher and loaded through Firefox's shared AutoConfig.

The KWin branding rule assigns the `applicationlauncher` desktop identity to
the main window and its generated info windows. See [KWin rules](../kde/kwinrulesrc).
