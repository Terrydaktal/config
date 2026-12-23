#!/usr/bin/python3 -B
"""Manage a self-hosted Nebula mesh from its enrolled desktop."""

import argparse
import datetime as dt
import fcntl
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from string import Template

import host
import yaml
from host import require, run, save, sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MESH = ROOT / "nebula"
HOME = Path.home()
BASE = HOME / ".config/nebula-mesh"
PRIVATE = BASE / "private"
DATA = HOME / ".local/share/nebula-mesh"
RELEASE = DATA / "releases"
USER_UNITS = HOME / ".config/systemd/user"
ALIASES = {
    "install-nebula": "install",
    "nebula-status": "status",
    "nebula-check-expiry": "expiry",
    "nebula-revoke": "revoke",
    "deploy-lighthouse": "deploy",
}
TARGETS = {"desktop": "desktop", "london": "london", "dallas": "deployment"}
CA = BASE / "authority/ca.crt"
BLOCKED = PRIVATE / "blocklist.json"


def settings(path):
    d = json.loads(path.read_text())
    require(
        d.keys() == json.loads((MESH / "network.example.json").read_text()).keys(),
        "Compare settings with network.example.json",
    )
    names = [d[k.upper()] for k in (*TARGETS, "phone")] + d["PEERS"]
    require(
        len(set(names)) == len(names)
        and all(
            re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", v)
            and v.lower() != "any"
            and yaml.safe_load(v) == v
            for v in names
        ),
        "Invalid or duplicate device names",
    )
    require(
        len({d[k.upper() + "_IP"] for k in (*TARGETS, "phone")}) == 4,
        "Duplicate mesh IP",
    )
    for k, v in d.items():
        require(k == "PEERS" or isinstance(v, str), "Expected text for " + k)
        if k.endswith(("_IP", "_ADDR", "_LAN")):
            ipaddress.IPv4Address(v)
        if k in ("LAN1", "LAN2"):
            ipaddress.IPv4Network(v)
        if k in ("ETH", "WIFI"):
            require(re.fullmatch(r"[A-Za-z0-9_.-]+", v), "Invalid interface")
    require(re.fullmatch(r"/home/[A-Za-z0-9_-]+", d["VPS_HOME"]), "Invalid remote home")
    return d


def blocked():
    return (
        host.validate_hashes(json.loads(BLOCKED.read_text()))
        if BLOCKED.exists()
        else set()
    )


def render(d, denied):
    def template(path, **extra):
        text = Template((ROOT / path).read_text()).substitute(d, **extra)
        if denied and path.endswith(".yml.in"):
            lines = "  blocklist:\n" + "".join(f'    - "{x}"\n' for x in sorted(denied))
            text = "pki:\n" + lines + text.removeprefix("pki:\n")
        return text

    files = {
        "desktop/config.yml": template("etc/nebula/config.yml.in"),
        "desktop/nebula-mesh.service": (
            ROOT / "etc/systemd/system/nebula-mesh.service"
        ).read_text(),
        "phone/london-network.yml": template("nebula/phone/phone.yml.in"),
        "https/Caddyfile": template("nebula/https/Caddyfile.in"),
        "private/hosts": template("nebula/hosts.in"),
    }
    for target in ("london", "dallas"):
        group = TARGETS[target]
        files[group + "/config.yml"] = template(
            "nebula/vps/lighthouse.yml.in", NODE=d[target.upper()]
        )
        files[group + "/nebula-lighthouse.service"] = (
            MESH / "vps/nebula-lighthouse.service"
        ).read_text()
    for peer in d["PEERS"]:
        files[f"pending/{peer}.yml"] = template(
            "nebula/templates/peer.yml.in", NODE=peer
        )
    for path, text in files.items():
        if path.endswith(".yml"):
            doc = yaml.safe_load(text)
            require(
                doc["firewall"] and host.blocklist(text) == denied,
                "Invalid rendered policy",
            )
    return files


def cert_files(d):
    inventory = {"ca": CA}
    for t, group in TARGETS.items():
        inventory[t] = BASE / group / (d[t.upper()] + ".crt")
    phone = BASE / "phone"
    inventory["phone"] = phone / (d["PHONE"] + "-london.crt")
    old = phone / (d["PHONE"] + ".crt")
    if old.exists():
        inventory["legacy"] = old
    return inventory


def cert_info(path):
    raw = subprocess.check_output(
        [RELEASE / "nebula-cert", "print", "-json", "-path", path]
    )
    records = json.loads(raw)
    require(len(records) == 1, f"Expected one certificate in {path}")
    return records[0]


def check_cert(d, target, path):
    owner = "phone" if target == "legacy" else target
    info = cert_info(path)
    details = info["details"]
    require(
        details["name"] == d[owner.upper()] and not details["isCa"],
        f"Wrong identity in {path}",
    )
    require(
        any(
            ipaddress.ip_interface(s).ip
            == ipaddress.ip_address(d[owner.upper() + "_IP"])
            for s in details["networks"]
        ),
        f"Wrong address in {path}",
    )
    run([RELEASE / "nebula-cert", "verify", "-ca", CA, "-crt", path])
    return info


def expiry(d, denied, notify=False):
    now = dt.datetime.now(dt.UTC)
    alerts = []
    failed = False
    host.verified(RELEASE / "nebula-cert")
    for role, path in cert_files(d).items():
        try:
            cert = cert_info(path)
            end = dt.datetime.fromisoformat(cert["details"]["notAfter"])
            days = (end - now).days
            revoked = cert["fingerprint"] in denied
            label = "blocked" if revoked else f"{days} days"
            print(f"{role:9} {end:%Y-%m-%d %H:%M UTC}  {label}")
            if not revoked and days <= 90:
                alerts.append(f"{role} expires {end:%Y-%m-%d} ({days} days)")
                failed |= end <= now
        except (OSError, ValueError, subprocess.CalledProcessError, KeyError) as e:
            alerts.append(f"{role} certificate unreadable")
            print(role, e, file=sys.stderr)
            failed = True
    if alerts:
        print("\n".join(alerts))
        if notify and shutil.which("notify-send"):
            run(
                [
                    "notify-send",
                    "-u",
                    "critical" if failed else "normal",
                    "Nebula certificate maintenance",
                    "\n".join(alerts),
                ]
            )
    return not failed


def ping(d):
    ok = True
    for name in ("LONDON", "DALLAS"):
        result = subprocess.run(
            [
                "ping",
                "-n",
                "-I",
                "nebula0",
                "-c",
                "2",
                "-i",
                "0.3",
                "-W",
                "2",
                d[name + "_IP"],
            ],
            capture_output=True,
            check=False,
        )
        print(name, "reachable" if result.returncode == 0 else "unreachable")
        ok &= result.returncode == 0
    return ok


def publish(files, paths):
    for name in paths:
        path = BASE / name
        if path.exists() and name.endswith(".yml"):
            require(
                host.blocklist(path.read_bytes()) <= host.blocklist(files[name]),
                f"Refusing to drop blocklist from {path}",
            )
        save(path, files[name].encode())


def apply_target(d, files, target, apply, revoke=False):
    group = TARGETS[target]
    key = group + "/config.yml"
    node = d[target.upper()]
    path = cert_files(d)[target]
    info = check_cert(d, target, path)
    require(info["fingerprint"] not in host.blocklist(files[key]), "Target is revoked")
    unit = group + (
        "/nebula-mesh.service" if target == "desktop" else "/nebula-lighthouse.service"
    )
    req = {
        "target": target,
        "apply": apply,
        "node": node,
        "config": files[key],
        "revoke": revoke,
        "expected": sha((BASE / key).read_bytes()) if (BASE / key).exists() else "",
        "unit": files[unit],
        "certs": {
            "ca.crt": sha(CA.read_bytes()),
            node + ".crt": sha(path.read_bytes()),
        },
    }
    if target == "desktop":
        req.update(source=str(RELEASE), hosts=files["private/hosts"])
        run(
            ["sudo", "--", "/usr/bin/python3", "-I", HERE / "host.py"],
            input=json.dumps(req),
            text=True,
        )
    else:
        req["home"] = d["VPS_HOME"]
        script = "__name__ = 'host'\n" + (HERE / "host.py").read_text()
        script += "\napply_host(" + repr(req) + ")\n"
        run(
            [
                "ssh",
                "-T",
                "-o",
                "BatchMode=yes",
                "-o",
                "StrictHostKeyChecking=yes",
                "-o",
                "ConnectTimeout=8",
                node,
                "/usr/bin/python3 -I -",
            ],
            input=script,
            text=True,
            timeout=150,
        )
    if apply:
        publish(files, [key, unit])


def link(src, dst):
    if dst.is_symlink() and dst.resolve() == src.resolve():
        return
    require(
        not dst.is_symlink() and not dst.exists(),
        f"Existing path {dst} is not managed by this installer",
    )
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.symlink_to(src)


def desktop(d, files, apply):
    host.releases(RELEASE, ["nebula", "caddy"], apply)
    with tempfile.TemporaryDirectory() as temp:
        candidate = Path(temp) / "Caddyfile"
        candidate.write_text(files["https/Caddyfile"])
        run(
            [
                RELEASE / "caddy",
                "validate",
                "--config",
                candidate,
                "--adapter",
                "caddyfile",
            ],
            env=dict(os.environ, XDG_DATA_HOME=temp, XDG_CONFIG_HOME=temp),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    links = {name: HERE / "mesh.py" for name in ["nebula-admin", *ALIASES]}
    links.update({name: RELEASE / name for name in ("nebula", "nebula-cert")})
    for name, src in links.items():
        dst = HOME / ".local/bin" / name
        require(
            not os.path.lexists(dst)
            or (dst.is_symlink() and dst.resolve() == src.resolve()),
            f"Conflicting link: {dst}",
        )
    apply_target(d, files, "desktop", apply)
    if not apply:
        return
    for name, src in links.items():
        link(src, HOME / ".local/bin" / name)
    config = "https/Caddyfile"
    changed = (
        not (BASE / config).exists() or (BASE / config).read_text() != files[config]
    )
    publish(
        files,
        [
            k
            for k in files
            if k.startswith(("https/", "private/", "pending/", "phone/"))
        ],
    )
    for unit in (
        "nebula-https.service",
        "nebula-expiry.service",
        "nebula-expiry.timer",
    ):
        changed_unit = save(
            USER_UNITS / unit, (ROOT / "systemd/user" / unit).read_bytes()
        )
        changed |= unit == "nebula-https.service" and changed_unit
    run(["systemctl", "--user", "daemon-reload"])
    run(
        [
            "systemctl",
            "--user",
            "enable",
            "--now",
            "nebula-expiry.timer",
            "nebula-https.service",
        ]
    )
    if changed:
        run(["systemctl", "--user", "restart", "nebula-https.service"])
    run(
        [
            "systemctl",
            "--user",
            "is-active",
            "--quiet",
            "nebula-https.service",
            "nebula-expiry.timer",
        ]
    )
    root = DATA / "https/caddy/pki/authorities/local/root.crt"
    if root.exists():
        save(BASE / "https/nebula-https-root.crt", root.read_bytes())
    healthy = expiry(d, blocked())
    require(ping(d) and healthy, "Check connectivity or certificate inventory")


def revoke(d, role, apply):
    inventory = cert_files(d)
    targets = ["phone", "legacy"] if role == "phone" else [role]
    require(role in inventory, "Missing certificate")
    denied = blocked()
    for name in targets:
        if name in inventory:
            fingerprint = check_cert(d, name, inventory[name])["fingerprint"]
            print("Block", name, fingerprint)
            denied.add(fingerprint)
    files = render(d, denied)
    if apply:
        save(BLOCKED, (json.dumps(sorted(denied), indent=2) + "\n").encode())
    failures = []
    for target in TARGETS:
        if target == role:
            continue
        try:
            apply_target(d, files, target, apply, revoke=True)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            print(target, "FAILED", e, file=sys.stderr)
            failures.append(target)
    if apply:
        publish(files, [p for p in files if p.startswith(("pending/", "phone/"))])
    if role != "phone":
        print(
            "Manual follow-up: replace the phone configuration and verify its blocklist. Update any other enrolled devices separately."
        )
    require(not failures, "Incomplete revocation. Retry for " + ", ".join(failures))
    if apply:
        print(
            "Verified updated configurations and active services on all managed targets."
        )


def phone_export(d, files, private_key):
    require(
        private_key.is_absolute()
        and private_key.is_file()
        and not private_key.is_symlink(),
        "Supply an absolute private phone key path",
    )
    require(
        not private_key.stat().st_mode & 0o077,
        "Restrict phone key permissions to the owner",
    )
    certificate = cert_files(d)["phone"]
    info = check_cert(d, "phone", certificate)
    require(info["fingerprint"] not in blocked(), "Phone certificate is revoked")
    require(
        private_key.read_bytes().startswith(b"-----BEGIN NEBULA ")
        and b"PRIVATE KEY-----" in private_key.read_bytes().splitlines()[0],
        "Expected a Nebula device key",
    )
    doc = yaml.safe_load(files["phone/london-network.yml"])
    doc.setdefault("pki", {}).update(
        ca=CA.read_text(), cert=certificate.read_text(), key=private_key.read_text()
    )
    data = yaml.safe_dump(doc, sort_keys=False).encode()
    host.verified(RELEASE / "nebula")
    host.validate(RELEASE / "nebula", data, PRIVATE)
    with tempfile.NamedTemporaryFile(
        dir=PRIVATE, prefix="mobile-", suffix=".yml", delete=False
    ) as out:
        out.write(data)
    print(
        "Private profile contains key material. Remove after secure import:", out.name
    )


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="cmd", required=True)
    for name in ("install", "deploy", "revoke"):
        cmd = subs.add_parser(name)
        if name == "deploy":
            cmd.add_argument("target", choices=["london", "dallas", "both"])
        if name == "revoke":
            cmd.add_argument("target", choices=["phone", "legacy", "london", "dallas"])
        cmd.add_argument(
            "--apply",
            action="store_true",
            help="write changes after validation (default checks only)",
        )
    subs.add_parser("expiry").add_argument("--notify", action="store_true")
    subs.add_parser("status")
    subs.add_parser("export-phone").add_argument("--key", required=True, type=Path)
    alias = ALIASES.get(Path(sys.argv[0]).name)
    a = parser.parse_args(([alias] if alias else []) + sys.argv[1:])
    require(os.geteuid() != 0, "Run as the workstation user")
    require(
        PRIVATE.is_dir()
        and not PRIVATE.is_symlink()
        and PRIVATE.stat().st_mode & 0o077 == 0,
        f"Create {PRIVATE} with mode 0700 and provision network.json",
    )
    d = settings(PRIVATE / "network.json")
    if a.cmd == "expiry":
        return not expiry(d, blocked(), a.notify)
    with (PRIVATE / "operation.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        denied = blocked()
        if a.cmd == "status":
            ok = expiry(d, denied)
            for cmd in (
                ["systemctl", "is-active", "nebula-mesh"],
                [
                    "systemctl",
                    "--user",
                    "is-active",
                    "nebula-https",
                    "nebula-expiry.timer",
                ],
            ):
                print(" ".join(cmd), flush=True)
                ok &= subprocess.run(cmd, check=False).returncode == 0
            return not (ping(d) and ok)
        if hasattr(a, "apply") and not a.apply:
            print("CHECK ONLY. Pass --apply to deploy.", flush=True)
        files = render(d, denied)
        if a.cmd == "install":
            desktop(d, files, a.apply)
        else:
            host.verified(RELEASE / "nebula-cert")
            if a.cmd == "export-phone":
                phone_export(d, files, a.key)
            if a.cmd == "deploy":
                for target in (
                    ["london", "dallas"] if a.target == "both" else [a.target]
                ):
                    apply_target(d, files, target, a.apply)
            if a.cmd == "revoke":
                revoke(d, a.target, a.apply)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        ValueError,
        OSError,
        subprocess.SubprocessError,
        yaml.YAMLError,
        KeyError,
    ) as e:
        sys.exit(f"Nebula operation failed: {e}")
