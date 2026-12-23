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
|-- pacman.conf                         Package hold and CachyOS repositories
|-- ssh/sshd_config.d/99-security.conf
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
| `iw-regdomain`, cfg80211 modprobe config, mkinitcpio wireless fragment | Uses the repository copies when present, seeds a missing copy from the live file, and restores the files to `/etc`. Ensures `wireless-regdb` and later rebuilds initramfs. |
| SSH `99-security.conf` | Validates and installs the repository policy, checks the resulting configuration, enables/starts sshd, and reloads it. |
| NetworkManager `20-connectivity.conf` | Copies the active system file into the repository; does not restore it from here. |
| udev rules and monitor helper | Copies active files into the repository; does not install them from here. |
| NVIDIA power-limit unit | Copies the active unit into the repository and enables the existing system service without starting it immediately. |
| UFW files | Copies active state/rules into the repository and enables/starts UFW; does not restore these saved rule files. |
| `pacman.conf` | Manual snapshot; bootstrap neither refreshes it from the system nor deploys it. Package commands use the live configuration. |
| iwd, NetworkManager `30`/`40`, `conf.d/wireless-regdom`, `modules-load.d/uinput.conf` | Tracked here but not currently deployed by bootstrap. |

Review machine paths, UID, hardware limits, network access, and existing live
files before provisioning. The full bootstrap has privileged effects beyond
these files, including package installation and DKMS verification. User-service
definitions belong in [`../systemd/user`](../systemd/README.md), not here.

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
