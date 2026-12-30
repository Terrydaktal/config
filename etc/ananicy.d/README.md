# Ananicy CPU Priority Rules

```text
ananicy.d/
|-- 90-local-nice-values.rules
`-- README.md
```

These system-wide rules target the Ryzen 9950X on this workstation.
Check `lscpu -e=CPU,CORE` before installing them on another machine.
CPUs 14 and 30 share a physical core, as do 15 and 31. Build tools use
`0-13,16-29` to leave those two cores available for other work.
Ananicy applies the mask after it detects the process. Children inherit
the mask, so long-running build drivers and caches are included too.

Compilers and linkers keep nice `+5` and use idle I/O priority. The
sccache rule uses nice `+6`. The ctest, xz and zstd rules only adjust
niceness. The tmux rule uses normal CPU scheduling, nice `-4` and
best-effort I/O so the shared server can respond during a build.
The terminal uses nice `-6`, xremap uses `-8`, and Spectacle uses `-12`.
The xremap user service also requests its priority at startup. That requires
a user manager with a sufficient nice limit. Ananicy can still set the
priority after launch.

## Install

Install `ananicy-cpp` first. If `90-local-rust-builds.rules` is still
present, review and migrate any custom entries, then move it out of
`/etc/ananicy.d/` so both files do not define the same names.

Run these commands from the repository root:

```sh
sudo install -Dm0644 etc/ananicy.d/90-local-nice-values.rules /etc/ananicy.d/90-local-nice-values.rules
sudo systemctl restart ananicy-cpp.service
```

`bootstrap.sh` installs this rule set but does not restart the daemon.

## Build scheduling

The user unit `build.slice` shares a CPU weight of 25 and an I/O weight
of 25 across concurrent builds. It uses the same CPU set as Ananicy.
Weights apply relative to sibling slices under contention. There is no
CPU quota. Disk scheduling depends on the active block I/O controller.

`systemd/user/build-launch` is installed under five names in
`~/.local/bin`. When that directory wins the PATH lookup, `cargo`,
`make`, `ninja`, `cmake` and `meson` start in a user scope under
`build.slice`. The launcher skips its own links while finding the real
tool. If Cargo is missing from PATH, it tries `~/.cargo/bin/cargo` and
adds the Rustup directory to that command's PATH.

Login sessions and applications in `app.slice` use the launcher. Calls
already inside a build or another dedicated slice run in place, as do
shells without a local user manager socket. Child processes share the
scope, including programs started by `cargo run`. A failed command is
never retried. Use `type -a make` to check which executable wins.

### Gradle and Kotlin

The optional user units in `systemd/user/` watch HotSpot's
`/tmp/hsperfdata_$USER` directory. When a JVM starts or exits, the
helper checks the main class and updates the threads of Gradle daemons,
Gradle workers and Kotlin compiler daemons. Other Java applications
retain their existing settings. JVMs with performance data disabled or
a different temporary directory may escape detection.

### User installation

From the repository root, install the user units separately with

```sh
mkdir -p ~/.local/libexec ~/.local/bin ~/.config/systemd/user
ln -s "$PWD/systemd/user/build-jvm-priority.py" ~/.local/libexec/
ln -s "$PWD/systemd/user/build-jvm-priority.path" ~/.config/systemd/user/
ln -s "$PWD/systemd/user/build-jvm-priority.service" ~/.config/systemd/user/
ln -s "$PWD/systemd/user/build.slice" ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now build-jvm-priority.path
systemctl --user start build-jvm-priority.service
for tool in cargo make ninja cmake meson; do
    ln -s "$PWD/systemd/user/build-launch" "$HOME/.local/bin/$tool"
done
```

The service runs with `~/.local/bin/uv` in offline mode. To stop the
JVM policy, disable the path with
`systemctl --user disable --now build-jvm-priority.path`. Existing
processes retain their scheduling settings until changed or restarted.
