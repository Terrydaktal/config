# Nano

Main-menu key overrides for nano.

```text
nano/
|-- .nanorc
`-- README.md
```

| Key | Nano action |
| --- | --- |
| Ctrl+S | `savefile` |
| Ctrl+O | `writeout` |
| Ctrl+Z / Ctrl+U | `undo` |
| Ctrl+W / Ctrl+H | `chopwordleft` |

The intended target is a symlink at `~/.nanorc`. `bootstrap.sh` does not
currently install it. Nano reads these bindings at startup; they do not
configure the terminal or the global keyboard remapper.

The [xremap configuration](../xremap/README.md) blocks physical Ctrl+W before
applications receive it, so that binding only applies if the input reaches
nano by another route. Terminal key encoding also determines whether a key
produces Ctrl+H. The [Fish nano wrapper](../fish/README.md) adds a file picker
when nano is invoked without arguments; the picker is not part of `.nanorc`.
