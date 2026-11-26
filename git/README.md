# Git

User identity, default branch naming, and GitHub CLI credential integration.

```text
git/
|-- gitconfig
`-- README.md
```

`gitconfig` sets the user to `Terrydaktal <9lewis9@gmail.com>` and new
repositories' initial branch to `main`. For `https://github.com` and
`https://gist.github.com`, it clears inherited credential helpers and uses
`/usr/bin/gh auth git-credential`.

```text
Git HTTPS credential request -> gh auth git-credential -> gh account/keyring
```

`bootstrap.sh` migrates/links `~/.gitconfig` to this file. The GitHub CLI must
be installed and authenticated separately on the destination machine. There
is no OAuth token, PAT, SSH private key, or keyring in this folder, and the
configuration does not select a repository's remote URL.
