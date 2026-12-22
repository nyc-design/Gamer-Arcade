# Gamer guest image

See the [current candidate](../docs/arcade-status.md) for tested builds. The measurements below are historical.

This folder defines the one Linux userspace that every Gamer runtime machine runs. The design is in [docs/runtime-architecture.md](../docs/runtime-architecture.md), and the evidence behind it is in [docs/research/](../docs/research/). Linux deployment on a general-purpose host is still open. Mac and Windows hosts boot the same files as a VM, because their GPU and encoder are reached through a virtual GPU device. The only build difference is the CPU architecture.

## What is in the image

| Part | Source | Why |
|---|---|---|
| Arch Linux (x86-64) or Arch Linux ARM (arm64) | Official `archlinux:base` image; Arch Linux ARM's own root filesystem tarball | Both test guests ran Arch, and it ships the Mesa, Hyprland and kernel versions that were tested. |
| Mesa with Gamer's patches | The distribution's own Mesa package build, with the series in [docs/research/patches/mesa/](../docs/research/patches/mesa/README.md) applied, installed in place of the stock packages | The patches fix the colours of encoded video on the virtual GPU. Building the distribution's package keeps every driver and every package dependency as the distribution has them. |
| Punktfunk, unmodified | Release 0.49.0. On x86-64, upstream's signed pacman package (`punktfunk-host`, which brings Punktfunk's patched gamescope). Upstream publishes no arm64 package, so on arm64 the same release is compiled from `git.unom.io/unom/punktfunk` and the same binaries, service and udev files are installed | Virtual displays, capture, hardware encode and transport. Runs as the `gamer` user's `punktfunk-host.service`, which is upstream's own unit. |
| Shader layer and hook | `vulkan-shader/` and `opengl-shader/` in this repository, built with the image. The Vulkan layer is implicit and stays off until `ENABLE_GAMER_VULKAN_SHADER=1`; the OpenGL hook is preloaded by `launch`. | Shaders. |
| Hyprland, XWayland, PipeWire, WirePlumber | Distribution packages | The compositor Punktfunk adds its outputs to, and audio. |
| rclone, FUSE, uv, libfaketime | Distribution packages | The session WebDAV mount, the script runner, and in-game clocks. |
| GLU and minizip | Distribution packages `glu` and `minizip` | Session applications can use OpenGL utilities and ZIP archives without bundling the libraries. The build loads `libGLU.so.1` and `libminizip.so.1` as `gamer`. |
| FUSE 2 library (`fuse2`) | Distribution package | AppImages made with the older AppImage runtime load `libfuse.so.2` to mount themselves, as mGBA's does. Desktop distributions carry it for that reason. |
| InputPlumber, grim, wf-recorder | Distribution packages, on both architectures | Controller mapping and hotkeys, screenshots, and video clips. See [docs/session-tooling.md](../docs/session-tooling.md). InputPlumber's service is installed but not enabled, because it has not been tested with Punktfunk's virtual pad. |
| OpenSSH server, QEMU guest agent | Distribution packages | How a VM host reaches into the guest. No key is baked in (see "Booting as a VM"). |
| `virtio-gpu` kernel module with Gamer's patch | Built in the image from the installed kernel's own source, with the series in [docs/research/patches/linux/](../docs/research/patches/linux/README.md) | Lets programs that bring an older Mesa (Eden, Cemu) use the GPU on a Mac host. |
| Compressed swap in memory (`zram-generator`) | Distribution package; `rootfs/etc/systemd/zram-generator.conf` | A Switch emulator maps 4 GiB for the console's memory. Without swap, a small guest refused that, or ran out of memory and killed the session's mount. |
| A kernel and an initramfs | Distribution kernel; `/boot/initramfs-gamer.img` built with the virtio disk modules | Used only when the image boots as a VM. |

Emulators and games are not in the image. They come from the session WebDAV.

The user is `gamer` (uid 1000) with passwordless sudo. In a VM, `gamer` is logged in on tty1 automatically and its shell starts Hyprland there. Upstream's `punktfunk-host.service` starts at boot for `gamer` and finds the running compositor by itself when a client connects, so the image adds no start-up logic of its own.

## Files

| File | Purpose |
|---|---|
| `Dockerfile` | The image definition for both architectures. Build it from the repository root. |
| `rootfs/` | Files copied over the root filesystem: the tty1 login, DHCP, the initramfs module list and the Hyprland config. |
| `build-disk.sh` | Converts a built image into `rootfs.qcow2`, `vmlinuz` and `initramfs.img` for VM hosts. |
| `../.github/workflows/gamer-mesa.yml` | Builds the patched Mesa packages for both architectures and publishes them as release `gamer-mesa-<MESA_BUILD>`. |
| `../.github/workflows/gamer-image.yml` | Builds both architectures on native runners, pushes `ghcr.io/nyc-design/gamer-arcade-image:<run>-<arch>`, and publishes the VM files as prerelease `gamer-image-<run>`. |

## Building

For local builds, set `DOCKER_VOLUME` to a directory on the host volume that stores Docker data. On Docker Desktop, use the volume holding the VM disk, not a path inside the VM. The wrapper records host space and checks memory even when the build fails.

```sh
python3 testing/storage/build.py --volume "$DOCKER_VOLUME" run docker buildx build -f image/Dockerfile -t gamer-image:dev --load .
python3 testing/storage/build.py --volume "$DOCKER_VOLUME" run bash image/build-disk.sh gamer-image:dev out/
```

Use `--rm` for disposable compiler containers. If a compiler container must survive its build, label it `io.gamer.disposable=compiler` and name it `gamer-compiler-<revision>` only after arranging to export everything worth keeping. For disposable image builds replace `-t gamer-image:dev` with `--label io.gamer.disposable=image -t gamer-image:trial-<commit>` using 7 to 40 lowercase hexadecimal digits. Never opt rollback or release builds into retention.

Preview with `python3 testing/storage/build.py --volume "$DOCKER_VOLUME" retire`. The preview selects only opted-in images older than seven days with one matching tag and opted-in compiler containers that exited over seven days ago. Add `--cache` only for a dedicated local `gamer-trials` docker-container builder. Build with `--builder gamer-trials` to use that builder. Shared builders are excluded. The cache filter selects individual reclaimable, unshared records unused for seven days.

After reviewing the preview and confirming the builder is idle, repeat with `--apply` to remove eligible artifacts. If the host reports no gain, investigate the Docker disk rather than repeating removal. The `memory` command reports Docker capacity separately from Mac VM physical footprint, shared Windows WSL working set or Linux daemon resident memory. These measurements are not interchangeable. Never change the memory limit or restart Docker as a cleanup step.

Compiling Mesa takes about an hour, so the image build does not do it. `.github/workflows/gamer-mesa.yml` compiles the patched Mesa packages and publishes them as release `gamer-mesa-<MESA_BUILD>`, and the image build downloads them. When the Mesa version or the patch series changes, raise `MESA_BUILD` in the `Dockerfile` and let that workflow finish before building the image. To compile Mesa inside the image build instead, pass `--build-arg MESA_SOURCE=build`.

The amd64 build takes `mesa` and `lib32-mesa` from the same Arch release tag and applies the same patches to both. The 32-bit loader checks the GL, EGL and Vulkan libraries as `gamer`. This checks linkage, not GPU access. The arm64 build does not install x86 libraries or provide x86 translation.

## Native Linux graphics preflight

The same Mesa build supplies the virtio Vulkan driver for VMs and the Radeon, Intel and Nouveau Vulkan drivers for Linux. The image build checks their loader manifests and shared libraries. These packages do not include the proprietary NVIDIA userspace or an Intel VA-API driver.

Inside a fresh session, expose only the selected GPU render node and give `gamer` a writable `/run/gamer`. Run `/usr/lib/gamer/gamer-opengl-driver --native` as `gamer` before the compositor starts. The probe tests OpenGL buffer sharing with the default driver. It writes `native` to `/run/gamer/opengl-driver` on success. A failed native probe leaves no selection. Stop startup on error rather than falling back to virgl. VM login still calls the probe without arguments.

This check does not verify Vulkan or encoding. Check the same device with `vulkaninfo --summary` and `vainfo --display drm --device /dev/dri/renderD128` (substitute the exposed node). Then verify a real hardware stream. The [Linux launcher decision](../docs/gaps.md#linux-session-boundary-for-review) is still open.

## Booting as a VM

The VM files are booted with direct kernel boot, so the disk needs no bootloader or partition table:

```
-kernel vmlinuz -initrd initramfs.img -append "root=/dev/vda rw net.ifnames=0"
-drive file=rootfs.qcow2,format=qcow2,if=virtio
```

The host passes its SSH public key as a systemd credential on QEMU's command line, and systemd installs it for `root` at boot:

```
-smbios type=11,value=io.systemd.credential:ssh.authorized_keys.root=<public key line>
```

That needs firmware, which the Mac's direct kernel boot does not have. There the same credential goes on the kernel command line as `systemd.set_credential_binary=ssh.authorized_keys.root:<base64 of the public key line>`. The kernel command line works on every host, so the Windows launcher should move to it too.

Release assets are limited to 2 GiB, so CI splits the disk. Join the parts with `cat gamer-<arch>-rootfs.qcow2.part* > rootfs.qcow2` (`copy /b` on Windows).

## Not pinned yet

The Punktfunk release and the x86-64 Mesa package tag (`1-26.3.2-1`) are pinned. Every other package is whatever the distribution's rolling repositories hold on the build day, and `/usr/share/gamer-image-packages.txt` records what that was. Arch Linux ARM's Mesa package build is taken from its `master` branch, so the arm64 Mesa version can differ from x86-64. Pinning the repositories to a dated snapshot comes after the first working draft.

## Not done yet

- **Running as a container on a Linux host.** The image has no container entry point, and a container has no tty1 or display device for Hyprland to own. Punktfunk has never been run in a container. This needs a Linux machine with a GPU to test.
- **The Runtime agent, the WebDAV mount and session scripts.** None of them exist yet. The research scripts in `scripts/research/` stand in for them.
- **Moving a game window onto Punktfunk's output.** The research scripts do this by hand; it belongs in a session script.
- **Host launchers.** `scripts/research/windows-guest/image-boot.ps1` and `scripts/research/mac-guest/image-boot.sh` are test launchers. Neither is the production host side.
- **A stable Punktfunk identity.** The test launcher boots from a throwaway overlay, so Punktfunk creates new certificates on every boot and every client must pair again. Where that identity is kept belongs to the Runtime agent's design.

## Tested

**Windows, 2026-12-13, x86-64, `gamer-image-draft-5`.** Booted with `scripts/research/windows-guest/image-boot.ps1` on the Gamer-built TryOmarchy runtime (`r31g5`), unchanged from the published files.

- The guest reached SSH about 10 seconds after QEMU started.
- `vainfo` listed H.264 and HEVC encode on the virtual GPU without `LIBVA_DRIVER_NAME`, and `vulkaninfo` listed the Venus device.
- Hyprland started on tty1 with `hyprland.lua` and started Punktfunk, which listened on port 9777.
- `scripts/research/windows-guest/image-stream.ps1` paired Punktfunk's probe client and streamed HEVC at 2400×1504 and 165 Hz for 40 seconds with `vkcube` as content. The probe received 2,104 frames with none mismatched, so about 53 frames per second over the whole run and 59–60 once `vkcube` was running. Punktfunk's encode stage took 16.4 ms (median) and the host side 34.8 ms (median). QEMU used about 2.9 cores, 71% of the GPU's 3D engine and 37% of its video engine.

Those figures are close to the hand-built test guest on the same runtime (66–68 frames per second, 15.1 ms encode, 35.4 ms host), which also ran Dolphin. The image therefore reproduces the test guest; it is not at native performance, and nobody has looked at its picture yet.

**Windows, 2026-12-13, x86-64, `gamer-image-draft-10`.** This draft installs upstream's Punktfunk package and uses upstream's service. It booted with QEMU's window hidden and with the SSH key on the kernel command line. `punktfunk-host.service` was active at boot without any help from Hyprland's config, and the same 30-second probe stream ran with no mismatched frames at 52–61 frames per second and a 16.4 ms encode stage, which is the same as draft 5. The runtime's QEMU has no working windowless display (`-display egl-headless` exits at start), so `image-boot.ps1` hides the SDL window.

**Mac, 2026-12-13, arm64, `gamer-image-draft-5`.** Booted with `scripts/research/mac-guest/image-boot.sh` on OmacVM 3.7.0's runtime (its QEMU run directly, without the OmacVM app, with `OMACVM_COCOA_HIDDEN=1`), unchanged from the published files. This was a smoke test only.

- The guest reached SSH about 6 seconds after QEMU started. The runtime loaded KosmicKrisp.
- `vainfo` listed H.264 and HEVC encode and decode on the virtual GPU (`virgl (Apple M4)`), `vulkaninfo` listed the Venus device, and OpenGL 4.1 came from virgl.
- Hyprland started on tty1 and started Punktfunk, which listened on port 9777.
- No client connected, so nothing was encoded or streamed. None of OmacVM's guest-side pieces are in the image.
- The SSH key had to go on the kernel command line (`systemd.set_credential_binary=`). A direct kernel boot of the arm64 `virt` machine has no firmware, so the SMBIOS string that works on Windows never reaches the guest.

**Mac, 2026-12-13, arm64, `gamer-image-draft-11`.** The same smoke test, with QEMU hidden. The guest reached SSH in about 6 seconds, and `vainfo`, `vulkaninfo` and OpenGL reported as for draft 5. `punktfunk-host.service` did not start: the unit taken from Punktfunk's source tree runs a developer build under the home folder, so systemd failed with 203/EXEC and restarted it forever. Upstream's packages rewrite that path, and the Dockerfile now does the same for arm64. With the path corrected by hand in the running guest, the service became active and listened on UDP 9777 and TCP 47990. `gamer-image-draft-14` carries the fix: booted the same way on 2026-12-14, its `punktfunk-host.service` was active and listening on UDP 9777 with nothing done by hand.

**Both hosts, 2026-12-14: where the frame rate goes.** `scripts/research/guest-bench/` holds the measurements: encode with and without a per-frame upload, render pace on a headless output, a libva trace summary and a list of slow kernel calls. Rendering and encoder throughput are both close to native when two frames are in flight. The stream stayed near 60 frames per second on Windows because only one frame was in flight. The fix has two parts: Mesa patch `0005` in this image (from `MESA_BUILD=26.3.2-g2`), and a fence ring in each host's virglrenderer. With both, the stream reaches 141–155 frames a second on the Windows test PC and 155–159 on the Mac at 2400×1504 and 165 Hz. The details are in `docs/research/gpu-substrate-checkpoint.md` (PR 25).

See [Linux graphics prerequisites](../docs/arcade-status.md#linux-graphics-prerequisites-2026-12-17) for the limited device-only comparison. No isolated Linux session has passed yet.
