# KDE Plasma And KWin Preferences

Desktop settings, global shortcuts, file associations, and local KWin plugins.
These files include saved workstation geometry, device IDs, and panel state;
they are not a hardware-independent desktop theme.

```text
kde/
|-- kdeglobals                         Theme, desktop defaults, and shared settings
|-- kglobalshortcutsrc                  KDE/application shortcuts
|-- kwinrc                             Window manager and effect preferences
|-- kwinrulesrc                        Window-specific rules
|-- kcminputrc                         Pointer settings
|-- kxkbrc                             Keyboard layout
|-- plasma-localerc                    Locale
|-- plasma-org.kde.plasma.desktop-appletsrc
|-- plasmashellrc                      Panel/screen state
|-- powerdevilrc
|-- powermanagementprofilesrc
|-- baloofilerc
|-- mimeapps.list
|-- kwin/effects/desktop-depth-preview/ Native effect source and tests
|-- kwin/scripts/copyq-window-toggle/   KWin script and metadata
|-- kwin/scripts/undo-window-resize/    Per-window manual resize undo
`-- README.md
```

## Preferences

- `kdeglobals` selects Breeze Dark and records shared application defaults,
  including Chrome and Xfce Terminal.
- `kwinrc` configures one virtual desktop, monitor-specific tiling data,
  focus policy, and enabled effects. Wobbly Windows, Magic Lamp, Zoom, Desktop
  Depth Preview, and the CopyQ script are enabled; Squash and the terminal
  scaling effect are disabled.
- Meta+left drag moves a window, Meta+right drag resizes it, and Meta+middle
  click and KWin's own Meta+wheel action are set to `Nothing`. The separate
  Wayland daemon owns modifier-wheel window actions.
- `kwinrulesrc` contains application-specific rules; `kcminputrc` stores
  physical/virtual pointer settings. `kxkbrc` selects a British PC105 layout
  and `plasma-localerc` sets `en_GB.UTF-8`.
- The Plasma files contain panels, pinned taskbar launchers, widgets, and
  saved screen geometry. PowerDevil's AC settings dim after 600 seconds,
  switch the display off after 900 seconds, and disable automatic suspend.
- Baloo indexing is disabled in `baloofilerc`.

## Shortcuts And File Associations

`kglobalshortcutsrc` stores KDE's global shortcuts. It includes Meta+Z for
Desktop Depth Preview, F24 for the CopyQ toggle, volume mute, and application
shortcuts. Meta+1–9 activates individual taskbar entries; Ctrl+Meta+Page Up
or Page Down activates the previous or next taskbar entry. Adding Shift moves
the active entry backward or forward instead. Enabled-key and default-key
fields are separate: Klipper's automatic action popup still lists a default,
but has no active binding.

[xremap](../xremap/README.md) performs direct launches, key suppression, and
key translations before KDE receives the normalized keyboard stream. The
[Wayland daemon](../wayland/README.md) owns mouse minimize/restore/close and
terminal navigation. Changing this KDE file does not reconfigure those layers.

`mimeapps.list` records default applications and associations. Directories use
PCManFM; text, zero-size, and generic octet-stream files use Mousepad; web
links use Chrome; image associations include Iris. The referenced applications
and custom scheme desktop entries must be installed separately.

## Installation

`bootstrap.sh` migrates/links the top-level config files to their same-named
locations under `~/.config/`. A differing regular live file is imported into
the repository before it is replaced by a link. Review existing state first.
Plasma and KWin also write these files while running, so a link is not a
read-only deployment or an immediate live reload.

The KWin plugin sources are separate from those links. Enabling a plugin in
`kwinrc` does not build or install it. The native
[Desktop Depth Preview](kwin/effects/desktop-depth-preview/README.md) effect
is built and installed separately; the user loader service can load
[the CopyQ script](kwin/scripts/copyq-window-toggle/README.md) directly from
the checkout. The applicationlauncher and dictation plugins referenced in
`kwinrc` belong to their own projects and are not implemented here.

Bootstrap links [Undo Last Window Resize](kwin/scripts/undo-window-resize/README.md)
into the per-user KWin scripts directory. Mouse Meta + keyboard Escape invokes
it via xremap; the KWin action has no separate keyboard binding by default.

Numbered app launching is documented in [kwin](../kwin/README.md).
Monitor-change and lock/brightness recovery are documented in
[Wayland](../wayland/README.md) and [systemd](../systemd/README.md).
