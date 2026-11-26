# User Session Environment

Environment variables read by the systemd user environment generator.

```text
environment.d/
|-- 90-nvidia-vaapi.conf
`-- README.md
```

`90-nvidia-vaapi.conf` sets `LIBVA_DRIVER_NAME=nvidia`, selecting the NVIDIA
VA-API implementation for clients using libva. The corresponding driver and
working browser/video support must be installed separately; this variable
does not enable hardware decoding by itself.

`bootstrap.sh` migrates/links it to
`~/.config/environment.d/90-nvidia-vaapi.conf`. It applies to processes started
with the generated user-service environment, not every existing process.
Re-login or deliberately refresh the relevant environment and applications
when changing it. Browser settings are documented in [Firefox](../firefox/README.md)
and [Chrome](../chrome/README.md).
