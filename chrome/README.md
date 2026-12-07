# Google Chrome

Chrome startup flags and helpers used by desktop shortcuts and xremap.

```text
chrome/
|-- chrome-flags.conf
|-- google-chrome-fast
|-- activate-or-launch-chrome.sh
|-- build-support/              Standalone wrapper version reporting
`-- README.md
```

## Files And Startup Flow

| File | Input | Output/action |
| --- | --- | --- |
| `chrome-flags.conf` | Read by this workstation's Chrome launcher at `$XDG_CONFIG_HOME/chrome-flags.conf` | Browser startup switches. |
| `google-chrome-fast` | Optional Chrome arguments | Executes `/usr/bin/google-chrome-stable`; without arguments requests a new window at `https://www.google.com/`. `--version` and `-V` report the wrapper version when passed alone; other arguments pass through. |
| `activate-or-launch-chrome.sh` | No arguments; KWin windows and process command lines | Cycles existing main-profile Chrome windows, or starts the wrapper if none exist. |

```text
Meta+5 -> xremap scoped launcher -> activate-or-launch-chrome.sh
       -> existing main-profile windows: activate/cycle
       -> none: ~/.local/bin/google-chrome-fast -> Google home page
Ctrl+1-9 / Ctrl+Meta+1-3,5-9 -> taskbar launcher -> numbered app's launch action
Ctrl+Meta+4 -> dedicated Firefox new-window helper
```

The activation helper uses `~/.cargo/bin/kdotool`, a runtime lock, and process
validation. It excludes Chrome child processes and instances started with a
separate `--user-data-dir`, so isolated test profiles are not normal Meta+5 targets.

## Configured Flags

| Flag | Effect requested |
| --- | --- |
| `--ozone-platform=x11` | Uses X11; on a Wayland desktop this means XWayland, not native Wayland. |
| `--enable-features=MiddleClickAutoscroll` | Enables middle-click autoscrolling. |
| `--disable-features=Vulkan` | Disables the Vulkan feature. |
| `--enable-gpu-rasterization` | Requests GPU rasterization. |
| `--enable-zero-copy` | Requests zero-copy support. |
| `--ignore-gpu-blocklist` | Bypasses Chrome's GPU blocklist. |

These are this workstation's explicit overrides, not proof that every GPU
feature is active or a recommendation for every graphics driver. They apply
when a new browser process starts; opening another window of an existing
process does not reload its command-line flags.

## Installation

`bootstrap.sh` links `chrome-flags.conf` into `~/.config/` and links
`~/.local/bin/google-chrome-fast` to this directory's wrapper. The installed
Chrome launcher looks under the launch environment's `$XDG_CONFIG_HOME`, so
that variable must point to the directory containing the flags file. Bootstrap
does not install Chrome or rewrite the vendor's `google-chrome.desktop` entry.
Desktop entries intended to use the no-argument Google-home behavior must
invoke the wrapper. The Meta+5 mapping is in [xremap](../xremap/README.md);
numbered launches normally use [the KWin taskbar helper](../kwin/README.md).

Bootstrap accepts a local-bin symlink to the current wrapper path. On older
installations, retarget the symlink from `bin/google-chrome-fast` to
`chrome/google-chrome-fast` before rerunning bootstrap. Set up the wrapper's
`--version` output with the [script versioning instructions](../build-support/README.md).
