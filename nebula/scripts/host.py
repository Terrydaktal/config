"""Self-contained host operations. Runs locally or over an authenticated SSH session."""

import hashlib
import io
import ipaddress
import json
import os
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

import yaml

NEBULA = "v1.12.0"
PACKAGES = {
    "nebula": (
        "https://github.com/slackhq/nebula/releases/download/v1.12.0/nebula-linux-amd64.tar.gz",
        "44bf6ae565cf7e5391ca49e8c5f9e3b825755c385eacf79a1f0d28a0b7d3fe51",
        ("nebula", "nebula-cert"),
    ),
    "caddy": (
        "https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz",
        "5b8cb7faf8726a2028ad96a66e54e6e81e8f361bc6175e5d22bbd997cc5177fb",
        ("caddy",),
    ),
}
DIGEST = {
    "nebula": "52639c7003d6f431ab747e30a234c3810841e1fa8d5d8c571a3b7ae6445e22a0",
    "nebula-cert": "1def0b8f637e0012bba6bb4478e857cb65ae060c04de7ea4247670a8ed17cdd6",
    "caddy": "a563843e11cbce39c557bd429ebb787d56f49d51d9bbb3292cd9b36b37a60cdf",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified(path):
    data = path.read_bytes()
    require(sha(data) == DIGEST[path.name], f"Unexpected binary checksum: {path}")
    return data


def save(path, data, mode=0o600):
    """Atomic replacement in the destination directory with a private rollback copy."""
    require(not path.is_symlink(), f"Refusing to replace symlink {path}")
    old = path.read_bytes() if path.exists() else None
    if data == old:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    if old is not None:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=f".{path.name}.before-", delete=False
        ) as f:
            f.write(old)
            os.fchmod(f.fileno(), path.stat().st_mode & 0o700)
            print("Backup", f.name, flush=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        os.fchmod(f.fileno(), mode)
    temp = Path(f.name)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return True


def releases(directory, packages, apply):
    require(
        platform.machine() == "x86_64" and sys.platform == "linux",
        "Pinned builds require Linux amd64",
    )
    for pkg in packages:
        url, checksum, names = PACKAGES[pkg]
        missing = []
        for name in names:
            path = directory / name
            if path.exists():
                verified(path)
                require(
                    os.access(path, os.X_OK), f"Missing execute permission on {path}"
                )
            else:
                missing.append(name)
        if missing:
            require(
                apply,
                f"Missing {missing} under {directory}. Apply to fetch pinned builds.",
            )
            archive = directory / (
                "caddy.tar.gz" if pkg == "caddy" else url.split("/")[-1]
            )
            if archive.exists():
                data = archive.read_bytes()
            else:
                with urllib.request.urlopen(url, timeout=60) as response:
                    data = response.read(80 * 1024**2)
            require(sha(data) == checksum, f"Archive checksum failed for {pkg}")
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                for name in missing:
                    item = tar.getmember(name)
                    require(item.isfile(), "Unexpected archive entry")
                    binary = tar.extractfile(item).read()
                    require(
                        sha(binary) == DIGEST[name],
                        f"Binary checksum failed for {name}",
                    )
                    save(directory / name, binary, 0o700)


def validate_hashes(values):
    require(
        isinstance(values, list)
        and all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in values),
        "Invalid certificate blocklist",
    )
    return set(values)


def blocklist(text):
    return validate_hashes(yaml.safe_load(text).get("pki", {}).get("blocklist", []))


def merge_hosts(old, records):
    start, end = "# Nebula personal mesh", "# End Nebula personal mesh"
    lines = old.splitlines()
    require(
        lines.count(start) <= 1 and lines.count(end) <= 1,
        "Duplicate Nebula hosts markers",
    )
    for line in records.splitlines():
        ip, name = line.split()
        ipaddress.IPv4Address(ip)
        require(re.fullmatch(r"[a-zA-Z0-9_-]+\.mesh", name), "Invalid hosts entry")
    block = [start, *records.splitlines(), end]
    if start not in lines:
        require(end not in lines, "Unmatched hosts end marker")
        return old.rstrip("\n") + "\n\n" + "\n".join(block) + "\n"
    first = lines.index(start)
    if end in lines:
        last = lines.index(end)
        require(last > first, "Reversed hosts markers")
    else:
        # Original installation had no closing marker. Only adopt matching data.
        last = first + len(records.splitlines())
        require(
            lines[first + 1 : last + 1] == records.splitlines(),
            "Check the legacy /etc/hosts entries before migration",
        )
    return "\n".join(lines[:first] + block + lines[last + 1 :]) + "\n"


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def validate(binary, configuration, directory):
    with tempfile.NamedTemporaryFile(dir=directory, suffix=".yml") as f:
        f.write(configuration)
        f.flush()
        run(
            [binary, "-test", "-config", f.name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def apply_host(req):
    os.umask(0o077)
    system = req["target"] == "desktop"
    apply = req["apply"]
    home = Path.home()
    require(
        system == (os.geteuid() == 0),
        "Use root on the desktop and a non-root account on relays",
    )
    folder = Path("/etc/nebula") if system else home / ".config/nebula"
    service = "nebula-mesh.service" if system else "nebula-lighthouse.service"
    ctl = ["systemctl"] if system else ["systemctl", "--user"]
    unit = (
        Path("/etc/systemd/system") if system else home / ".config/systemd/user"
    ) / service
    config = folder / "config.yml"
    binary = (
        Path("/usr/local/lib/nebula-mesh/nebula")
        if system
        else home / ".local/share/nebula" / NEBULA / "nebula"
    )
    node = req["node"]
    require(re.fullmatch("[A-Za-z0-9_-]+", node), "Invalid node")
    require(
        set(req["certs"]) == {"ca.crt", node + ".crt"}, "Missing certificate hashes"
    )
    for name, digest in req["certs"].items():
        require(
            sha((folder / name).read_bytes()) == digest,
            f"Certificate mismatch on {node}: {name}",
        )
    key = folder / (node + ".key")
    require(
        key.is_file() and not key.is_symlink() and key.stat().st_mode & 0o077 == 0,
        f"Check private key and permissions: {key}",
    )
    if not system:
        require(str(home) == req["home"], "Unexpected SSH home directory")
        releases(binary.parent, ["nebula"], apply)
    data = req["config"].encode()
    current = config.read_bytes() if config.exists() else b""
    if current and current != data:
        require(
            blocklist(current) <= blocklist(data),
            "Refusing to remove blocked fingerprints",
        )
        require(
            sha(current) == req["expected"],
            f"Live config differs from saved copy on {node}. Reconcile before deployment.",
        )
    if req["revoke"]:
        require(current, "Refusing to revoke on an unconfigured host")
        old, new = yaml.safe_load(current), yaml.safe_load(data)
        for doc in (old, new):
            doc["pki"].pop("blocklist", None)
        require(old == new, "Revocation must not change unrelated settings")
    if system and not binary.exists() and apply and not req["revoke"]:
        save(binary, verified(Path(req["source"]) / "nebula"), 0o755)
    verified(binary)
    validate(binary, data, folder)
    changes = {config: (data, 0o600)}
    if not req["revoke"]:
        changes[unit] = (req["unit"].encode(), 0o644 if system else 0o600)
        if system:
            hosts = Path("/etc/hosts")
            changes[hosts] = (
                merge_hosts(hosts.read_text(), req["hosts"]).encode(),
                0o644,
            )
    changed = [
        p
        for p, (content, _) in changes.items()
        if not p.exists() or p.read_bytes() != content
    ]
    print(
        node,
        "validated",
        "change " + ", ".join(map(str, changed)) if changed else "unchanged",
        flush=True,
    )
    if not apply:
        return
    for p in changed:
        save(p, *changes[p])
    if unit in changed:
        run(ctl + ["daemon-reload"])
    if not req["revoke"]:
        run(ctl + ["enable", service])
    if config in changed or unit in changed or req["revoke"]:
        # Exact candidate passed -test. Restarting closes even established revoked tunnels.
        run(ctl + ["restart", service])
        time.sleep(1)
    else:
        run(ctl + ["start", service])
    run(ctl + ["is-active", "--quiet", service])
    require(config.read_bytes() == data, "Post-install config mismatch")
    if not system:
        linger = subprocess.check_output(
            ["loginctl", "show-user", str(os.getuid()), "-p", "Linger", "--value"],
            text=True,
        )
        require(linger.strip() == "yes", "Enable lingering for the relay account")


if __name__ == "__main__":
    apply_host(json.load(sys.stdin))
