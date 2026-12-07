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
uses the hard-coded `/home/lewis/.local/bin/trash`. The trailing space in the
`sudo` alias allows Bash alias expansion of the following command word. These
are Bash rules, not Fish's wrappers. The file prepends `~/.local/bin` to
`PATH`, sources `~/.cargo/env` unconditionally, and then prepends the
installer-added `/home/lewis/.local/bin` path. Review the hard-coded paths
before using the file under a different account.

Optional `~/.bash_aliases` and system Bash-completion files are read when
present. When `dircolors` is available, Bash reads `~/.dircolors` if readable
and falls back to default colors otherwise. Those files, Cargo's environment
file, and shell history are not stored here.

## Installation

The intended target is `~/.bashrc`, symlinked to this file after preserving any
existing configuration. `bootstrap.sh` does not currently create the link.
The file runs during interactive Bash startup; it does not install its local
helper programs or change the login shell.
