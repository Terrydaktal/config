# Keyd

This directory contains no active keyd configuration or service definition.

```text
keyd/
`-- README.md
```

The current repository implements keypad Enter to mute and Ctrl+W suppression
in [xremap](../xremap/README.md). Modifier-wheel and mouse window actions belong
to the [Wayland daemon](../wayland/README.md). `bootstrap.sh` does not provision
keyd; the presence of this folder does not mean a keyd daemon is needed or running.
