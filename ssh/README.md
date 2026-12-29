# SSH Client Configuration

Client aliases, public authorized keys, and pinned host keys. Private keys
and agent/keyring contents are deliberately not part of this folder.

```text
ssh/
|-- config
|-- authorized_keys
|-- known_hosts-managed
`-- README.md
```

## Files And Inputs

`config` sets a 60-second server-alive interval, three missed replies, the
standard `~/.ssh/id_ed25519` identity, and `IdentitiesOnly yes`. It reads the
managed host-key file in place at `~/Dev/config/ssh/known_hosts-managed`,
alongside normal `~/.ssh/known_hosts`.

`ssh flint` uses the desktop Ed25519 identity and logs in as root over the
router's LAN. Its host-key pin lives in the private inventory at
`~/.config/nebula-mesh/flint2/known_hosts`. Restore that file from a trusted
backup before use. The alias precedes `Host *` so it uses the router-specific
pin even if an older router used the same IP. SSH password login is disabled.
Keep an authenticated session open and verify a second key login before
rotating either key.

Aliases `ai` and `windows` share an address but have distinct host-key aliases
and pinned Ed25519 host keys. Their configuration requires strict host-key
checking and does not automatically update those pins. Other server aliases
store their address, port, and non-root username in the file. Review these
workstation/account-specific values before reuse.

`authorized_keys` contains public keys permitted for incoming access to this
account. Publishing a public key is different from granting access: installing
this particular file grants the listed keys access under the server policy.
`known_hosts-managed` contains the intentionally managed host-key records.
Normal host-key discoveries remain in the user's separate known-hosts file.

## Bootstrap Roles

`bootstrap.sh` links `~/.ssh/config` and `~/.ssh/authorized_keys` to this
directory. It leaves `~/.ssh/known_hosts` alone and does not install a second
copy of the managed pins. Server policy lives in [etc/ssh](../etc/ssh/README.md).
The script supports:

| Role | Behavior |
| --- | --- |
| `managed-target` (default) | Provisions incoming public-key access and the managed SSH configuration without generating an outgoing key or replacing an existing one. |
| `peer-workstation` | Also checks that the existing standard private/public key files match, or creates a new unencrypted Ed25519 pair if both paths are absent. It refuses symlinks or an incomplete pair. |

Choose the intended role explicitly when provisioning a machine:

```sh
bash bootstrap.sh --role managed-target
# or, for an outgoing workstation identity:
bash bootstrap.sh --role peer-workstation
```

These are full-system bootstrap operations, not SSH-only installers. The
script handles permissions separately from ordinary config migration: it keeps
`.bak` backups of existing regular client config and authorized-keys files
and refuses unexpected symlinks. It does not copy a private identity from this
repository. A newly generated peer public key still needs deliberate enrollment
on its targets.
