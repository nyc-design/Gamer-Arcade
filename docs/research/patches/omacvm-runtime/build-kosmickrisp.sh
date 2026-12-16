#!/bin/bash
# Builds KosmicKrisp, Mesa's Vulkan driver on Metal, for the Mac runtime from a pinned commit
# of liminavm/mesa (branch limina-kk). That branch adds geometry shaders, transform feedback,
# non-solid fill and wide lines to KosmicKrisp, which emulators and OpenGL 4.6 in the guest need.
# Usage: build-kosmickrisp.sh <output directory>
# Needs Xcode 26 or newer and Homebrew's llvm, bison, spirv-llvm-translator, spirv-tools, pkgconf.
set -euo pipefail

mesa_commit=544c046482949a47af927c5161a8eba66196059c
mesa_sha256=e173be8e7cac2cabffd84563e70dbf2c14f95ba17cd7596a1d066a8dac8f0347
output_directory=${1:?usage: build-kosmickrisp.sh <output directory>}
patch_directory=$(cd "$(dirname "$0")" && pwd)
work=${GAMER_KOSMICKRISP_WORK:-$(mktemp -d)}
brew_prefix=$(brew --prefix)

mkdir -p "$work" "$output_directory"
cd "$work"
if [ ! -d "mesa-$mesa_commit" ]; then
  curl --fail --location --silent --show-error --output mesa.tar.gz "https://github.com/liminavm/mesa/archive/$mesa_commit.tar.gz"
  [ "$(shasum -a 256 mesa.tar.gz | cut -d' ' -f1)" = "$mesa_sha256" ] || { echo "checksum mismatch for Mesa $mesa_commit" >&2; exit 1; }
  tar -xzf mesa.tar.gz
  for mesa_patch in "$patch_directory"/mesa-kosmickrisp-*.patch; do
    [ -f "$mesa_patch" ] && patch -s -p1 -d "mesa-$mesa_commit" < "$mesa_patch"
  done
fi
source_directory=$work/mesa-$mesa_commit

python3 -m venv "$work/venv"
"$work/venv/bin/pip" -q install --disable-pip-version-check meson==1.9.0 ninja mako pyyaml packaging setuptools
export PATH="$work/venv/bin:$brew_prefix/opt/llvm/bin:$brew_prefix/opt/bison/bin:$PATH"
common=(--wrap-mode=nodownload -Dgallium-drivers= -Dopengl=false -Dgles1=disabled -Dgles2=disabled
  -Dglx=disabled -Degl=disabled -Dgbm=disabled -Dvideo-codecs= -Dtools= -Dvulkan-layers= -Dbuild-tests=false)

# First Mesa's OpenCL C compiler, which needs LLVM and only runs during the build.
meson setup "$work/build-clc" "$source_directory" --prefix="$work/clc" --buildtype=release "${common[@]}" \
  -Dplatforms= -Dvulkan-drivers= -Dllvm=enabled -Dmesa-clc=enabled -Dinstall-mesa-clc=true -Dmesa-clc-bundle-headers=enabled
ninja -C "$work/build-clc"
meson install -C "$work/build-clc" --no-rebuild > /dev/null

# Then the driver without LLVM, so that the library links only what macOS has.
export PATH="$work/clc/bin:$PATH" MACOSX_DEPLOYMENT_TARGET=26.0
meson setup "$work/build-kk" "$source_directory" --prefix=/opt/gamer-kosmickrisp --libdir=lib --buildtype=release -Db_ndebug=true \
  "${common[@]}" -Dvulkan-drivers=kosmickrisp -Dplatforms=macos -Dllvm=disabled -Dmesa-clc=system -Dspirv-tools=disabled -Dzstd=disabled
ninja -C "$work/build-kk"

driver=$work/build-kk/src/kosmickrisp/vulkan/libvulkan_kosmickrisp.dylib
if otool -L "$driver" | sed 1,2d | awk '{print $1}' | grep -v '^/usr/lib/\|^/System/Library/'; then
  echo "the driver links a library that is not part of macOS" >&2; exit 1
fi
install_name_tool -id @rpath/libvulkan_kosmickrisp.dylib "$driver"
codesign -f -s - "$driver"
install -m 0755 "$driver" "$output_directory/libvulkan_kosmickrisp.dylib"
echo "built $output_directory/libvulkan_kosmickrisp.dylib from liminavm/mesa $mesa_commit"
