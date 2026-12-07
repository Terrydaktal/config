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
