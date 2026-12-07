# Legacy Tmux Configuration

Archived configuration that leaves normal mouse selection/history handling to
Xfce Terminal instead of tmux's mouse copy mode.

```text
legacy/tmux/
|-- tmux.conf
`-- README.md
```

`tmux.conf` disables the status bar, mouse handling, title rewriting, and tmux's
terminal clipboard integration (`set-clipboard off`); explicit keyboard copy
mode uses `wl-copy --type text/plain`. It retains one million history lines,
enables truecolor, and overrides alternate-screen capabilities. It sources
modified-Enter support from the local terminal source tree and a Whonix resize
file under `~/tasks/opsec/vm/whonix/`; neither is provided by this directory.

This file is not sourced by the active [tmux configuration](../../tmux/README.md).
The current linker recognizes an existing `~/.tmux.conf` symlink to this file
as a repository-owned link that may be replaced by the active config. Keeping
the archive does not create another running tmux instance.
