"""Apply the compiler policy only to this user's Gradle and Kotlin workers."""

import os
from pathlib import Path
import pwd
import subprocess
import time


BUILD_MAINS = {
    b"org.gradle.launcher.daemon.bootstrap.GradleDaemon",
    b"worker.org.gradle.process.internal.worker.GradleWorkerMain",
    b"org.jetbrains.kotlin.daemon.KotlinCompileDaemon",
}


def update(proc: Path) -> None:
    if proc.stat().st_uid != os.getuid() or (proc / "comm").read_text().strip() != "java":
        return
    if BUILD_MAINS.isdisjoint((proc / "cmdline").read_bytes().split(b"\0")):
        return

    # Threads created later inherit their parent's policy. Never broaden
    # an existing affinity mask or raise a worker's scheduling priority.
    tids = []
    for task in (proc / "task").iterdir():
        tid = int(task.name)
        try:
            mask = os.sched_getaffinity(tid)
            reduced = mask - {14, 15, 30, 31}
            if reduced and reduced != mask:
                os.sched_setaffinity(tid, reduced)
            if os.sched_getscheduler(tid) == os.SCHED_OTHER and os.getpriority(os.PRIO_PROCESS, tid) < 5:
                os.setpriority(os.PRIO_PROCESS, tid, 5)
            tids.append(task.name)
        except ProcessLookupError:
            continue
    if tids:
        subprocess.run(["/usr/bin/ionice", "-t", "-c", "idle", "-p", *tids], check=True)


def scan() -> None:
    user = pwd.getpwuid(os.getuid()).pw_name
    for entry in Path(f"/tmp/hsperfdata_{user}").glob("[0-9]*"):
        if entry.name.isdecimal():
            try:
                update(Path("/proc") / entry.name)
            except (FileNotFoundError, ProcessLookupError):
                pass


if __name__ == "__main__":
    # HotSpot can create a new entry while another JVM is exiting.
    # Coalesce these events and catch threads created during startup.
    scan()
    time.sleep(0.25)
    scan()
