# Codex CLI Configuration

Checked-in Codex CLI preferences. Authentication and conversations belong in
the user's Codex data directory, not in this repository.

```text
codex/
|-- config.toml
`-- README.md
```

## Settings

`config.toml` specifies the configured model/reasoning settings, pragmatic
personality, live web search, on-request approvals, and workspace-write
sandbox defaults. Workspace writes allow network access and additional roots
at `/data`, `~/.local/share/uv`, and `/trash`. It also records history and TUI
preferences, including title components and explicit rather than selection
copying, plus the GitHub plugin setting.

The file may also contain CLI-generated project trust, notices, and interface
state. Review changes before sharing it; a symlink means application writes
can change the repository file. The configured model string is a local
preference, not a guarantee of availability on another account or machine.

## Installation And Overrides

`bootstrap.sh` migrates/links `~/.codex/config.toml` to this file and sets its
mode to 0600. Only `--capture` imports a differing regular config file.
Review its contents before committing. Bootstrap does not copy authentication,
session files, history, or other private runtime data into this folder.

The [Fish alias](../fish/README.md) invokes Codex with
`--dangerously-bypass-approvals-and-sandbox`; that command-line override
deliberately bypasses the approval and sandbox defaults described above.
