# Personal Nebula mesh

Run `nebula-admin` to list the available commands. Use `nebula-admin status` to check the desktop, configured relays and lighthouses, and the expiry dates of the saved certificates. Run `nebula-admin install` to preview desktop changes. Only `--apply` writes an installation, deployment or revocation. The two bootstrap flags below apply the desktop installation immediately.

## Project structure

```text
config/
├── bootstrap.sh
├── etc/
│   ├── nebula/config.yml.in
│   └── systemd/system/
│       ├── nebula-mesh.service
│       ├── nebula-jumbo.service
│       └── nebula-jumbo.service.d/privsep.conf
├── systemd/user/
│   ├── nebula-expiry.service
│   └── nebula-expiry.timer
└── nebula/
    ├── hosts.in
    ├── network.example.json
    ├── phone/phone.yml.in
    ├── templates/peer.yml.in
    └── vps/
        ├── lighthouse.yml.in
        ├── nebula-lighthouse.service
        ├── vnstat.conf.in
        └── vnstat.service
```

- Restore `~/Dev/nebula-admin/` alongside `~/Dev/config/` before using either Nebula bootstrap option. The installer links `~/.local/bin/nebula-admin` to `~/Dev/nebula-admin/scripts/mesh.py`. Keep both directories in place. The software project includes the deployment helper, reporting module, benchmark tools and tests.
- The system unit reads `/etc/nebula/config.yml`. The expiry timer activates a separate user service daily around 09:00 local time. The relay unit runs a lighthouse with packet forwarding enabled and the tunnel interface disabled.

## Private inputs and recovery

These templates assume a Linux amd64 desktop with systemd, OpenSSH, sudo, iputils, Python 3.11 or later with PyYAML installed for `/usr/bin/python3`, and optionally `notify-send` for desktop notifications. Relays need systemd user services, login lingering and Python with PyYAML. Review changes to the installer and units before running them.

1. Restore the private inventory under `~/.config/nebula-mesh` from a trusted backup. Keep the directory and its `private` subdirectory mode 0700. Use `network.example.json` as the schema for `private/network.json` (mode 0600). Replace all examples with the enrolled certificate names, IPv4 addresses, local interfaces, preferred networks and remote home. The two relay names must resolve through the SSH client configuration. Both relays use the same remote home path. The list `PEERS` only generates pending templates.
2. Restore `private/blocklist.json` if any fingerprints have been revoked. Losing that list can reauthorise old credentials on a rebuilt machine. Keep the following public certificate copies current in the inventory. Each certificate name stands for the corresponding value in the private JSON.

   | Inventory path | Contents |
   | --- | --- |
   | `authority/ca.crt` | Trusted public CA |
   | `desktop/<DESKTOP>.crt` | Desktop certificate |
   | `london/<LONDON>.crt` | First relay certificate |
   | `deployment/<DALLAS>.crt` | Second relay certificate |
   | `phone/<PHONE>-flint.crt` | Current phone certificate after migration |
   | `phone/<PHONE>-london.crt` | Prior phone certificate, used as current if the Flint certificate is absent |
   | `phone/<PHONE>.crt` | Legacy phone certificate, if issued |

3. Provision `ca.crt`, `<name>.crt` and the matching `<name>.key` on each host. Use root-owned `/etc/nebula` on the desktop and `~/.config/nebula` on each relay. Use 0600 for owner-only keys. For the optional privilege-separated Linux service, follow `~/repos/nebula-privsep/README.md` before starting the service. Restore its two programs and service overrides separately. Use root:nebula 0750 for the system config directory and root:nebula 0640 for its active YAML, node key and certificates. Reserve the group for the service and wired monitor. If credentials are lost, issue replacements with the existing CA and revoke the missing credentials. The installer never creates a CA, rotates keys or copies device keys between hosts.
4. Restore SSH authentication and verify each relay's host key independently. Set up lingering for the relay account and permit inbound UDP 4242 in the VPS and provider firewalls. Preserve your management SSH access. Deployment leaves those firewall policies alone.
5. From `~/Dev/config`, run the dedicated bootstrap command. Use the combined flag only during a full workstation migration.

```bash
./bootstrap.sh --nebula-only
# Alternatively, during a full workstation migration
./bootstrap.sh --with-nebula
```

The normal bootstrap skips Nebula. The dedicated stage verifies or downloads pinned [Nebula 1.12.0](https://github.com/slackhq/nebula/releases/tag/v1.12.0) binaries. It checks the archive and executable hashes, validates configurations, installs the root-owned desktop files, updates the managed section of `/etc/hosts`, enables the expiry timer and checks connectivity. The release cache is `~/.local/share/nebula-mesh/releases`. An unexpected checksum stops installation. A preview requires provisioned binaries.

If both relays are being restored, the desktop's final ping check can fail until the relays are deployed. Run the following after their credentials and SSH access are ready.

```bash
nebula-admin deploy both --apply
nebula-admin status
```

`nebula-admin deploy` accepts `london`, `dallas` or `both`. The shared template renders each relay's identity independently. Successful deployments update the desktop's saved copies under `london/` and `deployment/`. If a relay fails, inspect the output, correct the cause and retry.

## Combined home lighthouse and relay

Set `HOME_RELAY`, `HOME_RELAY_IP` and `HOME_RELAY_LAN` to the router's certificate name, Nebula IP and LAN address. Save one public certificate at `~/.config/nebula-mesh/<name>/<name>.crt`. The clients use this identity for both roles on UDP 4243. Keep the router's own lighthouse host list empty. Its configuration needs `lighthouse.am_lighthouse` and `relay.am_relay` enabled.

The optional `HOME_RELAY_UPSTREAM_ADDR` adds an endpoint for the phone on upstream Wi-Fi. Set `HOME_RELAY_PUBLIC_ADDR` to a DNS hostname without a port to include it alongside the LAN address on managed computers, the phone and pending peers. A literal public IPv4 address is also supported for the phone and pending peers. Forward UDP 4243 to the router on the upstream gateway. A working dynamic DNS updater lets Nebula learn public address changes without redistributing the hostname.

Add enrolled SSH aliases from `PEERS` to `SYNC_PEERS` to manage those computers with the desktop. Preview with `nebula-admin sync`, apply with `nebula-admin sync --apply` and check with `nebula-admin sync --status`. The phone template must be applied separately on Android. The deploy command covers the two VPS servers only.

## Optional separate home lighthouse

Set `HOME_LIGHTHOUSE`, `HOME_LIGHTHOUSE_IP` and `HOME_LIGHTHOUSE_LAN` to the certificate name, overlay IPv4 address and LAN IPv4 address of the local lighthouse. Store its public certificate at `~/.config/nebula-mesh/<name>/<name>.crt`. The desktop, phone and pending peers use UDP 4244 for local discovery and keep both public lighthouses. An optional `HOME_LIGHTHOUSE_UPSTREAM_ADDR` adds a second private IPv4 endpoint to the phone template for use on the upstream Wi-Fi. The installed phone profile requires a separate update.

Run the lighthouse independently if the home relay needs to keep registering with the public lighthouses. Give each instance its own certificate, overlay address, UDP port and control socket. Manage the local services and their blocklists on the router. The deploy command covers the public servers only.

## Optional home relay

Set `HOME_RELAY` and `HOME_RELAY_IP` together in the private inventory to include an independently installed relay. Use the certificate name and overlay IPv4 address. Save its public certificate under `~/.config/nebula-mesh/<name>/<name>.crt`. The status command checks reachability and the daily timer checks expiry. The VPS deployments and lighthouse list stay unchanged.

The desktop, phone and pending peer templates advertise this relay alongside both VPS relays. Reimporting a phone profile is only necessary to change what the phone itself advertises. Existing clients that use relays can learn a destination's relays from the lighthouses. The router is administered separately. Apply blocklist changes to it as well as the other independently managed peers.

## Location-aware relay preference

The desktop renderer derives the preference network from the inventory LAN containing `HOME_RELAY_LAN` when the same home node provides discovery and relaying. The custom `nebula-privsep` worker uses the configured relay list order. Direct connections get a 12 ms head start. On the selected LAN the first relay gets 160 ms before the second, then the remaining candidates can join after another 160 ms. Outside this LAN, the relays race. The same policy is installed in the wired peer's private YAML. Normal endpoint sync preserves each host's local preference settings. Recheck those settings after a LAN change.

The patched worker handles both outgoing handshakes and incoming relayed requests. Two stock clients keep their own behavior. A relay can still lose the race if its transport takes too long to establish. See `~/repos/nebula-privsep/README.md` for the build and test procedure.

## Optional wired jumbo frames

The desktop template sets a base MTU of 1300, requests 4 MiB UDP read and write buffers, and disables UDP and TUN offloads. The optional `nebula-jumbo.service` manages larger MTUs for a verified wired peer. It is installed separately from `nebula-admin install`.

For the privilege-separated worker, set `local_api.control.group` to `nebula` in each wired host's `/etc/nebula/config.yml`. The desktop template includes this setting. Preserve it in the AI host's private configuration too. The group must exist before the service starts. The mesh service provides a group-traversable runtime directory. Install `etc/systemd/system/nebula-jumbo.service.d/privsep.conf` at the matching path under `/etc` as root:root 0644. This gives the monitor access to the control socket so it can verify the active peer endpoint. Keep the group restricted because it also grants access to the node key.

For recovery, restore `~/Dev/nebula-admin/scripts/jumbo.py` to `/usr/local/lib/nebula-mesh/jumbo.py`, the system unit to `/etc/systemd/system/nebula-jumbo.service`, and the matching host's private `jumbo.json` to `/etc/nebula/jumbo.json`. Use root ownership and permissions 0644 for the code and unit, 0600 for the host settings. Reload systemd, then enable and start the unit. Verify the peer and gateway routes with `ip route get`. Stopping the unit restores ordinary MTUs.

## Bandwidth monitoring

Run `nebula-admin usage` for this month or `nebula-admin usage --month 2026-12` for a specific month. The reporting module reads the interface names and relay aliases from the private inventory.

Desktop Ethernet and Wi-Fi counts include the VPN packets they transport. Avoid adding the VPN rows to them. A VPS row covers the entire public interface, including SSH, hosted applications, lighthouse messages and relayed traffic. Direct peer transfers bypass the VPS. Consult the provider for billable usage and the billing cycle.

The desktop needs vnStat 2 with both physical interfaces and `nebula0` registered. The report includes historical `tailscale0` usage for months that have a record. Keep the retired interface's database entries to retain that history. The relay collectors are independent of `nebula-admin deploy`. On a fresh Debian or Ubuntu relay with user lingering enabled, restore them separately.

1. In an empty temporary directory on the relay, run `apt-get download vnstat`. Verify the package SHA256 against the matching version in `apt-cache show vnstat`. Extract the package with `dpkg-deb -x vnstat_*.deb "$HOME/.local/opt/vnstat"`. These user-owned binaries need manual updates when the distribution publishes a new version.
2. Create `~/.local/bin`, `~/.local/share/vnstat`, `~/.config/vnstat` and `~/.config/systemd/user` if needed. Symlink `~/.local/bin/vnstat` to `~/.local/opt/vnstat/usr/bin/vnstat`. Render `vps/vnstat.conf.in` to `~/.config/vnstat/vnstat.conf`, replacing both `${HOME}` placeholders with the relay account's absolute home path. Symlink `~/.vnstatrc` to the rendered file.
3. For a new database only, run `~/.local/opt/vnstat/usr/sbin/vnstatd --config ~/.vnstatrc --initdb`. Identify the public device with `ip -4 route show default` and register that device with `~/.local/bin/vnstat --add -i DEVICE`.
4. Copy `vps/vnstat.service` to `~/.config/systemd/user/`. Run `systemctl --user daemon-reload` and `systemctl --user enable --now vnstat.service`. Check `~/.local/bin/vnstat --dbiflist` for exactly one interface. Preserve `~/.local/share/vnstat/vnstat.db` across upgrades.

The collectors use London time and normally save every five minutes. They retain five-minute samples for 365 days, hourly through yearly records indefinitely and the 20 busiest days.

## Changing the policy

Edit the tracked templates and private inventory. Preview and apply only the relevant target.

```bash
nebula-admin install
nebula-admin install --apply
nebula-admin deploy london
nebula-admin deploy london --apply
```

The desktop allows all TCP and UDP ports plus ICMP from the certified phone name. This includes Mosh and any new TCP or UDP service listening on the desktop's mesh address or all interfaces, subject to the host firewall. Keep retired certificates with the same name on the blocklist. The phone permits ADB on TCP 5555 and ICMP from the desktop. Other inbound traffic is denied by the [Nebula firewall](https://nebula.defined.net/docs/config/firewall/). The service rules apply to mesh traffic only.

Desktop deployment writes the local profile settings to `phone/london-network.yml` and optional peer templates to `pending/`. Android needs a separate import. For a newly enrolled phone with a matching private key already available in protected local storage, run:

```bash
nebula-admin export-phone --key /absolute/private/path/to/device.key
```

The output is a validated, mode-0600 YAML file containing a private key in the private inventory. Transfer it securely to Mobile Nebula, verify the tunnel, then remove the temporary profile from both transfer locations. A certificate alone cannot restore a lost private key. If the existing profile's key is only on the phone, keep it there and use the app to update its settings or enrol a replacement.

## Certificate maintenance and lost devices

```bash
nebula-admin expiry
systemctl --user list-timers nebula-expiry.timer
journalctl --user -u nebula-expiry.service -n 12
```

The timer checks the saved certificates, including the CA, and requests a desktop notification each day when an unblocked certificate has 90 days or less remaining. Expired or unreadable certificates cause a failed check. A user session must be available for desktop notifications. Renewals require signing separately. Update the saved public certificates after renewal.

For a lost phone, preview the fingerprints and check all three managed hosts before applying the revocation.

```bash
nebula-admin revoke phone
nebula-admin revoke phone --apply
```

Use `legacy` for the original phone certificate or `phone-london` for the previous London phone certificate after migration. The `phone` target includes all three when present. For a compromised relay use `london` or `dallas`. The utility skips the compromised relay itself. It adds the fingerprints to a private list, checks each remaining managed configuration, restarts the relevant services and verifies their active state and on-disk configuration. Each host can briefly disconnect. Failed hosts are reported and must be retried. The utility cannot remotely update an Android profile or an additional unmanaged peer. Apply the complete list to every remaining device and verify rejected access. Lighthouses do not distribute [certificate blocklists](https://nebula.defined.net/docs/config/pki/).

## Rollback and checks

Changed files receive private sibling backups named `.<filename>.before-*`. Work from the last trusted template and reapply after checking the diff. Preserve current revocations during any rollback. If a live configuration differs from the last saved copy, reconcile it with the reviewed template before deploying. The tool refuses to silently replace an unexpected live configuration or drop a live blocklist entry.

Keep private inputs, exported profiles, CA and host keys, certificates and backups outside Git. The example uses documentation addresses. Review new files before staging.

```bash
uv run --no-project --python /usr/bin/python3 python -B -m unittest discover -s ../nebula-admin/tests -v
shellcheck bootstrap.sh
shfmt -d bootstrap.sh
```
