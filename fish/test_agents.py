"""Exercise the Fish chat launchers with real PTYs on a private tmux server."""

import json
import os
import pty
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
FISH = shutil.which("fish")
TMUX = shutil.which("tmux")
START = """
source $argv[1]
source $argv[2]
if set -q TEST_PROJECT
    cd -- "$TEST_PROJECT"; or exit 1
end
$argv[3..]
set -l result $status
printf '%s\n' $fish_pid > outside-tmux
exit $result
"""


@unittest.skipUnless(FISH and TMUX, "needs Fish and tmux")
class DesktopAgent(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="agent-fish-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.project = self.root / "Dev" / "netmgr"
        self.project.mkdir(parents=True)
        commands = self.root / "bin"
        commands.mkdir()
        self.socket = self.root / f"tmux-simple-{os.getuid()}/server.sock"
        self.socket.parent.mkdir(mode=0o700)
        self.env = os.environ.copy()
        for name in ("TMUX", "TMUX_PANE", "SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY", "MOSH_VIEWPORT_RECALL"):
            self.env.pop(name, None)
        self.env.update(HOME=directory.name, XDG_CONFIG_HOME=directory.name, XDG_RUNTIME_DIR=directory.name,
                        PATH=f"{commands}:{self.env['PATH']}", TERM="xterm-256color", DISPLAY=":99")
        (commands / "recorder").write_text(
            '#!/usr/bin/python3\n'
            'import json, os, sys\n'
            'from pathlib import Path\n'
            'record = [sys.argv[1:], os.getcwd(), os.getenv("TMUX"), os.getenv("SSH_CONNECTION"), '
            'os.getenv("CODEX_TMUX_VIEWER_QUIT")]\n'
            'with Path("invocations").open("a") as f: print(json.dumps(record), file=f)\n'
            'if os.getenv("TMUX") and os.isatty(0): input()\n',
            encoding="ascii",
        )
        (commands / "recorder").chmod(0o700)
        for app in ("codex", "agy", "pi", "pi-remote-qwen-radiance"):
            (commands / app).symlink_to("recorder")
        self.radiance = str(commands / "pi-remote-qwen-radiance")
        self.addCleanup(self.tmux, "kill-server", check=False)
        self.tmux("-f", "/dev/null", "new-session", "-d", "-s", "unrelated", "/bin/sleep", "45")

    def tmux(self, *args, check=True, socket=None, binary=TMUX):
        return subprocess.run([binary, "-S", socket or self.socket, *args], env=self.env, text=True, capture_output=True,
                              check=check, timeout=5).stdout.strip()

    def recovery(self, generation, name):
        socket = self.root / f"tmux-recovery-{generation}/server.sock"
        socket.parent.mkdir(mode=0o700)
        self.addCleanup(self.tmux, "kill-server", check=False, socket=socket)
        self.tmux("-f", "/dev/null", "new-session", "-d", "-s", name, "/bin/sleep", "45", socket=socket)
        return socket

    def sessions(self):
        return self.tmux("list-sessions", "-F", "#{session_name}").splitlines()

    def fish_argv(self, *args):
        return [FISH, "--no-config", "-ic", START, str(ROOT / "tmux/tmux.fish"), str(ROOT / "fish/agents.fish"), *args]

    def spawn(self, *args, **env):
        pid, master = pty.fork()
        if pid == 0:
            os.chdir(self.project)
            os.execve(FISH, self.fish_argv(*args), self.env | env)

        def close():
            os.close(master)
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)

        self.addCleanup(close)
        return pid

    def wait(self, condition):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(0.02)
        self.fail("timed out waiting for the chat or outer Fish prompt")

    def invocations(self):
        log = self.project / "invocations"
        return [json.loads(row) for row in log.read_text().splitlines() if row] if log.exists() else []

    def test_same_project_reattaches_without_relaunch_and_quit_returns_to_fish(self):
        prompt = "line one\n'quoted' ;"
        args = ["resume", "--last", prompt, "", ";", "kill-server", "backslash\\;"]
        first = self.spawn("codex", *args)
        self.wait(lambda: len(self.invocations()) == 1)
        second = self.spawn("codex", "another chat")
        name = "~/Dev/netmgr-codex"
        self.wait(lambda: len(self.tmux("list-clients", "-t", f"={name}:", "-F", "#{client_pid}").splitlines()) == 2)
        self.assertCountEqual(self.sessions(), ["unrelated", name])
        self.assertEqual(len(self.invocations()), 1)
        argv, cwd, socket, _, viewer_quit = self.invocations()[0]
        self.assertEqual(argv, ["--dangerously-bypass-approvals-and-sandbox", *args])
        self.assertEqual(cwd, str(self.project))
        self.assertTrue(socket.startswith(f"{self.socket},"))
        self.assertEqual(viewer_quit, "1")
        self.tmux("send-keys", "-t", f"={name}:", "Enter")
        self.wait(lambda: name not in self.sessions())
        marker = self.project / "outside-tmux"
        self.wait(lambda: marker.exists() and marker.read_text().strip() in {str(first), str(second)})

    def test_symlink_and_physical_path_share_one_session_per_agent(self):
        alias = self.root / "shortcut"
        alias.symlink_to(self.project, target_is_directory=True)
        agents = [("codex", "codex"), ("agy", "agy"), ("pi", "__desktop_agent_run", "pi", self.radiance)]
        for index, (app, *command) in enumerate(agents, start=1):
            with self.subTest(app=app):
                name = f"~/Dev/netmgr-{app}"
                self.spawn(*command, TEST_PROJECT=str(alias))
                self.wait(lambda: len(self.invocations()) >= index)
                self.assertIn(name, self.sessions())
                self.spawn(*command, MOSH_VIEWPORT_RECALL="1", DISPLAY="")
                self.wait(lambda: len(self.tmux("list-clients", "-t", f"={name}:", "-F", "#{client_pid}").splitlines()) == 2)
                self.assertEqual(len(self.invocations()), index)
        self.assertEqual(len(self.sessions()), 4)

    def test_old_symlink_name_is_reused_but_physical_name_wins(self):
        alias = self.root / "old.name"
        alias.symlink_to(self.project, target_is_directory=True)
        old, canonical = "~/old%2Ename-codex", "~/Dev/netmgr-codex"
        self.tmux("new-session", "-ds", old, "/bin/sleep", "45")
        self.spawn("codex", "resume", "--last")
        self.wait(lambda: self.tmux("list-clients", "-F", "#{session_name}"))
        self.assertEqual(self.tmux("list-clients", "-F", "#{session_name}"), old)
        self.tmux("new-session", "-ds", canonical, "/bin/sleep", "45")
        self.spawn("codex", TEST_PROJECT=str(alias))
        self.wait(lambda: len(self.tmux("list-clients", "-F", "#{session_name}").splitlines()) == 2)
        self.assertCountEqual(self.tmux("list-clients", "-F", "#{session_name}").splitlines(), [old, canonical])
        self.assertEqual(self.invocations(), [])

    def test_recovered_symlink_session_is_reused_from_physical_path(self):
        (self.root / "shortcut").symlink_to(self.project, target_is_directory=True)
        socket = self.recovery("123-1", "~/shortcut-agy")
        self.spawn("agy", "-c")
        self.wait(lambda: self.tmux("list-clients", "-F", "#{client_pid}", socket=socket))
        self.assertEqual(self.sessions(), ["unrelated"])
        self.assertEqual(self.invocations(), [])

    def test_same_basename_in_another_directory_is_not_the_same_session(self):
        self.spawn("agy", "-c")
        self.wait(lambda: len(self.invocations()) == 1)
        self.project = self.root / "Other" / "netmgr"
        self.project.mkdir(parents=True)
        self.spawn("agy", "-c")
        self.wait(lambda: len(self.invocations()) == 1)
        self.assertCountEqual(self.sessions(), ["unrelated", "~/Dev/netmgr-agy", "~/Other/netmgr-agy"])

    def test_cli_modes_do_not_create_sessions_on_any_transport(self):
        cases = [
            (("codex", "-C", "a folder", "exec", "prompt"), {}),
            (("codex", "resume", "--help"), {}),
            (("agy", "--prompt=hello"), {}),
            (("__desktop_agent_run", "pi", self.radiance, "--", "--mode", "rpc"), {}),
            (("__desktop_agent_run", "pi", self.radiance, "--dry-run"), {}),
            (("__desktop_agent_run", "pi", self.radiance, "--", "--list-models"), {}),
            (("agy", "--print", "prompt"), {"SSH_CONNECTION": "remote", "DISPLAY": ""}),
            (("codex", "exec", "prompt"), {"MOSH_VIEWPORT_RECALL": "1", "DISPLAY": ""}),
        ]
        for index, (args, env) in enumerate(cases, start=1):
            with self.subTest(args=args, env=env):
                self.spawn(*args, **env)
                self.wait(lambda: len(self.invocations()) == index)
                self.assertEqual(self.sessions(), ["unrelated"])
                self.assertEqual(self.invocations()[-1][2:], [None, None, None])

    def test_mosh_resume_creates_chat_and_desktop_codex_reattaches(self):
        self.spawn("codex", "resume", "--last", DISPLAY="", WAYLAND_DISPLAY="",
                   SSH_CONNECTION="remote", SSH_CLIENT="remote", SSH_TTY="/dev/pts/0", MOSH_VIEWPORT_RECALL="1")
        self.wait(lambda: len(self.invocations()) == 1)
        name = "~/Dev/netmgr-codex"
        self.assertIn(name, self.sessions())
        self.assertEqual(self.invocations()[0][0][-2:], ["resume", "--last"])
        self.assertEqual(self.invocations()[0][4], "1")
        self.spawn("codex")
        self.wait(lambda: len(self.tmux("list-clients", "-t", f"={name}:", "-F", "#{client_pid}").splitlines()) == 2)
        self.assertEqual(len(self.invocations()), 1)

    def test_mosh_resume_attaches_to_recovered_chat_instead_of_creating_one(self):
        name = "~/Dev/netmgr-codex"
        socket = self.recovery("100-2", name)
        self.recovery("100-3", name + "-other")
        before = self.tmux("display-message", "-pt", f"={name}:", "#{pane_pid}", socket=socket)
        self.spawn("codex", "resume", "--last", DISPLAY="", WAYLAND_DISPLAY="",
                   SSH_CONNECTION="remote", SSH_TTY="/dev/pts/0", MOSH_VIEWPORT_RECALL="1")
        self.wait(lambda: self.tmux("list-clients", "-F", "#{client_pid}", socket=socket))
        self.assertEqual(self.sessions(), ["unrelated"])
        self.assertEqual(self.invocations(), [])
        self.assertEqual(self.tmux("display-message", "-pt", f"={name}:", "#{pane_pid}", socket=socket), before)

    def test_recovered_chat_takes_priority_over_default_socket_duplicate(self):
        name = "~/Dev/netmgr-codex"
        self.tmux("new-session", "-ds", name, "/bin/sleep", "45")
        socket = self.recovery("200-2", name)
        self.spawn("codex", "resume", "--last")
        self.wait(lambda: self.tmux("list-clients", "-F", "#{client_pid}", socket=socket))
        self.assertFalse(self.tmux("list-clients", "-F", "#{client_pid}"))
        self.assertCountEqual(self.sessions(), ["unrelated", name])
        self.assertEqual(self.invocations(), [])

    def test_rollout_routes_only_new_projects_and_keeps_their_attachments(self):
        legacy = os.environ.get("TEST_LEGACY_TMUX")
        if not legacy or not self.tmux("list-commands", "pane-viewer-quit", check=False):
            self.skipTest("requires a viewer-quit tmux on PATH and TEST_LEGACY_TMUX")
        self.tmux("kill-server")
        name = "~/Dev/netmgr-codex"
        self.tmux("-f", "/dev/null", "new-session", "-ds", name, "/bin/sleep", "45", binary=legacy)
        self.assertFalse(self.tmux("list-commands", "pane-viewer-quit", check=False))
        rollout = self.root / "tmux-codex-rollout/server.sock"
        rollout.parent.mkdir(mode=0o700)
        self.addCleanup(self.tmux, "kill-server", check=False, socket=rollout)
        self.tmux("-f", "/dev/null", "start-server", ";", "set", "-s", "exit-empty", "off", socket=rollout)

        self.spawn("codex", "resume", "--last")
        self.wait(lambda: self.tmux("list-clients", "-F", "#{client_pid}"))
        self.assertEqual(self.invocations(), [])
        self.assertFalse(self.tmux("list-sessions", check=False, socket=rollout))

        self.project = self.root / "Dev" / "new"
        self.project.mkdir()
        remote = {"DISPLAY": "", "WAYLAND_DISPLAY": "", "MOSH_VIEWPORT_RECALL": "1"}
        self.spawn("codex", **remote)
        self.wait(lambda: len(self.invocations()) == 1)
        self.assertTrue(self.invocations()[0][2].startswith(f"{rollout},"))
        self.assertEqual(self.sessions(), [name])
        self.spawn("codex")
        self.wait(lambda: len(self.tmux("list-clients", "-F", "#{client_pid}", socket=rollout).splitlines()) == 2)
        self.assertEqual(len(self.invocations()), 1)

        self.tmux("kill-server", binary=legacy)
        self.tmux("-f", "/dev/null", "new-session", "-ds", "upgraded", "/bin/sleep", "45")
        self.spawn("codex", **remote)
        self.wait(lambda: len(self.tmux("list-clients", "-F", "#{client_pid}", socket=rollout).splitlines()) == 3)
        self.assertEqual(len(self.invocations()), 1)

        self.project = self.root / "Dev" / "after-upgrade"
        self.project.mkdir()
        self.spawn("codex")
        self.wait(lambda: len(self.invocations()) == 1)
        self.assertTrue(self.invocations()[0][2].startswith(f"{self.socket},"))

    def test_ambiguous_recovered_chats_do_not_attach_or_launch(self):
        name = "~/Dev/netmgr-codex"
        sockets = [self.recovery(generation, name) for generation in ("300-2", "300-3")]
        pid = self.spawn("codex", "resume", "--last")
        marker = self.project / "outside-tmux"
        self.wait(lambda: marker.exists() and marker.read_text().strip() == str(pid))
        self.assertEqual(self.sessions(), ["unrelated"])
        self.assertEqual(self.invocations(), [])
        for socket in sockets:
            self.assertFalse(self.tmux("list-clients", "-F", "#{client_pid}", socket=socket))

    def test_recovery_socket_must_be_inside_an_owned_private_directory(self):
        name = "~/Dev/netmgr-codex"
        socket = self.recovery("400-2", name)
        socket.parent.chmod(0o755)
        alias = self.root / "tmux-recovery-400-3"
        alias.symlink_to(socket.parent, target_is_directory=True)
        self.spawn("codex", "resume", "--last")
        self.wait(lambda: len(self.invocations()) == 1)
        self.assertIn(name, self.sessions())
        self.assertFalse(self.tmux("list-clients", "-F", "#{client_pid}", socket=socket))

    def test_ssh_without_display_launches_agy_and_pi(self):
        remote_tty = {"DISPLAY": "", "WAYLAND_DISPLAY": "", "SSH_CONNECTION": "remote", "SSH_TTY": "/dev/pts/0"}
        self.spawn("agy", "-c", **remote_tty)
        self.wait(lambda: len(self.invocations()) == 1)
        self.assertIsNone(self.invocations()[0][3], "agy still strips SSH metadata in its pane")
        self.spawn("__desktop_agent_run", "pi", self.radiance, "--continue", **remote_tty)
        self.wait(lambda: len(self.invocations()) == 2)
        self.assertCountEqual(self.sessions(), ["unrelated", "~/Dev/netmgr-agy", "~/Dev/netmgr-pi"])

    def test_pi_chat_survives_desktop_detach_and_reattaches(self):
        self.project = self.root / "#{session_name};" / "my.project"
        self.project.mkdir(parents=True)
        first = self.spawn("__desktop_agent_run", "pi", self.radiance, "--continue")
        self.wait(lambda: len(self.invocations()) == 1)
        name = "~/%23%7Bsession_name%7D%3B/my%2Eproject-pi"
        self.wait(lambda: self.tmux("list-clients", "-t", name, "-F", "#{client_pid}"))
        self.tmux("detach-client", "-s", name)
        marker = self.project / "outside-tmux"
        self.wait(lambda: marker.exists() and marker.read_text().strip() == str(first))
        self.assertIn(name, self.sessions())
        second = self.spawn("__desktop_agent_run", "pi", self.radiance, "--continue")
        self.wait(lambda: self.tmux("list-clients", "-t", name, "-F", "#{client_pid}"))
        self.assertEqual(len(self.invocations()), 1, "reattaching must not start another Pi")
        self.tmux("send-keys", "-t", f"={name}:", "Enter")
        self.wait(lambda: name not in self.sessions())
        self.wait(lambda: marker.read_text().strip() == str(second))

    def test_non_tty_and_nested_invocations_bypass_wrapping(self):
        subprocess.run(self.fish_argv("__desktop_agent_run", "pi", self.radiance, "pipe"),
                       cwd=self.project, env=self.env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=5)
        self.assertEqual(self.sessions(), ["unrelated"])
        self.assertIsNone(self.invocations()[0][2])
        self.spawn("agy", "-c", TMUX="already-inside", SSH_CONNECTION="old")
        self.wait(lambda: len(self.invocations()) == 2)
        self.assertEqual(self.sessions(), ["unrelated"])
        self.assertEqual(self.invocations()[-1][2:], ["already-inside", None, None])

    def test_plain_pi_does_not_start_tmux(self):
        self.spawn("pi", "--continue")
        self.wait(lambda: len(self.invocations()) == 1)
        self.assertEqual(self.sessions(), ["unrelated"])
        self.assertIsNone(self.invocations()[0][2])


if __name__ == "__main__":
    unittest.main()
