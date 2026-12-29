# Machine-Wide Configuration

System configuration whose paths mirror `/etc`, plus the monitor-change
helper installed in `/usr/local/bin`. Files here have different provisioning
rules; this directory is not restored wholesale by bootstrap.

The [optional Nebula installer](../nebula/README.md) renders `nebula/config.yml.in` to a root-owned configuration and installs `systemd/system/nebula-mesh.service`. Device credentials stay on their hosts.

```text
etc/
|-- NetworkManager/conf.d/              Connectivity and Wi-Fi backend/power
|-- iwd/main.conf                       Wi-Fi scan/power preferences
|-- iw-regdomain                        GB regulatory domain
|-- conf.d/wireless-regdom              Additional regulatory configuration
|-- modprobe.d/cfg80211-regdom.conf
|-- mkinitcpio.conf.d/20-wireless-regdb.conf
|-- modules-load.d/uinput.conf
|-- nftables.d/desktop-input.nft        CachyOS inbound firewall
|-- pacman.conf                         Package hold and CachyOS repositories
|-- ssh/sshd_config.d/99-security.conf
|-- systemd/system/desktop-input-firewall.service
|-- systemd/system/nvidia-power-limit.service
|-- udev/kwin-monitor-change-reinit
|-- udev/rules.d/
|   |-- 99-hdd-scheduler.rules
|   |-- 99-kwin-reinit-on-hotplug.rules
|   |-- 99-rapl.rules
|   `-- 99-xremap.rules
|-- ufw/                                Firewall state and IPv4/IPv6 rules
`-- README.md
```

## Bootstrap Behavior

| Files | What `bootstrap.sh` actually does |
| --- | --- |
| `iw-regdomain`, cfg80211 modprobe config, mkinitcpio wireless fragment | Installs repository copies, ensures `wireless-regdb` and later rebuilds initramfs. |
| SSH `99-security.conf` | Validates and installs the repository policy, checks the resulting configuration, enables/starts sshd, and reloads it. |
| NetworkManager drop-ins, iwd, `conf.d/wireless-regdom` | `--with-network` installs these files without restarting networking or installing iwd. |
| udev rules and monitor helper | Installs the rules and executable helper, then reloads the rules without triggering devices. |
| `modules-load.d/uinput.conf`, Ananicy rules | Installs both files without loading modules or restarting Ananicy. |
| NVIDIA power-limit unit | Installs the unit and enables it without starting it immediately. |
| UFW files | `--with-ufw` installs the saved files and enables/starts UFW if available. No explicit reload of active rules. |
| `pacman.conf` | Manual snapshot; bootstrap neither refreshes it from the system nor deploys it. Package commands use the live configuration. |

Use `--dry-run` to preview. Only `--capture` imports readable regular files
from this list, excluding SSH, the executable helper and pacman. The same
network and firewall flags select optional files for capture.

Review machine paths, UID, hardware limits, network access, and existing live
files before provisioning. The full bootstrap has privileged effects beyond
these files, including package installation and DKMS verification. User-service
definitions belong in [`../systemd/user`](../systemd/README.md), not here.

## Desktop inbound firewall

On CachyOS, [desktop-input-firewall.service](systemd/system/desktop-input-firewall.service)
loads [desktop-input.nft](nftables.d/desktop-input.nft) before networking.
These two files are deployed separately from bootstrap at the matching paths
under `/etc`. The desktop uses this service with UFW and the distribution's
stock nftables service disabled.

The `inet desktop_input` table handles host input only. Loopback, replies and
traffic permitted by Nebula on `nebula0` pass this filter. The separate
[SSH](ssh/README.md), application and VM filters can still block a connection.
The policy drops other unsolicited traffic, including traffic from `tailscale0`,
except for the following.

- Ethernet and Wi-Fi allow Nebula transport on IPv4 UDP 4242, MeshCentral on
  TCP 34566, address configuration, ICMP diagnostics and multicast discovery.
- Ethernet also allows emergency SSH from RFC 1918 source addresses.
- The default libvirt bridge allows guest DHCP and DNS to the bridge resolver.

Review the interface names, bridge address and MeshCentral exception on any
new machine. For changes, update the installed copy, check it with
`nft -c -f /etc/nftables.d/desktop-input.nft` and run
`systemctl reload desktop-input-firewall.service` as root. Check the rules
and counters with `nft list table inet desktop_input`. Reloading replaces only
this table and resets its counters. Stopping the service leaves the rules in
place. To roll back only this policy, disable the service and remove only
`inet desktop_input` with `nft destroy table inet desktop_input`.

## Pacman Snapshot

[`pacman.conf`](pacman.conf) records this workstation's `/etc/pacman.conf`.
`IgnorePkg = coolercontrol coolercontrold` keeps the currently installed versions
of both packages out of routine upgrades; it does not install a specific version
or build the [local fan-control driver](../packages/asrock-nct6683-dkms-git/README.md).
The `cachyos-znver4`, `cachyos-core-znver4`, and `cachyos-extra-znver4` entries
all include `/etc/pacman.d/cachyos-v4-mirrorlist`, which is not stored here.
Review the architecture, live mirror files, and existing package policy before
using this snapshot on another installation.

## Input And Hardware Files

`modules-load.d/uinput.conf` contains `uinput` so the kernel creates the
virtual-input interface at boot. It belongs at `/etc/modules-load.d/uinput.conf`
when deliberately deployed. The file is useful across kernel updates because
the input stack needs the module independently of which event numbers are
assigned. It does not grant permissions or start ydotool/xremap by itself.

`99-xremap.rules` gives `/dev/uinput` group `input` and mode 0660. Physical
input-device access still needs the appropriate permissions; this rule alone
does not grant access to every `/dev/input/event*`. Both raw input access and
virtual input injection are sensitive permissions.

`99-hdd-scheduler.rules` selects `mq-deadline` for rotational disks matching `sd[a-z]`.
`99-rapl.rules` makes matching RAPL energy counters readable by monitoring
tools. `nvidia-power-limit.service` is a oneshot system service that runs
`nvidia-smi -pl 123` after `nvidia-persistenced.service`; 123 W is this machine's
stored limit, not a value to apply to every GPU.

## Monitor And Network Components

`99-kwin-reinit-on-hotplug.rules` starts the monitor helper for DRM hotplug
events. The helper compares stable output fingerprints with a cached value
and requests KWin compositor reinitialization only after a change. It uses
this workstation's UID 1000, home, runtime, and display values. See
[Wayland](../wayland/README.md) for the precise pipeline and first-run behavior.

[NetworkManager](NetworkManager/README.md), [iwd](iwd/README.md),
[SSH server](ssh/README.md), and [UFW](ufw/README.md) document their own files.
The regulatory files select GB; deployment must match the machine's actual
location. The initramfs fragment makes the regulatory database/signature and
domain configuration available early in boot.
