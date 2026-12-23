# NetworkManager

NetworkManager drop-in configuration for this workstation.

```text
NetworkManager/
|-- conf.d/
|   |-- 20-connectivity.conf
|   |-- 30-wifi-powersave-off.conf
|   `-- 40-wifi-backend-iwd.conf
`-- README.md
```

`20-connectivity.conf` sets the connectivity-check endpoint to
`http://connectivitycheck.gstatic.com/generate_204` with an empty response
setting. `30-wifi-powersave-off.conf` sets `wifi.powersave=2`.
`40-wifi-backend-iwd.conf` selects iwd as the Wi-Fi backend; that requires a
working iwd installation and its [separate settings](../iwd/README.md).

The target paths are `/etc/NetworkManager/conf.d/` with the same filenames.
`bootstrap.sh --with-network` installs all three drop-ins. Install iwd first.
Bootstrap does not restart NetworkManager.
Applying network-service changes is a separate administrative step and can
interrupt connectivity; reading these files does not change the live network.
