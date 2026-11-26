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

The corresponding system paths are `/etc/ufw/`. Bootstrap copies the live
files into this directory and enables/starts UFW; it does not restore these
snapshots to `/etc`. Do not treat a checkout as an applied firewall policy.

The loopback-only [Krfb user service](../../systemd/README.md) has its own
network restrictions for tunneled access. That unit's configuration is
separate from these saved UFW rules.
