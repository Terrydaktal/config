# Legacy Configurations

Archived alternatives, not automatically enabled parts of the current desktop.

```text
legacy/
|-- tmux/
|   |-- tmux.conf
|   `-- README.md
|-- xbindkeys/
|   |-- .xbindkeysrc
|   |-- meta-wheel-minimize
|   |-- meta-wheel-restore
|   `-- README.md
`-- README.md
```

[tmux](tmux/README.md) preserves the older terminal-owned selection setup.
[xbindkeys](xbindkeys/README.md) preserves X11 shortcut bindings and helpers,
including old path/dependency assumptions. Neither folder should be sourced
alongside its current replacement without reviewing those differences.

Current alternatives are [tmux](../tmux/README.md),
[xremap](../xremap/README.md), and [Wayland helpers](../wayland/README.md).
`bootstrap.sh` does not start xbindkeys or install the legacy tmux config.
