"""Put this user's interactive compilers in build.slice without wrapping commands."""

import ctypes
import errno
import json
import os
from pathlib import Path
import re
import runpy
import select
import time

import dbus

UID = os.getuid()
MANAGER = "org.freedesktop.systemd1"
RULES = Path("/etc/ananicy.d/90-local-nice-values.rules")
BUILD_MAINS = runpy.run_path(str(Path(__file__).with_name("build-jvm-priority.py")))["BUILD_MAINS"]
INPUT_APPS = {"xfce4-terminal", "xremap"}
# Leave managed services, containers and manually assigned slices alone.
INTERACTIVE = re.compile(
    rf"0::/user\.slice/user-{UID}\.slice/"
    rf"(session-[^/]+\.scope|user@{UID}\.service/app\.slice/[^/]+\.scope)"
)
LIBC = ctypes.CDLL(None, use_errno=True)
IN_OPEN = 0x20


def build_tools():
    tools = set()
    for line in RULES.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            rule = json.loads(line)
            if "cpuset" in rule:
                tools.add(rule["name"])
    return tools


def executables(tools):
    for name in tools | INPUT_APPS | {"java"}:
        for root in (Path("/usr/bin"), Path.home() / ".local/bin", Path.home() / ".cargo/bin"):
            yield root / name
    yield from Path("/usr/lib/jvm").glob("*/bin/java")
    for directory in Path("/usr/lib/gcc").glob("*/*"):
        for name in ("cc1", "cc1plus", "lto1", "lto-wrapper"):
            yield directory / name
    for directory in (Path.home() / ".rustup/toolchains").glob("*/bin"):
        for name in ("cargo", "rustc", "rustdoc", "clippy-driver"):
            yield directory / name


def watches(tools):
    fd = LIBC.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "inotify_init1")
    for path in executables(tools):
        if LIBC.inotify_add_watch(fd, os.fsencode(path), IN_OPEN) < 0:
            if ctypes.get_errno() not in (errno.ENOENT, errno.ENOTDIR, errno.EACCES):
                raise OSError(ctypes.get_errno(), str(path))
    return fd


def reset_children(proc):
    # A terminal can fork from a GLib worker. Keep boosts out of launched commands.
    for task in (proc / "task").iterdir():
        tid = int(task.name)
        try:
            if os.sched_getscheduler(tid) == os.SCHED_OTHER:
                os.sched_setscheduler(tid, os.SCHED_OTHER | os.SCHED_RESET_ON_FORK, os.sched_param(0))
        except (PermissionError, ProcessLookupError):
            continue


def route(manager, proc, name):
    # PIDFDs prevent a rapidly exiting tool's PID from targeting a later process.
    pid = int(proc.name)
    fd = os.pidfd_open(pid)
    try:
        if not INTERACTIVE.fullmatch((proc / "cgroup").read_text().strip()):
            return
        if proc.stat().st_uid != UID or (proc / "comm").read_bytes().rstrip(b"\n") != name:
            return
        if name == b"java" and BUILD_MAINS.isdisjoint((proc / "cmdline").read_bytes().split(b"\0")):
            return
        manager.StartTransientUnit(
            f"build-{pid}.scope", "fail",
            [("Slice", "build.slice"), ("CollectMode", "inactive-or-failed"),
             ("PIDFDs", dbus.Array([dbus.types.UnixFd(fd)], signature="h"))],
            [], signature="ssa(sv)a(sa(sv))",
        )
    except dbus.DBusException as error:
        if error.get_dbus_name() not in (
            MANAGER + ".UnitExists", MANAGER + ".NoSuchProcess",
            "org.freedesktop.DBus.Error.UnixProcessIdUnknown",
        ) and not select.select([fd], [], [], 0)[0]:
            raise
    finally:
        os.close(fd)


def scan(manager, tools):
    builds = {os.fsencode(name[:15]) for name in tools} | {b"java"}
    interactive = {os.fsencode(name) for name in INPUT_APPS}
    for entry in os.scandir("/proc"):
        if not entry.name.isdecimal():
            continue
        try:
            if entry.stat().st_uid != UID:
                continue
            with open(entry.path + "/comm", "rb", buffering=0) as comm:
                name = comm.read(64).rstrip(b"\n")
            if name in interactive:
                reset_children(Path(entry.path))
            elif name in builds:
                route(manager, Path(entry.path), name)
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue


def main():
    bus = dbus.SessionBus()
    manager = dbus.Interface(bus.get_object(MANAGER, "/org/freedesktop/systemd1", introspect=False),
                             MANAGER + ".Manager")
    while True:
        tools = build_tools()
        fd = watches(tools)
        try:
            # Refresh after package and toolchain upgrades, including symlink changes.
            refresh = time.monotonic() + 300
            scan(manager, tools)
            last_scan = 0
            while select.select([fd], [], [], max(0, refresh - time.monotonic()))[0]:
                # Pick up an initial exec promptly. Bound scans in parallel builds.
                time.sleep(max(0.025, last_scan + 0.25 - time.monotonic()))
                os.read(fd, 65536)
                scan(manager, tools)
                last_scan = time.monotonic()
                if time.monotonic() >= refresh:
                    break
        finally:
            os.close(fd)


if __name__ == "__main__":
    main()
