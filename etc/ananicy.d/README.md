# Ananicy CPU Priority Rules

```text
ananicy.d/
|-- 90-local-nice-values.rules
`-- README.md
```

These system-wide rules target the Ryzen 9950X on this workstation.
Check `lscpu -e=CPU,CORE` before installing them on another machine.
CPUs 15 and 31 share a physical core here. The build tools use
`0-14,16-30` so both threads of that core remain available to other work.
Ananicy applies the mask after it detects the process. Children inherit
the mask, so long-running build drivers and caches are included too.

Compilers and linkers keep nice `+5` and use idle I/O priority. The
sccache rule uses nice `+6`. The ctest, xz and zstd rules only adjust
niceness. The tmux rule uses normal CPU scheduling, nice `-4` and
best-effort I/O so the shared server can respond during a build.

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

## Gradle and Kotlin

The optional user units in `systemd/user/` watch HotSpot's
`/tmp/hsperfdata_$USER` directory. When a JVM starts or exits, the
helper checks the main class and updates the threads of Gradle daemons,
Gradle workers and Kotlin compiler daemons. Other Java applications
retain their existing settings. JVMs with performance data disabled or
a different temporary directory may escape detection.

From the repository root, install the user units separately with

```sh
mkdir -p ~/.local/libexec ~/.config/systemd/user
ln -s "$PWD/systemd/user/build-jvm-priority.py" ~/.local/libexec/
ln -s "$PWD/systemd/user/build-jvm-priority.path" ~/.config/systemd/user/
ln -s "$PWD/systemd/user/build-jvm-priority.service" ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now build-jvm-priority.path
systemctl --user start build-jvm-priority.service
```

The service runs with `~/.local/bin/uv` in offline mode. To stop the
JVM policy, disable the path with
`systemctl --user disable --now build-jvm-priority.path`. Existing
processes retain their scheduling settings until changed or restarted.
