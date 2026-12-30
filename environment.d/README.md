# User Session Environment

Environment variables read by the systemd user environment generator.

```text
environment.d/
|-- 90-nvidia-compute.conf
|-- 90-nvidia-vaapi.conf
|-- 90-triton.conf
`-- README.md
```

`90-nvidia-compute.conf` sets `CUDA_CACHE_PATH` to
`~/.cache/nvidia/ComputeCache` for CUDA's compiled kernels. The bootstrap
script links it into `~/.config/environment.d/` for user services.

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


`90-triton.conf` sets `TRITON_CACHE_DIR` to `~/.cache/triton` for user services.
The bootstrap script links it into `~/.config/environment.d/`. Workloads can
override this default, including Qwen3.8 with its separate runtime cache.
