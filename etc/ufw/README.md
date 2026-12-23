# UFW

Snapshots of the workstation's UFW enablement/logging state and user rules.

```text
ufw/
|-- ufw.conf
|-- user.rules
|-- user6.rules
`-- README.md
```

`ufw.conf` sets `ENABLED=yes` and `LOGLEVEL=low`. `user.rules` and
`user6.rules` contain the IPv4/IPv6 user chains: inbound TCP 22 and 9090 are
allowed and inbound TCP 5900 is denied. They do not contain all UFW defaults,
before/after rules, interface state, or every possible external firewall rule.

Bootstrap leaves UFW alone unless you select `--with-ufw`. That option
installs the files in `/etc/ufw/` and enables/starts UFW when available.
Verify the active policy separately; an already running firewall is not
explicitly reloaded. Use `--capture --with-ufw` to import readable files instead.

The loopback-only [Krfb user service](../../systemd/README.md) has its own
network restrictions for tunneled access. That unit's configuration is
separate from these saved UFW rules.
