# iwd

Wi-Fi daemon scan and power settings, used with NetworkManager's iwd backend.

```text
iwd/
|-- main.conf
`-- README.md
```

`main.conf` sets both initial and maximum periodic scan intervals to 2 and
uses the `PowerSaveDisable=*` driver quirk. These are explicit workstation
overrides; they do not establish that a particular driver applied them.

The intended path is `/etc/iwd/main.conf`. Bootstrap currently does not deploy
this file or install/start iwd. Backend selection is the separate
[`../NetworkManager/conf.d/40-wifi-backend-iwd.conf`](../NetworkManager/README.md)
setting. Wireless regulatory configuration is documented in
[`../README.md`](../README.md).
