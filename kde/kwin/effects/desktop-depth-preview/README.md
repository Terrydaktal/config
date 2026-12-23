# Desktop Depth Preview

Native KWin effect for inspecting overlapping windows by depth plane and
activating a chosen window. It renders a preview rather than changing the
desktop's actual window stacking order while browsing.

```text
desktop-depth-preview/
|-- CMakeLists.txt
|-- build.sh
|-- desktopdepthpreview.cpp
|-- desktopdepthpreview.h
|-- depthplanes.h
|-- main.cpp
|-- metadata.json
|-- tests/depthplanes_test.cpp
`-- README.md
```

## Operation

Meta+Z toggles `ToggleDesktopDepthPreview`. Mouse-originated launcher key
combinations can call the same action through [xremap](../../../../xremap/README.md).
The effect snapshots candidate windows in stacking order and assigns depth
planes from their overlapping frame geometry. Minimized windows are made
visible for painting without unminimizing all of them.

Wheel scrolling, Up/Down, and PageUp/PageDown change depth. Left-click or Enter
selects the window under the cursor, exits the preview, and unminimizes/activates
that window. Escape, right/middle click, or Meta+Z cancels. It also exits on a
window opening/closing, desktop/activity change, screen locking, or its
60-second failsafe timeout. Exiting releases its keyboard/pointer capture and
temporary minimized-window visibility references.

## Source And Build

`desktopdepthpreview.cpp/.h` implement painting and input handling;
`depthplanes.h` implements plane assignment and geometry logic;
`tests/depthplanes_test.cpp` checks that logic. `main.cpp` and `metadata.json`
provide the KWin plugin entry point/metadata.

Run from the config repository root:

```sh
bash kde/kwin/effects/desktop-depth-preview/build.sh
```

The script requires CMake, Ninja, a C++20 compiler, Qt 6.10+, ECM/KF6 6.26+,
and KWin 6.8+ development libraries. It uses a KWin-versioned build
directory under `$XDG_CACHE_HOME/desktop-depth-preview` (normally `~/.cache`),
builds the effect, runs CTest, and prints the built `.so` path. It does not
install the plugin or reload KWin.

Plugin installation is separate and must match the running KWin ABI.
`kde/kwinrc` enables the plugin. The optional `bootstrap.sh --with-depth-preview`
stage builds, tests and installs it without restarting KWin.
Avoid restarting the compositor as an incidental way to apply documentation
or preference edits; it is a separate session-sensitive operation.
