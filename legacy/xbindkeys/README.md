# xbindkeys Legacy Files

This directory now holds only the legacy X11 `xbindkeys` configuration and helpers that predate the current Wayland stack.

```text
legacy/xbindkeys/
|-- .xbindkeysrc
|-- meta-wheel-minimize
|-- meta-wheel-restore
`-- README.md
```

## Files

- `.xbindkeysrc`: old X11 `xbindkeys` config.
- `meta-wheel-minimize`: X11 helper using `xdotool`.
- `meta-wheel-restore`: X11 helper using `wmctrl`.

The minimize helper reads the window under the pointer with `xdotool`, appends
its ID to `/tmp/min_stack`, and minimizes it. Restore takes the newest ID,
raises/restores it with `wmctrl`, and removes the entry. Both use a shared
`/tmp/xbind_lock` directory and a 300 ms delay to avoid overlapping actions.

The archived binding file also contains CopyQ, close-window, back/forward,
numbered app launch, and keypad-Enter suppression bindings. It still refers
to the old top-level xbindkeys paths and external `launch-slot`/`xte` tools;
it is not a ready-to-run Wayland configuration or automatically repaired X11
installer. Review paths and dependencies before deliberately reusing it.

## Current Stack

The active Wayland mouse and window-management code lives in `~/Dev/config/wayland/`.

The shared taskbar launcher script now lives in `~/Dev/config/kwin/launch-taskbar-app.sh`.

See [Wayland](../../wayland/README.md), [xremap](../../xremap/README.md),
and [the taskbar helper](../../kwin/README.md). Bootstrap does not install or
start xbindkeys. Running a competing global input grabber alongside the
current stack can prevent device grabs from succeeding.
