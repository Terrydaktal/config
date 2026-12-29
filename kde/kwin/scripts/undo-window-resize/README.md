# Undo and Redo Window Placement

After finishing a move or resize, hold the **mouse Meta button** and press
**Escape on the keyboard** to undo. Hold **mouse Meta + Alt + Escape** to redo.
[xremap](../../../../xremap/README.md) invokes the actions directly; keyboard
Meta+Escape retains KDE's System Monitor binding. The original KWin names
**Undo Last Window Resize** and **Redo Last Window Resize** are still available
under **KWin** in **System Settings > Keyboard > Shortcuts**.

Each floating window has one history for its last five manual moves and
resizes. A drag counts once, regardless of how many intermediate positions
it passes through. Undo and redo restore position and size together. A new
completed move or resize clears redo for that window. Cancelled drags,
clicks without movement and programmatic placement do not add steps.
Fullscreen, maximized and tiled windows are excluded, and rectangles no longer
on any monitor are skipped. History is in memory and ends when the window
closes or the script unloads. During Update in Place, Application Launcher
copies both undo and redo to the verified replacement terminal window.

```text
undo-window-resize/
|-- metadata.json          KWin package identity and entry point
|-- contents/code/main.js  Tracks moves and resizes, undo, redo and handoff
|-- tests/undo.test.cjs    Run with node --test tests/undo.test.cjs from here
`-- README.md
```

Bootstrap links the package under `$XDG_DATA_HOME/kwin/scripts` (default:
`~/.local/share/kwin/scripts`); the tracked `kwinrc` enables it at login.
Only the mouse-specific shortcut requires xremap.
