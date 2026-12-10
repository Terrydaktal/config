# Undo Last Window Resize

After releasing the resize button, hold the **mouse Meta button** and press
**Escape on the keyboard**. [xremap](../../../../xremap/README.md) invokes
the action directly; keyboard Meta+Escape retains KDE's System Monitor binding.
To assign a separate keyboard shortcut, search for **Undo Last Window Resize**
under **KWin** in **System Settings > Keyboard > Shortcuts**.

After manually resizing a floating window (for example with Meta+right drag),
invoke the action on that window to restore its previous position and size.
Each window keeps up to five pre-resize rectangles. Repeat the shortcut to
step backwards. Moves alone and cancelled resizes do not add entries.
Fullscreen, maximized and tiled windows are excluded, and rectangles no longer
on any monitor are skipped. History is in memory and ends when the window
closes or the script unloads.

```text
undo-window-resize/
|-- metadata.json          KWin package identity and entry point
|-- contents/code/main.js  Tracks resize gestures and registers the action
|-- tests/undo.test.cjs    Run with node --test tests/undo.test.cjs from here
`-- README.md
```

Bootstrap links the package under `$XDG_DATA_HOME/kwin/scripts` (default:
`~/.local/share/kwin/scripts`); the tracked `kwinrc` enables it at login.
Only the mouse-specific shortcut requires xremap.
