#!/bin/bash
# Build the Mac virtualization package from a clean copy of the pinned OmacVM runtime sources.
set -euo pipefail

revision=a039f51071eb8209fd4a39f43d6b8c0ad6e2d78a
output=${1:?usage: hosts/macos/build.sh OUTPUT_DIRECTORY [--check]}
[[ $(uname -m) == arm64 && $(uname -s) == Darwin ]] || { echo 'Apple silicon is required.' >&2; exit 1; }
[[ $# == 1 || ( $# == 2 && $2 == --check ) ]] || exit 2
mkdir -p "$output"
output=$(cd "$output" && pwd -P)
builder=$(cd "$(dirname "$0")" && pwd -P)
export GAMER_MAC_PATCHES="$builder/patches"
export GAMER_PATCHES
GAMER_PATCHES=$(cd "$builder/../../docs/research/patches/omacvm-runtime" && pwd -P)
work=$(mktemp -d "$output/.omacvm.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
source_tree=${OMACVM_SOURCE:-}
if [[ -z $source_tree ]]; then
  source_tree="$work/upstream"
  git init -q "$source_tree"
  git -C "$source_tree" fetch -q --depth=1 https://github.com/gillesgoetsch/OmacVM.git "$revision"
fi
git -C "$source_tree" archive "$revision" app/runtime LICENSE | tar -xf - -C "$work"
cd "$work"
# Use the pinned builder's own relocation, signing, license collection and regression tests.
patch -F0 -p1 -f -i "$builder/patches/omacvm-build.patch"
patch -F0 -p1 -f -i "$GAMER_MAC_PATCHES/venus-image-content.patch"
patch -F0 -p1 -f -i "$GAMER_MAC_PATCHES/venus-sampler-anisotropy.patch"
patch -F0 -p1 -f -i "$GAMER_MAC_PATCHES/test-iosurface-sampling.patch"
cd app/runtime
cp "$GAMER_MAC_PATCHES/venus-image-content.inc" Tests/virgl/
glslangValidator -V "$GAMER_MAC_PATCHES/content.vert" --vn vertexCode -o Tests/virgl/content-vert.h
glslangValidator -V "$GAMER_MAC_PATCHES/content.frag" --vn fragmentCode -o Tests/virgl/content-frag.h
# Register the driver patches with both upstream manifest checks.
while read -r digest driver_patch; do
  cp "$GAMER_MAC_PATCHES/$driver_patch" patches/
  printf '%s  %s\n' "$digest" "$driver_patch" >> patches/SHA256SUMS
done <<'PATCHES'
cd1483ea9aefce7cc98cd9ad945a5b83420818b4bad2695f00485b859da9b989  mesa-kosmickrisp-allocator-lifetime.patch
86f28eee48434a4a5aaf50aeb8e5ec46765e28ae31ce737c62d499e2a77f4b8f  mesa-kosmickrisp-guard-label.patch
PATCHES
(cd patches && shasum -a 256 -c --quiet SHA256SUMS)
export CC=cc CXX=c++ OBJC=cc OMACVM_FIRMWARE=qemu OMACVM_RUNTIME_KOSMICKRISP=1
unset OMACVM_KOSMICKRISP_FROM OMACVM_RUNTIME_KEEP_WORK OMACVM_RUNTIME_KEEP_SCRATCH
bash -n build-qemu-gpu-runtime.sh
./build-kosmickrisp.sh --check
if [[ ${2:-} == --check ]]; then
  echo "Verified the OmacVM $revision recipe and Mac build prerequisites."
  exit 0
fi
archive=gamer-runtime-darwin-arm64.tar.gz
[[ ! -e $output/$archive ]] || { echo "Choose a new output directory for $archive." >&2; exit 1; }
./build-qemu-gpu-runtime.sh ${OMACVM_ARCHIVES:+--archive-dir "$OMACVM_ARCHIVES"}
cd .build/qemu-gpu-runtime
# The Arcade launcher uses the app's executable name, not the upstream build's filename.
mv bin/qemu-system-aarch64 bin/OmacVM
codesign --verify --strict bin/OmacVM
bin/OmacVM --version
test -s share/vulkan/icd.d/kosmickrisp_mesa_icd.json
test -s lib/libvulkan_kosmickrisp.dylib
test -s lib/libvirglrenderer.1.dylib
mkdir -p share/licenses
cp "$work/LICENSE" share/licenses/OmacVM.txt
COPYFILE_DISABLE=1 tar -czf "$work/$archive" bin lib share
mv "$work/$archive" "$output/"
cd "$output"
shasum -a 256 "$archive"
