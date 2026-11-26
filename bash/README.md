# Bash

Interactive Bash startup configuration. It is separate from the primary
[Fish configuration](../fish/README.md).

```text
bash/
|-- .bashrc
`-- README.md
```

## Configuration

`.bashrc` returns immediately for noninteractive shells. It enables appended
history, duplicate/leading-space history filtering, 1,000 in-memory entries,
2,000 saved entries, and terminal-size checking. It configures the prompt and
window title, optional lesspipe and completion support, colored listing/grep
aliases, and an `alert` notification alias.

`ll`, `la`, and `l` expand to `ls -alF`, `ls -A`, and `ls -CF`. The `rm` alias
uses `~/.local/bin/trash`. The trailing space in the `sudo` alias allows Bash
alias expansion of the following command word. These are Bash rules, not
Fish's wrappers. Local-bin paths are added and `~/.cargo/env` is sourced.

Optional `~/.bash_aliases` and system Bash-completion files are read when
present. Those files, Cargo's environment file, and shell history are not
stored here.

## Installation

The intended target is `~/.bashrc`, symlinked to this file after preserving any
existing configuration. `bootstrap.sh` does not currently create the link.
The file runs during interactive Bash startup; it does not install its local
helper programs or change the login shell.
