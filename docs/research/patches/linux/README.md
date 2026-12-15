# Gamer patches for the guest kernel

The image uses each distribution's own kernel. Only the `virtio-gpu` module is rebuilt, with the patches in this folder, by the stage `build-virtio-gpu` in `image/Dockerfile`. The stage takes the source of `drivers/gpu/drm/virtio` at the tag of the installed kernel's version from kernel.org, so the module always matches the kernel in the image. The image build fails when the two versions differ.

`0001-virtio-gpu-round-blob-size-up-to-device-alignment.patch` matters on hosts whose memory pages are larger than 4 KB, which today means Apple silicon Macs (16 KB pages). Such a host tells the guest that every shared GPU memory block ("blob") must be a multiple of 16 KB. The unpatched module refuses a request of any other size with `EINVAL`. Mesa 26.3 and later round the size themselves, but an emulator's AppImage often carries an older Mesa that does not. Eden (Mesa 26.1.1) and Cemu (Mesa 25.3.4) then failed with `VK_ERROR_OUT_OF_HOST_MEMORY` when they created a Vulkan instance. With the patch, the module rounds the size up, which is what the newer Mesa does in the program. On a host with 4 KB pages the device reports no alignment, and the patch changes nothing.

The patch was tested on the M4 Mac on 2026-12-15: both emulators got past instance creation. It has not been sent upstream.
