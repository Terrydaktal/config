"""Offline tests. All writable directories and all keys belong to these fixtures."""

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import host
import mesh


class Deployment(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.private = self.base / "private"
        self.private.mkdir(mode=0o700)
        patch = mock.patch.multiple(
            mesh,
            BASE=self.base,
            PRIVATE=self.private,
            CA=self.base / "ca.crt",
            BLOCKED=self.private / "blocklist.json",
        )
        patch.start()
        self.addCleanup(patch.stop)
        self.d = mesh.settings(mesh.MESH / "network.example.json")

    def test_firewalls(self):
        files = mesh.render(self.d, set())
        desktop = yaml.safe_load(files["desktop/config.yml"])
        phone = yaml.safe_load(files["phone/london-network.yml"])
        self.assertEqual(
            desktop["firewall"]["inbound"],
            [
                {"proto": proto, "port": "any", "host": self.d["PHONE"]}
                for proto in ("icmp", "tcp", "udp")
            ],
        )
        self.assertEqual(
            phone["firewall"]["inbound"],
            [
                {"proto": "icmp", "port": "any", "host": self.d["DESKTOP"]},
                {"proto": "tcp", "port": 5555, "host": self.d["DESKTOP"]},
            ],
        )
        self.assertEqual(
            phone["relay"]["relays"], [self.d["LONDON_IP"], self.d["DALLAS_IP"]]
        )
        for group in ("london", "deployment"):
            server = yaml.safe_load(files[group + "/config.yml"])
            self.assertTrue(server["tun"]["disabled"])
            self.assertEqual(server["firewall"]["outbound"], [])
        self.assertTrue(all("${" not in line for line in files.values()))

    def test_hosts_preserve_unrelated_entries(self):
        records = mesh.render(self.d, set())["private/hosts"]
        old = (
            "127.0.0.1 localhost\n# Nebula personal mesh\n"
            + records
            + "192.0.2.10 test\n"
        )
        new = host.merge_hosts(old, records)
        self.assertEqual(host.merge_hosts(new, records), new)
        self.assertTrue(new.startswith("127.0.0.1 localhost\n"))
        self.assertTrue(new.endswith("192.0.2.10 test\n"))
        with self.assertRaises(ValueError):
            host.merge_hosts(old.replace("mobile.mesh", "someone.mesh"), records)

    def test_bad_fingerprints_rejected(self):
        for bad in ("abc", ["f" * 63], ["z" * 64], [42]):
            with self.assertRaises(ValueError):
                host.validate_hashes(bad)

    def test_no_accidental_unblock(self):
        path = "desktop/config.yml"
        mesh.publish(mesh.render(self.d, {"a" * 64}), [path])
        with self.assertRaises(ValueError):
            mesh.publish(mesh.render(self.d, set()), [path])
        self.assertEqual(host.blocklist((self.base / path).read_text()), {"a" * 64})

    def test_expiry_alert_and_blocked_skip(self):
        cert = {
            "fingerprint": "a" * 64,
            "details": {"notAfter": "2000-01-01T00:00:00Z"},
        }
        with (
            mock.patch.object(mesh, "cert_info", return_value=cert),
            mock.patch.object(host, "verified"),
            mock.patch.object(mesh, "run") as send,
            mock.patch.object(shutil, "which", return_value="notify-send"),
        ):
            self.assertFalse(mesh.expiry(self.d, set(), True))
            send.assert_called_once()
            send.reset_mock()
            self.assertTrue(mesh.expiry(self.d, {"a" * 64}, True))
            send.assert_not_called()

    def test_writes_are_atomic_private_and_idempotent(self):
        out = self.private / "hosts"
        self.assertTrue(host.save(out, b"first"))
        self.assertFalse(host.save(out, b"first"))
        self.assertTrue(host.save(out, b"second"))
        self.assertEqual(
            next(out.parent.glob(".hosts.before-*")).read_bytes(), b"first"
        )
        self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        link = self.private / "link"
        link.symlink_to(out)
        with self.assertRaises(ValueError):
            host.save(link, b"third")

    def test_archive_checksum_rejected(self):
        (self.base / "caddy.tar.gz").write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            host.releases(self.base, ["caddy"], True)
        self.assertFalse((self.base / "caddy").exists())

    def test_invalid_host_input(self):
        spec = self.private / "network.json"
        for name in ("any", "true", "any\ninvalid", self.d["DESKTOP"]):
            spec.write_text(json.dumps({**self.d, "PHONE": name}))
            with self.assertRaises(ValueError):
                mesh.settings(spec)

    def test_mobile_export_and_revoke_with_temporary_keys(self):
        tools = mesh.RELEASE
        if not (tools / "nebula-cert").exists():
            self.skipTest("Install pinned Nebula tools for integration tests")
        host.verified(tools / "nebula-cert")
        cert = tools / "nebula-cert"
        (self.base / "phone").mkdir()
        subprocess.run(
            [cert, "ca", "-name", "test", "-duration", "48h"], cwd=self.base, check=True
        )
        for name in ("mobile", "mobile-london"):
            subprocess.run(
                [
                    cert,
                    "sign",
                    "-name",
                    self.d["PHONE"],
                    "-networks",
                    self.d["PHONE_IP"] + "/24",
                    "-duration",
                    "1h",
                    "-out-crt",
                    "phone/" + name + ".crt",
                    "-out-key",
                    name + ".key",
                ],
                cwd=self.base,
                check=True,
            )
        legacy = mesh.cert_info(self.base / "phone/mobile.crt")["fingerprint"]
        files = mesh.render(self.d, {legacy})
        mesh.phone_export(self.d, files, self.base / "mobile-london.key")
        profile = next(self.private.glob("mobile-*.yml"))
        self.assertEqual(profile.stat().st_mode & 0o777, 0o600)
        self.assertEqual(host.blocklist(profile.read_text()), {legacy})
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            mesh.phone_export(self.d, files, self.base / "mobile.key")
        with mock.patch.object(mesh, "apply_target") as deploy:
            mesh.revoke(self.d, "phone", False)
            self.assertFalse(mesh.BLOCKED.exists())
            self.assertEqual(deploy.call_count, 3)
            deploy.reset_mock()
            deploy.side_effect = [None, OSError("fixture offline"), None]
            with self.assertRaisesRegex(ValueError, "Incomplete revocation"):
                mesh.revoke(self.d, "phone", True)
            self.assertEqual(len(mesh.blocked()), 2)
            self.assertIn(legacy, mesh.blocked())
            self.assertEqual(deploy.call_count, 3)
            for call in deploy.call_args_list:
                self.assertEqual(
                    host.blocklist(call.args[1]["desktop/config.yml"]), mesh.blocked()
                )

    def run(self, result=None):
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            return super().run(result)
