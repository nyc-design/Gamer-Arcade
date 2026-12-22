# Gamer guest image, first draft. One definition builds the same Linux userspace for x86-64 and arm64.
# Linux hosts run it as a container; Mac and Windows hosts boot it as a VM disk (build-disk.sh).
# Build from the repository root: docker buildx build -f image/Dockerfile .
# See image/README.md for what is pinned, what is not, and what has been tested.

ARG ALARM_ROOTFS_URL=http://os.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz
ARG MESA_SOURCE=download

# --- Base: official Arch on x86-64, Arch Linux ARM's own root filesystem on arm64 ---------------
FROM alpine:3.22 AS alarm-rootfs
ARG ALARM_ROOTFS_URL
RUN apk add --no-cache libarchive-tools curl \
 && mkdir /rootfs \
 && curl -fsSL "$ALARM_ROOTFS_URL" | bsdtar -xpf - -C /rootfs

FROM scratch AS base-arm64
COPY --from=alarm-rootfs /rootfs /
# The ALARM tarball ships a kernel and firmware for real boards; the VM needs only the kernel.
# It also has a user "alarm" with uid 1000, which the gamer user takes below. pacman cannot
# check free space or sandbox its downloads inside a container build.
RUN sed -i 's/^CheckSpace/#CheckSpace/; /^\[options\]/a DisableSandbox' /etc/pacman.conf \
 && pacman-key --init && pacman-key --populate archlinuxarm \
 && userdel -r alarm \
 && (pacman -Rdd --noconfirm linux-firmware linux-firmware-whence || pacman -Rdd --noconfirm linux-firmware || true)

FROM archlinux:base AS base-amd64
RUN pacman-key --init && pacman-key --populate archlinux \
 && if ! pacman-conf --repo-list | grep -qx multilib; then \
      printf '\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n' >> /etc/pacman.conf; \
    fi \
 && pacman-conf --repo-list | grep -qx multilib

FROM base-${TARGETARCH} AS base
RUN pacman -Syu --noconfirm && pacman -Scc --noconfirm

# --- Builder: everything compiled from source is built here and copied out -----------------------
FROM base AS builder
RUN pacman -Syu --noconfirm --needed base-devel git rust clang cmake nasm pkgconf \
      pipewire wayland libxkbcommon libei libva mesa vulkan-headers vulkan-icd-loader \
 && useradd -m builder \
 && echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
USER builder
WORKDIR /home/builder

# Mesa: the distribution's own package build, plus Gamer's guest patch series, so the result
# replaces the stock packages one for one. Patches go in between makepkg's prepare and build.
FROM builder AS build-mesa
ARG TARGETARCH
ARG MESA_ARCH_TAG=1-26.3.2-1
# Arch Linux ARM can lag one point release behind; the patch series targets this version.
ARG MESA_VERSION=26.3.2
COPY --chown=builder docs/research/patches/mesa/*.patch /home/builder/gamer-mesa-patches/
RUN if [ "$TARGETARCH" = amd64 ]; then \
      for package in mesa lib32-mesa; do \
        git clone --depth 1 --branch "$MESA_ARCH_TAG" "https://gitlab.archlinux.org/archlinux/packaging/packages/$package.git" "$package-pkg" || exit 1; \
      done; \
    else \
      git clone --depth 1 --filter=blob:none --sparse https://github.com/archlinuxarm/PKGBUILDs.git alarm \
      && git -C alarm sparse-checkout set extra/mesa && cp -r alarm/extra/mesa mesa-pkg \
      && sed -i "s/^pkgver=.*/pkgver=$MESA_VERSION/" mesa-pkg/PKGBUILD; \
    fi
# makepkg checks the source signature against the fingerprints in each PKGBUILD.
RUN curl -fsSL https://docs.mesa3d.org/release-maintainers-keys.asc -o mesa-keys.asc \
 && gpg --batch --import mesa-keys.asc
# Clean each build before starting the next one so the runner only needs one Mesa build tree.
RUN set -eu; mkdir out; \
    for recipe in *-pkg; do ( \
      cd "$recipe"; \
      makepkg --syncdeps --noconfirm --nobuild --ignorearch; \
      for patch in ../gamer-mesa-patches/*.patch; do patch -d src/mesa-*/ -p1 < "$patch"; done; \
      makepkg --noextract --clean --ignorearch --noconfirm; \
      mv ./*.pkg.tar.* ../out/; \
    ); done; \
    rm -f out/*-debug-*

# The Mesa packages come from one of two places. MESA_SOURCE=download (the default) takes the
# packages that .github/workflows/gamer-mesa.yml published for MESA_BUILD, so an image build does
# not compile Mesa. MESA_SOURCE=build compiles them here; gamer-mesa.yml uses that.
FROM scratch AS mesa-packages-build
COPY --from=build-mesa /home/builder/out/ /

FROM alpine:3.22 AS mesa-packages-fetch
ARG TARGETARCH
# Raise MESA_BUILD, then run gamer-mesa.yml, whenever the Mesa version or the patch series changes.
ARG MESA_BUILD=26.3.2-g12-r2g
RUN apk add --no-cache curl && mkdir /out \
 && curl -fsSL "https://github.com/nyc-design/Gamer-Arcade/releases/download/gamer-mesa-$MESA_BUILD/gamer-mesa-$TARGETARCH.tar" | tar -xf - -C /out

FROM scratch AS mesa-packages-download
COPY --from=mesa-packages-fetch /out/ /

FROM mesa-packages-${MESA_SOURCE} AS mesa-packages

# Punktfunk, unmodified. Upstream publishes signed pacman packages for x86-64 only, so the image
# installs those on x86-64 and compiles the same release here on arm64. The files copied out are
# the ones upstream's package installs that the guest needs.
FROM builder AS build-punktfunk
ARG PUNKTFUNK_VERSION=0.49.0
RUN git clone --depth 1 --branch "v$PUNKTFUNK_VERSION" https://git.unom.io/unom/punktfunk.git
WORKDIR /home/builder/punktfunk
# Pass --build-arg CARGO_BUILD_JOBS=4 on a machine whose Docker VM has little memory.
ARG CARGO_BUILD_JOBS
# cargo's built-in git client stalls fetching the large windows-rs repository that the lock file names.
ENV CARGO_NET_GIT_FETCH_WITH_CLI=true
RUN cargo build --release --locked -p punktfunk-host -p punktfunk-encode-worker \
 && install -Dm755 -t /home/builder/out/usr/bin target/release/punktfunk-host target/release/punktfunk-encode-worker \
 && install -Dm644 -t /home/builder/out/usr/lib/udev/rules.d scripts/60-punktfunk.rules \
 && install -Dm644 scripts/punktfunk-modules.conf /home/builder/out/usr/lib/modules-load.d/punktfunk.conf \
 && install -Dm644 -t /home/builder/out/usr/lib/sysctl.d scripts/99-punktfunk-net.conf \
 && install -Dm644 -t /home/builder/out/usr/lib/systemd/user scripts/punktfunk-host.service \
 # The unit in the source tree starts a developer build in the home folder. Upstream's packages
 # repoint ExecStart with this same substitution (packaging/arch/PKGBUILD).
 && sed -i 's#%h/punktfunk/target/release/punktfunk-host#/usr/bin/punktfunk-host#' \
      /home/builder/out/usr/lib/systemd/user/punktfunk-host.service \
 && grep -q '^ExecStart=/usr/bin/punktfunk-host serve' /home/builder/out/usr/lib/systemd/user/punktfunk-host.service

FROM scratch AS punktfunk-files-arm64
COPY --from=build-punktfunk /home/builder/out/ /

# Nothing to copy on x86-64, where pacman installs Punktfunk in the image stage.
FROM scratch AS punktfunk-files-amd64
WORKDIR /usr

FROM punktfunk-files-${TARGETARCH} AS punktfunk-files

# The Vulkan layer that draws shader presets over the game's picture in a program that presents with Vulkan (vulkan-shader/).
FROM builder AS build-vulkan-shader
COPY --chown=builder shader-common /home/builder/shader-common
COPY --chown=builder vulkan-shader /home/builder/vulkan-shader
WORKDIR /home/builder/vulkan-shader
RUN cargo build --release --locked

# The preloaded library that draws shader presets in a program that presents with OpenGL (opengl-shader/).
FROM builder AS build-opengl-shader
COPY --chown=builder shader-common /home/builder/shader-common
COPY --chown=builder opengl-shader /home/builder/opengl-shader
WORKDIR /home/builder/opengl-shader
RUN cargo build --release --locked

# Rebuild the same Arch Aquamarine package on both architectures. The headless clock drives
# every streamed display, including Vulkan clients that wait for each refresh.
FROM builder AS display-builder
ARG TARGETARCH
RUN sudo pacman -Syu --noconfirm --needed aquamarine hyprwayland-scanner meson ninja hwdata \
      $(if [ "$TARGETARCH" = amd64 ]; then echo lib32-glibc lib32-gcc-libs; fi) \
 && sudo pacman -Scc --noconfirm

FROM display-builder AS build-aquamarine
WORKDIR /home/builder/aquamarine
COPY --chown=builder docs/research/patches/aquamarine/0001-headless-frame-deadline.patch /home/builder/headless.patch
RUN curl -fsSL https://gitlab.archlinux.org/archlinux/packaging/packages/aquamarine/-/raw/c668e481ac2ae5aa62f12df75465e412ff21393a/PKGBUILD -o PKGBUILD \
 && echo '791856b03bfb565c0f570d50ff5a8bc81ccb20323b52e45ac5f10076192a3421  PKGBUILD' | sha256sum -c - \
 && sed -i 's/^pkgrel=2$/pkgrel=2.1/' PKGBUILD \
 && makepkg --syncdeps --noconfirm --nobuild \
 && patch --fuzz=0 -d src/aquamarine-0.16.0 -p1 < ../headless.patch \
 && MAKEFLAGS=-j4 makepkg --noextract --clean --noconfirm

# Mesa g11 still links to libdisplay-info.so.3. Arch rebuilt Aquamarine for .so.4.
# Keep the original ABI alongside the system library until the pinned Vulkan drivers move on.
FROM display-builder AS build-display-info3
RUN curl -fsSL https://gitlab.freedesktop.org/emersion/libdisplay-info/-/releases/0.3.0/downloads/libdisplay-info-0.3.0.tar.xz -o display.tar.xz \
 && echo '6ae77cd937f9cf7d1321d35c116062c4911e8447010a6a713ac4286f7a9d5987  display.tar.xz' | sha256sum -c - \
 && tar -xf display.tar.xz && cd libdisplay-info-0.3.0 \
 && meson setup --buildtype=release build && meson compile -C build display-info \
 && mkdir -p ../out/lib && cp -L build/libdisplay-info.so.3 ../out/lib/ \
 && cp LICENSE ../out/ \
 && if [ "$TARGETARCH" = amd64 ]; then \
      CC='gcc -m32' meson setup --buildtype=release build32 && meson compile -C build32 display-info \
      && mkdir ../out/lib32 && cp -L build32/libdisplay-info.so.3 ../out/lib32/; \
    fi

# --- Kernel: the virtio-gpu module with Gamer's patches (docs/research/patches/linux) ------------
# Only this one module is rebuilt, from the source of the kernel release that pacman installed.
FROM base AS build-virtio-gpu
ARG TARGETARCH
RUN kernel_package=$( [ "$TARGETARCH" = amd64 ] && echo linux || echo linux-aarch64 ) \
 && pacman -Syu --noconfirm --needed base-devel git bc zstd "$kernel_package" "$kernel_package-headers" \
 && pacman -Scc --noconfirm
COPY docs/research/patches/linux /patches
RUN release=$(ls /usr/lib/modules | head -1) && version=${release%%-*} && version=${version%.0} \
 && git clone --depth 1 --filter=blob:none --sparse --branch "v$version" \
      https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git /linux \
 && cd /linux && git sparse-checkout set drivers/gpu/drm/virtio \
 && for patch in /patches/*.patch; do patch -p1 < "$patch" || exit 1; done \
 # The driver's trace header is included by a path relative to the kernel's include/trace.
 && mkdir -p include/trace \
 && make -C "/usr/lib/modules/$release/build" M=/linux/drivers/gpu/drm/virtio KCFLAGS=-I/linux/include/trace modules \
 && mkdir /out && zstd -19 drivers/gpu/drm/virtio/virtio-gpu.ko -o /out/virtio-gpu.ko.zst \
 && echo "$release" > /out/release

# --- The image -------------------------------------------------------------------------------------
FROM base AS image
ARG TARGETARCH
# The kernel is only used when the image boots as a VM. linux-aarch64 is already in the ALARM base.
RUN pacman -Syu --noconfirm --needed \
      $( [ "$TARGETARCH" = amd64 ] && echo linux ) mkinitcpio \
      hyprland aquamarine xdg-desktop-portal-hyprland xorg-xwayland \
      pipewire pipewire-pulse wireplumber rtkit libei \
      libva libva-utils vulkan-icd-loader vulkan-tools mesa-utils glu minizip \
      rclone fuse3 fuse2 uv python openssh qemu-guest-agent sudo libfaketime \
      python-evdev grim wf-recorder ffmpeg tailscale zram-generator \
      noto-fonts ttf-dejavu \
 && pacman -Scc --noconfirm

# Recheck the headless clock fix before replacing a newer distribution package.
RUN --mount=type=bind,from=build-aquamarine,source=/home/builder/aquamarine,target=/aquamarine \
    case "$(pacman -Q aquamarine)" in \
      'aquamarine 0.16.0-1'|'aquamarine 0.16.0-2') ;; \
      *) echo 'Recheck the headless clock patch against the installed Aquamarine release.' >&2; exit 1 ;; \
    esac \
 && pacman -U --noconfirm /aquamarine/aquamarine-0.16.0-2.1-*.pkg.tar.* \
 && test "$(pacman -Q aquamarine)" = 'aquamarine 0.16.0-2.1'

# Install the VM and native Linux Vulkan drivers from the same patched Mesa build.
RUN --mount=type=bind,from=mesa-packages,source=/,target=/mesa-out \
    cd /mesa-out && installed="" \
 && for file in *.pkg.tar.*; do \
      name=$(pacman -Qp "$file" | cut -d' ' -f1); \
      case "${name#lib32-}" in \
        mesa|vulkan-virtio|vulkan-radeon|vulkan-intel|vulkan-nouveau|vulkan-mesa-implicit-layers) ;; \
        *) pacman -Qq "$name" >/dev/null 2>&1 || continue ;; \
      esac; \
      installed="$installed $file"; \
    done \
 && echo "installing Gamer Mesa packages:$installed" \
 && pacman -U --noconfirm $installed \
 && for driver in virtio radeon intel nouveau; do \
      test -s "/usr/share/vulkan/icd.d/${driver}_icd.json" && test -s "/usr/lib/libvulkan_${driver}.so" || exit 1; \
    done \
 && printf 'IgnorePkg = %s\n' "$(pacman -Qqp $installed | tr '\n' ' ')" > /etc/gamer-mesa.conf \
 && sed -i '/^\[options\]/a Include = /etc/gamer-mesa.conf' /etc/pacman.conf

RUN --mount=type=bind,from=build-display-info3,source=/home/builder/out,target=/compat \
    for library in /compat/lib*/libdisplay-info.so.3; do \
      target="/usr/${library#/compat/}"; \
      if [ ! -e "$target" ]; then \
        install -Dm755 "$library" "$target" && install -Dm644 /compat/LICENSE /usr/share/licenses/libdisplay-info3/LICENSE || exit 1; \
      fi; \
    done

# A sharun AppImage can load its own Mesa instead of the drivers tested at boot.
# Point sharun at a private prefix because /usr would also replace unrelated application libraries.
RUN python3 - <<'PY'
from pathlib import Path
import subprocess

prefix = Path('/usr/lib/gamer/mesa')
files = subprocess.check_output(['pacman', '-Qlq', 'mesa', 'vulkan-virtio'], text=True)
for name in files.splitlines():
    source = Path(name)
    if name.startswith(('/usr/lib/', '/usr/share/')) and source.is_file():
        link = prefix / source.relative_to('/usr')
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(source)
for required in ('lib/libEGL_mesa.so.0', 'lib/libGLX_mesa.so.0', 'lib/libvulkan_virtio.so', 'share/vulkan/icd.d/virtio_icd.json'):
    if not (prefix / required).is_file():
        raise SystemExit(f'Missing Mesa provider file: {required}')
PY

# Punktfunk: upstream's signed package on x86-64, the files compiled above on arm64. The version
# check fails the build when upstream's repository has moved past PUNKTFUNK_VERSION, so both
# architectures always carry the same release.
ARG PUNKTFUNK_VERSION=0.49.0
RUN if [ "$TARGETARCH" = amd64 ]; then \
      curl -fsS https://git.unom.io/api/packages/unom/arch/repository.key | pacman-key --add - \
      && pacman-key --lsign-key E0CA04465C99C936E0B0C6510A317015A34DDD69 \
      && printf '\n[punktfunk]\nServer = https://git.unom.io/api/packages/unom/arch/$repo/$arch\n' >> /etc/pacman.conf \
      && pacman -Sy --noconfirm punktfunk-host && pacman -Scc --noconfirm \
      && pacman -Q punktfunk-host | grep -q " $PUNKTFUNK_VERSION-" \
         || { echo "punktfunk-host is not $PUNKTFUNK_VERSION: $(pacman -Q punktfunk-host)"; exit 1; }; \
    fi
COPY --from=punktfunk-files / /
COPY --from=build-vulkan-shader /home/builder/vulkan-shader/target/release/libgamer_vulkan_shader.so /usr/lib/gamer/libgamer_vulkan_shader.so
COPY --from=build-vulkan-shader /home/builder/vulkan-shader/VkLayer_GAMER_shader.json /usr/share/vulkan/implicit_layer.d/VkLayer_GAMER_shader.json
COPY --from=build-opengl-shader /home/builder/opengl-shader/target/release/libgamer_opengl_shader.so /usr/lib/gamer/libgamer_opengl_shader.so
COPY --from=build-virtio-gpu /out/ /usr/lib/gamer/virtio-gpu/

RUN useradd -m -u 1000 -G video,input,render,audio,wheel gamer \
 && echo 'gamer ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/gamer && chmod 440 /etc/sudoers.d/gamer \
 && mkdir -p /var/lib/systemd/linger && touch /var/lib/systemd/linger/gamer
COPY image/rootfs/ /
# CI passes the release name; a local build is "dev".
ARG GAMER_IMAGE_VERSION=dev
# The link is made here and not kept in image/rootfs, because Git for Windows checks a symlink
# out as a text file, and Punktfunk then cannot create its folder.
RUN ln -s /var/lib/gamer/punktfunk /home/gamer/.config/punktfunk \
 # Mesa reads /etc/drirc in every program, also in an AppImage's own Mesa. gamer-opengl-driver
 # writes the target at each start of the compositor.
 && ln -s /run/gamer/drirc /etc/drirc \
 && chown -R gamer:gamer /home/gamer \
 # Nobody answers systemd-firstboot's console questions on a runtime machine, and it blocks boot.
 && ln -sf /usr/share/zoneinfo/UTC /etc/localtime && echo LANG=C.UTF-8 > /etc/locale.conf \
 && echo KEYMAP=us > /etc/vconsole.conf && systemctl mask systemd-firstboot.service \
 && systemctl enable getty@tty1 sshd systemd-networkd systemd-resolved systemd-timesyncd qemu-guest-agent gamer-state gamer-pad-broker tailscaled \
 && mkdir -p /var/lib/gamer && echo "$GAMER_IMAGE_VERSION" > /etc/gamer-image-version \
 && systemctl --global enable punktfunk-host.service gamer-screens.service pipewire.socket pipewire-pulse.socket wireplumber.service \
 && kernel=$(ls /usr/lib/modules | head -1) \
 # depmod prefers a module under updates/ to the kernel package's own.
 && [ "$(cat /usr/lib/gamer/virtio-gpu/release)" = "$kernel" ] \
 && install -D /usr/lib/gamer/virtio-gpu/virtio-gpu.ko.zst "/usr/lib/modules/$kernel/updates/virtio-gpu.ko.zst" \
 && depmod "$kernel" \
 && mkinitcpio -k "$kernel" -g /boot/initramfs-gamer.img \
 && pacman -Q > /usr/share/gamer-image-packages.txt

# As a container the image has no init of its own yet; the Linux host path is not tested.
USER gamer
WORKDIR /home/gamer
# Session applications load these versioned libraries by name, not by package name.
RUN python -c 'import ctypes; ctypes.CDLL("libGLU.so.1"); ctypes.CDLL("libminizip.so.1"); ctypes.CDLL("libaquamarine.so.15"); ctypes.CDLL("libvulkan_virtio.so")'
# The 32-bit loader rejects missing dependencies and wrong ELF classes without needing a GPU.
RUN if [ "$TARGETARCH" = amd64 ]; then \
      for library in libGL.so.1 libEGL_mesa.so.0 libvulkan.so.1 \
                     libvulkan_virtio.so libvulkan_radeon.so libvulkan_intel.so libvulkan_nouveau.so; do \
        /usr/lib32/ld-linux.so.2 --list "/usr/lib32/$library" || exit 1; \
      done; \
    fi
CMD ["/bin/bash"]
