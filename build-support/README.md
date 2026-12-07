# Script Versioning

The Chrome launcher, CopyQ Wayland paste helper, and PowerDevil lock helper
support `--version` and `-V` as standalone arguments.

```text
APP-VERSION
build-support/
|-- app_version.py
|-- script_version.py
|-- script_runtime.py
`-- README.md
CopyQ/build-support/script_runtime.py
chrome/build-support/script_runtime.py
systemd/user/build-support/script_runtime.py
```

## Stamp And Verify

Run from the repository root with Python 3 and the complete Git history.
Generate each stamp after the corresponding script is in its intended state.

```sh
for entry in chrome/google-chrome-fast CopyQ/copyq-wayland-paste.sh \
    systemd/user/kde-refresh-powerdevil-after-lock; do
    python3 -B build-support/script_version.py --root . --entry "$entry" || exit
    "$entry" --version || exit
done
```

The stamper takes a repository root and a script path. It uses `APP-VERSION`,
the commit count at `HEAD`, and a local per-script build counter to produce
`0.<history-generation>.<commit-count>-<build>`. It writes a JSON stamp beside
the script with the declared version, source commit, and script hash. Stamping
again for the same commit and script reserves a new build number.

The runtime reader follows an installed script symlink to locate the stamp,
checks its contents against the script hash and any recorded input paths, and
prints the product and version without starting the application or allocating
a build number. Regenerate the stamp after an edit to the script or a recorded
input, or when preparing a fresh checkout for version queries. Generated
`*.program-metadata.json` files and `.app-version/` counters are ignored by Git.

## Tools

| File | Input and output |
| --- | --- |
| `app_version.py` | Reads `APP-VERSION`, Git history, and the local counter. Outputs version metadata, with optional header and Cargo output modes. |
| `script_version.py` | Reads a script and writes its adjacent stamp. A release caller can use `--declared-version` to preserve its own version without allocating a build number, and can record input hashes or expected-absent paths. |
| `script_runtime.py` | Reads the script and adjacent stamp, verifies their identity, then prints the version. Component-local copies keep the runtime lookup next to each script. |
