"""Safe argv-level regressions for the Fish alias-aware sudo dispatcher.

Run with ``python3 -m unittest discover -s fish -p test_sudo.py -v`` from
the config repository. No test invokes sudo, Polkit, or a real target command.
Only the marked production dispatcher and actual alias declarations are loaded;
the final sudo execution site is replaced in memory by a NUL-delimited capture.

Behavior inventory: SUDO-ALIAS (native/nested/self aliases), SUDO-ARGV (literal
arguments), SUDO-POLICY (Trash/live search), SUDO-OPTIONS (options/environments
and native operation modes), SUDO-REJECT (cycles/unsupported shell constructs).
The expected argv below is independent of the resolver's parsing algorithm.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


CONFIG = Path(__file__).with_name("config.fish")
BEGIN = "# BEGIN sudo alias resolution"
END = "# END sudo alias resolution"


class SudoAliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fish = shutil.which("fish")
        if cls.fish is None:
            raise RuntimeError("fish is required to test the shipped dispatcher")
        source = CONFIG.read_text()
        lines = source.splitlines()
        starts = [i for i, line in enumerate(lines) if line.strip() == BEGIN]
        ends = [i for i, line in enumerate(lines) if line.strip() == END]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            raise AssertionError("the production sudo resolver block is missing or ambiguous")
        cls.block = "\n".join(lines[starts[0] + 1 : ends[0]])
        if "function __sudo_resolve" not in cls.block:
            raise AssertionError("the production __sudo_resolve helper is missing")
        # Never source a block that can reach the installed sudo command. PATH
        # contains no sudo binary either, providing a second independent guard.
        execution_sites = cls.block.count("command sudo")
        if execution_sites < 1:
            raise AssertionError("the sudo execution boundary could not be intercepted")
        cls.block = cls.block.replace("command sudo", "__test_sudo_capture")
        if re.search(r"\b(?:command\s+sudo|pkexec)\b", cls.block):
            raise AssertionError("an unintercepted privilege execution site remains")
        cls.aliases = "\n".join(
            line.strip() for line in lines if re.match(r"^\s*alias\s+", line)
        )
        for alias_name in ("ls", "la", "l", "tree", "lt", "t", "f", "ff"):
            if not re.search(rf"^alias {alias_name} ", cls.aliases, re.MULTILINE):
                raise AssertionError(f"production alias {alias_name!r} is missing")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="fish-sudo-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.bin = self.root / "bin"
        self.local = self.home / ".local" / "bin"
        self.bin.mkdir()
        self.local.mkdir(parents=True)
        for name in ("twig", "unearth", "mkdir", "codex", "ordinary", "env", "nano", "pcmanfm"):
            self.make_executable(self.bin / name)
        for name in ("copy", "tree", "trash"):
            self.make_executable(self.local / name)
        self.env = {
            "HOME": str(self.home),
            "PATH": str(self.bin),
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_CACHE_HOME": str(self.root / "cache"),
            "XDG_DATA_HOME": str(self.root / "data"),
            "XDG_STATE_HOME": str(self.root / "state"),
            "LC_ALL": "C",
            "TERM": "dumb",
        }

    @staticmethod
    def make_executable(path):
        # These are discoverable but deliberately not runnable, so an unexpected
        # target execution fails rather than performing a real command.
        path.write_text("#!/no-such-test-interpreter\n")
        path.chmod(0o700)

    def run_fish(self, args, *, helper=False, extra=""):
        capture = """
function __test_sudo_capture
    for _captured_arg in $argv
        builtin printf '%s\\0' "$_captured_arg"
    end
end
"""
        invocation = "__sudo_resolve $argv" if helper else "sudo $argv"
        script = "\n".join((self.aliases, capture, self.block, extra, invocation))
        return subprocess.run(
            [self.fish, "--no-config", "-c", script, "--", *args],
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=5,
            check=False,
        )

    def assert_argv(self, args, expected, **kwargs):
        result = self.run_fish(args, **kwargs)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout, b"".join(os.fsencode(arg) + b"\0" for arg in expected))

    def assert_rejected(self, args, **kwargs):
        result = self.run_fish(args, **kwargs)
        self.assertEqual(result.returncode, 2, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stdout, b"", "a rejected command reached the execution boundary")
        self.assertTrue(result.stderr, "rejection must explain how to invoke the command safely")

    def test_nested_listing_aliases_use_actual_production_defaults(self):
        twig = str(self.bin / "twig")
        for alias, flags in (
            ("ls", ["-FU", "--almost-all"]),
            ("la", ["-FU", "--almost-all", "-la"]),
            ("l", ["-FU", "--almost-all", "-la"]),
            ("pwd", ["-FU", "--almost-all", "-lnX"]),
            ("dust", ["-FU", "--almost-all", "-Sa", "--sort", "size", "--reverse"]),
        ):
            with self.subTest(alias=alias):
                self.assert_argv([alias, "/root", "-S"], [twig, *flags, "/root", "-S"])

    def test_nested_tree_aliases_and_custom_copy_paths(self):
        tree = str(self.local / "tree")
        flags = ["-FaG", "-L", "3", "-T", "10", "--hyperlink=auto", "--color=auto"]
        for alias in ("tree", "lt", "t"):
            with self.subTest(alias=alias):
                self.assert_argv([alias, "/root"], [tree, *flags, "/root"])
        self.assert_argv(["cp", "a", "b"], [str(self.local / "copy"), "a", "b"])
        self.assert_argv(["mv", "a", "b"], [str(self.local / "copy"), "--move", "a", "b"])

    def test_self_aliases_and_command_decorator_are_not_cycles(self):
        self.assert_argv(["mkdir", "a b"], [str(self.bin / "mkdir"), "-p", "a b"])
        self.assert_argv(
            ["ordinary", "hello"],
            [str(self.bin / "ordinary"), "--literal-flag", "hello"],
            extra="alias ordinary 'ordinary --literal-flag'",
        )
        self.assert_argv(
            ["which", "name"],
            [str(self.bin / "twig"), "--which", "--color", "always", "--hyperlink=auto", "name"],
        )

    def test_f_and_ff_preserve_formatting_and_force_live_search(self):
        unearth = str(self.bin / "unearth")
        self.assert_argv(
            ["f", "pattern", "/root"],
            [unearth, "--live", "-CH", "-F", "--color=always", "--hyperlink", "pattern", "/root"],
        )
        self.assert_argv(
            ["ff", "/root"],
            [unearth, "--live", "*", "-CHl", "-F", "--color=always", "--hyperlink", "--sort", "date", "desc", "--reverse", "/root"],
        )

    def test_live_flag_rewrite_stops_at_command_option_boundary(self):
        unearth = str(self.bin / "unearth")
        self.assert_argv(
            ["unearth", "--index-if-watched", "--", "--index-if-watched"],
            [unearth, "--live", "--", "--index-if-watched"],
        )
        # An explicit indexed query is not silently rewritten into another mode.
        self.assert_argv(["unearth", "--index", "x"], [unearth, "--index", "x"])

    def test_trash_policy_applies_after_sudo_options_and_decorators(self):
        trash = str(self.local / "trash")
        for prefix in ([], ["-u", "root"], ["--user=root", "-g", "wheel"], ["--"]):
            with self.subTest(prefix=prefix):
                self.assert_argv([*prefix, "rm", "--", "a b"], [*prefix, trash, "--", "a b"])
        self.assert_argv(["command", "rm", "a"], [trash, "a"], helper=True)

    def test_saved_trash_alias_ignores_blank_lines_only(self):
        trash = str(self.local / "trash")
        saved = (
            f"function rm --wraps={trash} --description 'alias rm {trash}'\n"
            f"  {trash} $argv\n"
            "        \n"
            "end"
        )
        self.assert_argv(["rm", "/opt/LeadDBS"], [trash, "/opt/LeadDBS"], extra=saved)
        self.assert_rejected(["rm", "item"], extra=saved.replace("\nend", "\n  echo second\nend"))

    def test_literal_runtime_arguments_never_become_shell_source(self):
        marker = self.root / "must-not-exist"
        values = [
            "", "a b", "line\nbreak", "quote'\"\\*?", "雪", "--", "-n",
            f"(builtin printf injected > {marker})",
            f"; builtin printf injected > {marker}", "$HOME", "$(id)",
        ]
        self.assert_argv(["ordinary", *values], [str(self.bin / "ordinary"), *values])
        self.assertFalse(marker.exists(), "an argument was evaluated as Fish source")

    def test_quoted_alias_arguments_preserve_spaces_and_empty_values(self):
        self.assert_argv(
            ["quoted", "tail"],
            [str(self.bin / "ordinary"), "--label", "two words", "", "tail"],
            extra="alias quoted 'ordinary --label \"two words\" \"\"'",
        )
        body = "ordinary a\\ b '*' '$HOME' '(not executed)' 'a;b' 'a|b' \"\""
        escaped = body.replace("\\", "\\\\").replace("'", "\\'")
        self.assert_argv(
            ["quoted", "tail"],
            [str(self.bin / "ordinary"), "a b", "*", "$HOME", "(not executed)", "a;b", "a|b", "", "tail"],
            extra=f"alias quoted '{escaped}'",
        )
        spaced = self.bin / "command with spaces"
        self.make_executable(spaced)
        self.assert_argv(
            ["spaced", "tail"], [str(spaced), "--flag", "tail"],
            extra=f"alias spaced '\"{spaced}\" --flag'",
        )

    def test_simple_external_commands_resolve_and_unknown_commands_pass_through(self):
        self.assert_argv(["ordinary", "arg"], [str(self.bin / "ordinary"), "arg"])
        self.assert_argv(["missing-executable", "arg"], ["missing-executable", "arg"])
        self.assert_argv([str(self.bin / "ordinary"), "arg"], [str(self.bin / "ordinary"), "arg"])
        self.assert_argv(
            ["-D", "/other working directory", "ordinary", "arg"],
            ["-D", "/other working directory", str(self.bin / "ordinary"), "arg"],
            extra="set -gx PATH bin",
        )

    def test_direct_shell_state_or_arbitrary_functions_are_rejected(self):
        for command in ("cd", "fixture_function"):
            with self.subTest(command=command):
                self.assert_rejected(
                    [command, "/root"],
                    extra="function fixture_function; builtin printf 'must not execute'; end",
                )
        self.assert_argv(
            ["nano", "a"], [str(self.bin / "nano"), "a"],
            extra="function nano; builtin printf 'must not execute the shell picker'; end",
        )

    def test_alias_cycles_and_complex_alias_bodies_fail_closed(self):
        self.assert_rejected(
            ["cycle_a"], extra="alias cycle_a cycle_b; alias cycle_b cycle_a"
        )
        # Command decorators may not expose new options to the outer sudo parser.
        self.assert_rejected(["unsafe_command"], extra="alias unsafe_command 'command -v rm'")
        self.assert_rejected(["unsafe_command"], extra="alias unsafe_command '\"-u\"'")
        marker = self.root / "must-not-evaluate"
        for body in (
            f"ordinary (builtin printf injected > {marker})",
            "ordinary; builtin printf should-not-run",
            "ordinary | ordinary", "ordinary $HOME", "ordinary > output",
        ):
            with self.subTest(body=body):
                # Single-quote escaping is explicit; this fixture never executes
                # the alias itself, only the production pure resolver.
                escaped = body.replace("\\", "\\\\").replace("'", "\\'")
                self.assert_rejected(["complex"], extra=f"alias complex '{escaped}'")
        self.assertFalse(marker.exists())

    def test_sudo_options_with_separate_values_preserve_the_original_prefix(self):
        for option, value in (
            ("-u", "root"), ("--user", "-leading-dash"),
            ("-g", "wheel"), ("-p", "Password with spaces: "),
            ("-D", "/some directory"), ("-R", "/new root"),
        ):
            with self.subTest(option=option):
                prefix = [option, value]
                self.assert_argv(
                    [*prefix, "ls", "/root"],
                    [*prefix, str(self.bin / "twig"), "-FU", "--almost-all", "/root"],
                )

    def test_sudo_combined_attached_and_long_options(self):
        for prefix in (
            ["-nEu", "root"], ["-uroot"], ["--user=root", "--preserve-env=TERM"],
            ["--preserve-env"], ["--"],
        ):
            with self.subTest(prefix=prefix):
                self.assert_argv(
                    [*prefix, "ls"],
                    [*prefix, str(self.bin / "twig"), "-FU", "--almost-all"],
                )

    def test_sudo_native_noncommand_modes_bypass_alias_expansion(self):
        for args in (
            [], ["-e", "ls"], ["--edit", "ls"], ["-s", "ls"],
            ["-i", "ls"], ["--login", "ls"], ["-l", "ls"],
            ["-v"], ["-k"], ["-K"], ["-h"], ["--help"], ["--version"],
        ):
            with self.subTest(args=args):
                self.assert_argv(args, args)

    def test_sudo_environment_assignments_are_literal_and_command_is_resolved(self):
        prefix = ["-u", "root", "A=a b", "B=line\nbreak", "EMPTY="]
        self.assert_argv(
            [*prefix, "ls", "/root"],
            [*prefix, str(self.bin / "twig"), "-FU", "--almost-all", "/root"],
        )

    def test_env_assignments_only_resolve_inner_external_command_not_fish_alias(self):
        env = str(self.bin / "env")
        self.assert_argv(
            ["env", "A=a b", "ordinary", "x"],
            [env, "A=a b", str(self.bin / "ordinary"), "x"],
        )
        self.assert_argv(["env", "A=1", "rm", "a"], [env, "A=1", str(self.local / "trash"), "a"])
        self.assert_argv(["env", "A=1", "ls"], [env, "A=1", "ls"])
        self.assert_argv(
            ["env", "PATH=/different tools", "ordinary", "x"],
            [env, "PATH=/different tools", "ordinary", "x"],
        )
        self.assert_argv(
            ["pcmanfm", "a b"],
            [env, "GDK_DPI_SCALE=1.5", str(self.bin / "pcmanfm"), "a b"],
        )
        self.assert_rejected(["env", "-i", "ls"])

    def test_unknown_or_missing_sudo_option_values_fail_closed(self):
        self.assert_rejected(["--not-a-sudo-option", "ls"])
        self.assert_rejected(["-u"])

    def test_pure_resolver_outputs_the_same_argv_without_a_wrapper(self):
        self.assert_argv(
            ["l", "a b"],
            [str(self.bin / "twig"), "-FU", "--almost-all", "-la", "a b"],
            helper=True,
        )


if __name__ == "__main__":
    unittest.main()
