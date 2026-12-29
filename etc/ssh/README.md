# OpenSSH Server

Incoming SSH policy, separate from the user's outgoing client configuration.

```text
ssh/
|-- sshd_config.d/99-security.conf
`-- README.md
```

The drop-in enables public-key authentication and PAM, disables password and
keyboard-interactive authentication, and sets `PermitRootLogin prohibit-password`.
That root setting still permits qualifying public-key login; it does not ban
all root logins.

It stores authentication/startup limits, a 20-second login grace time, and
120-second client-alive probes with eight missed replies. TCP keepalive,
X11 forwarding, agent forwarding, and tunnel devices are disabled. The file
does not disable ordinary TCP port forwarding, which is distinct from
`PermitTunnel` and is used by the Krfb SSH-tunnel arrangement.

`bootstrap.sh` validates the drop-in, installs it at
`/etc/ssh/sshd_config.d/99-security.conf`, and validates the resulting sshd
configuration. It enables/starts the SSH service and then reloads it. Bootstrap
removes `20-cachyos-remote-admin.conf` only if it matches the known legacy installer
policy verbatim.
Other system SSH config/drop-ins can affect the final effective policy; this
file is not a complete dump of it. Incoming authorized keys and bootstrap
machine roles are documented in [`../../ssh`](../../ssh/README.md).

## CachyOS desktop

The desktop has two additional files outside the bootstrap procedure. Install
[`desktop-ssh.nft`](../nftables.d/desktop-ssh.nft) under `/etc/nftables.d/` and
[`20-desktop-firewall.conf`](../systemd/system/sshd.service.d/20-desktop-firewall.conf)
under `/etc/systemd/system/sshd.service.d/`. The systemd drop-in loads the
`inet desktop_ssh` table before each SSH daemon start. If loading fails,
systemd stops the startup. For a running daemon, apply the rules with
`nft -f /etc/nftables.d/desktop-ssh.nft` as root. Inspect counters with
`nft list table inet desktop_ssh`.

TCP 22 accepts loopback, the Nubia at `10.77.77.3` over `nebula0` to
`10.77.77.2`, and private IPv4 sources entering through `enp9s0` (including
routed sources). Other incoming SSH traffic is dropped. Review the addresses
and interface name before reusing this policy on another machine.
