# ASRock NCT6683 DKMS package

This local package takes the current `main` branch of
[`branchmispredictor/asrock-nct6683`](https://github.com/branchmispredictor/asrock-nct6683)
with a local patch as `asrock-nct6683-dkms-git`. DKMS builds the kernel module
from the installed sources; `makepkg` produces a source-bearing pacman archive.

```text
asrock-nct6683-dkms-git/
|-- PKGBUILD
|-- verify-dkms
|-- 75-asrock-nct6683-dkms.hook
|-- asrock-nct6683.modprobe
|-- asrock-nct6683.modules-load
|-- b650i-pwm-write-retry.patch
`-- README.md
```

[`b650i-pwm-write-retry.patch`](b650i-pwm-write-retry.patch) verifies manual PWM writes against the
controller's actual duty register. It retries a mismatch up to twice with
longer settling delays, then returns `EIO` if the duty still differs.
Firmware-controlled mode and other boards retain their existing write
behavior. `PKGBUILD` verifies the patch checksum and applies the patch in
`prepare()` before packaging the source that DKMS uses for CachyOS and its
optional LTS fallback.

The package installs the patched DKMS sources and a generated `dkms.conf` under
`/usr/src/asrock-nct6683-<version>`. `75-asrock-nct6683-dkms.hook` runs
`/usr/lib/asrock-nct6683/verify-dkms` after install or upgrade transactions for
the `linux-cachyos` and `linux-cachyos-lts` kernels or their headers. The verifier
runs DKMS autoinstall and ensures the newest installed source version is
installed for each CachyOS kernel. It checks that `nct6683` resolves to
`updates/dkms/nct6683.ko` (including compressed `.ko.zst` modules).

The package also installs `/usr/lib/modules-load.d/asrock-nct6683.conf` so the
driver loads on every boot and `/usr/lib/modprobe.d/asrock-nct6683.conf` so
CoolerControl's `nct6687` fallback resolves to the DKMS `nct6683` module.
The verifier checks both activation files and confirms the alias resolves
through the DKMS module for every installed CachyOS kernel. It does not test
live PWM writes or confirm that the running kernel has loaded that module.

## Build and install

```bash
cd ~/Dev/config/packages/asrock-nct6683-dkms-git
makepkg --cleanbuild --clean --force
sudo pacman -U "$(makepkg --packagelist)"
```

Build as your regular user with `base-devel`, Git, `dkms`, and
`linux-cachyos-headers` available. Install matching `linux-cachyos-lts-headers`
if `linux-cachyos-lts` is present. When setting up the LTS fallback on this
NVIDIA workstation, it also uses `linux-cachyos-lts-nvidia-open`.

Bootstrap only builds/installs this package if it is missing or does not own
the expected activation files or verifier. Use the manual steps above to
install a changed patch on an already provisioned machine. The separate
[CoolerControl package hold](../../etc/README.md#pacman-snapshot) does not
upgrade or activate this module.

## Manual verification

```bash
sudo /usr/lib/asrock-nct6683/verify-dkms
```

Do not reboot into a newly installed kernel until the verifier reports:

```text
*** ASRock NCT6683 DKMS verification passed. ***
```

If no `nct6683` module is loaded after a first installation,
`sudo modprobe nct6683` followed by `sudo systemctl restart coolercontrold` activates it
without a reboot. If a previous module is already loaded, reboot after verification
to use the new one. A live replacement requires handing the fans to firmware,
unloading the old module, loading the new module, and restoring CoolerControl.
Compare the loaded and on-disk module source versions after activation.

```bash
cat /sys/module/nct6683/srcversion
modinfo -F srcversion nct6683
```

On the B650I, the patched driver's kernel log includes `pwm2 applied 128 after
3 attempts` when a retry successfully applies a 50% request to fan2. To
verify a cooldown, compare CoolerControl's requested duty with PWM readback
and RPM while the fan is in manual mode. The `128` value is on the driver's
0–255 scale.

Generated DKMS state under `/var/lib/dkms`, installed modules under
`/usr/lib/modules`, package archives, and makepkg source caches are not tracked in
this configuration repository.
