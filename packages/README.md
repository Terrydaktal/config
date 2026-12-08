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
|   |-- b650i-pwm-write-retry.patch
|   `-- README.md
`-- README.md
```

[asrock-nct6683-dkms-git](asrock-nct6683-dkms-git/README.md) builds and
maintains the ASRock NCT6683-family sensor module through DKMS. The package
applies a local patch that verifies and retries manual PWM writes on the B650I
Lightning WiFi, installs the module's activation files, and verifies DKMS after
CachyOS kernel or header installations and upgrades.

`bootstrap.sh` installs build dependencies and builds/installs the package if it
is missing or doesn't own the expected activation files and verifier. It does
not compare versions or rebuild the package solely because its source changed.
It runs the installed verifier before regenerating initramfs. See the package
README for the explicit build/install/verification sequence. The separate
[Pacman snapshot](../etc/README.md#pacman-snapshot) holds CoolerControl's two
application packages, not this DKMS package. No package archive or kernel
module is tracked here.
