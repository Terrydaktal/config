# Local System Packages

Package definitions maintained with this workstation's configuration.

```text
packages/
|-- asrock-nct6683-dkms-git/
|   |-- PKGBUILD
|   |-- verify-dkms
|   |-- 75-asrock-nct6683-dkms.hook
|   |-- asrock-nct6683.modprobe
|   |-- asrock-nct6683.modules-load
|   `-- README.md
`-- README.md
```

[asrock-nct6683-dkms-git](asrock-nct6683-dkms-git/README.md) builds and
maintains the ASRock NCT6683-family sensor module through DKMS, including
module configuration and upgrade verification. Its README describes the
build/install/verification commands and expected outputs.

`bootstrap.sh` can build/install this package when required, install matching
kernel headers, verify DKMS state, and regenerate initramfs. Those are
privileged system changes, not side effects of merely reading the package
configuration. No compiled package or kernel module is stored here.
