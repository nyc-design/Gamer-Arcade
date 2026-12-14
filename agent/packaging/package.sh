#!/usr/bin/env bash
# Builds the installers of one platform into agent/dist/ from the release build that has the
# `tray` feature. Usage: package.sh <linux-x86_64|linux-arm64|macos-arm64|windows-x86_64>
set -euo pipefail
cd "$(dirname "$0")/.."

platform=$1
# Every package carries this uv release, so a host needs no uv of its own.
UV_VERSION=0.13.15
APPIMAGETOOL_VERSION=1.9.1
version=$(sed -n 's/^version = "\(.*\)"/\1/p' Cargo.toml | head -n 1)
release=target/release
work=target/package
rm -rf "$work" dist
mkdir -p "$work" dist

case "$platform" in
  linux-x86_64) uv_archive=uv-x86_64-unknown-linux-gnu.tar.gz ;;
  linux-arm64) uv_archive=uv-aarch64-unknown-linux-gnu.tar.gz ;;
  macos-arm64) uv_archive=uv-aarch64-apple-darwin.tar.gz ;;
  windows-x86_64) uv_archive=uv-x86_64-pc-windows-msvc.zip ;;
  *) echo "unknown platform: $platform" >&2; exit 2 ;;
esac

# Download uv and compare it with the checksum file of the same release.
uv_release="https://github.com/astral-sh/uv/releases/download/$UV_VERSION"
curl --fail --silent --show-error --location --retry 3 -o "$work/$uv_archive" "$uv_release/$uv_archive"
curl --fail --silent --show-error --location --retry 3 -o "$work/$uv_archive.sha256" "$uv_release/$uv_archive.sha256"
expected=$(cut -d ' ' -f 1 "$work/$uv_archive.sha256")
if command -v sha256sum > /dev/null; then
  actual=$(sha256sum "$work/$uv_archive" | cut -d ' ' -f 1)
else
  actual=$(shasum -a 256 "$work/$uv_archive" | cut -d ' ' -f 1)
fi
if [ -z "$expected" ] || [ "$expected" != "$actual" ]; then
  echo "uv checksum mismatch: expected '$expected', got '$actual'" >&2
  exit 1
fi
mkdir "$work/uv"
case "$uv_archive" in
  # Git Bash on the Windows runner has no unzip; 7z is installed there.
  *.zip) 7z x -y "-o$work/uv" "$work/$uv_archive" > /dev/null ;;
  *) tar -xzf "$work/$uv_archive" -C "$work/uv" ;;
esac
uv=$(find "$work/uv" -type f \( -name uv -o -name uv.exe \) | head -n 1)
[ -n "$uv" ] || { echo "the uv archive has no uv program" >&2; exit 1; }

case "$platform" in
  macos-arm64)
    app="$work/dmg/Gamer Arcade.app"
    mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
    cp "$release/gamer-arcade-agent" "$uv" "$app/Contents/MacOS/"
    iconset="$work/icon.iconset"
    mkdir "$iconset"
    for size in 16 32 128 256; do
      sips -z "$size" "$size" assets/icon.png --out "$iconset/icon_${size}x${size}.png" > /dev/null
    done
    iconutil -c icns "$iconset" -o "$app/Contents/Resources/icon.icns"
    cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Gamer Arcade</string>
  <key>CFBundleIdentifier</key><string>com.gamer.arcade-agent</string>
  <key>CFBundleExecutable</key><string>gamer-arcade-agent</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$version</string>
  <key>CFBundleVersion</key><string>$version</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <!-- A menu bar application: no Dock icon and no main window. -->
  <key>LSUIElement</key><true/>
</dict></plist>
PLIST
    # Ad-hoc signature: Apple silicon refuses unsigned code. The application is not notarised.
    codesign --force --sign - "$app/Contents/MacOS/uv"
    codesign --force --sign - "$app"
    ln -s /Applications "$work/dmg/Applications"
    # hdiutil sometimes fails with "Resource busy" on a CI runner, so it gets three tries.
    for attempt in 1 2 3; do
      if hdiutil create -volname "Gamer Arcade" -srcfolder "$work/dmg" -ov -format UDZO \
        "dist/Gamer-Arcade-$version-macos-arm64.dmg"; then
        break
      fi
      [ "$attempt" -lt 3 ] || exit 1
      sleep 5
    done
    ;;

  windows-x86_64)
    mkdir "$work/files"
    cp "$release/gamer-arcade-agent.exe" "$uv" "$work/files/"
    if ! command -v makensis > /dev/null; then
      export PATH="$PATH:/c/Program Files (x86)/NSIS"
      command -v makensis > /dev/null || choco install nsis -y --no-progress
    fi
    makensis -V2 "-DVERSION=$version" "-DSOURCE=$(cygpath -w "$PWD/$work/files")" \
      "-DOUTFILE=$(cygpath -w "$PWD/dist/Gamer-Arcade-$version-windows-x86_64-setup.exe")" \
      packaging/installer.nsi
    ;;

  linux-*)
    multiarch=$(dpkg-architecture -qDEB_HOST_MULTIARCH)
    deb_arch=$(dpkg --print-architecture)
    machine=$(uname -m)

    root="$work/deb"
    mkdir -p "$root/DEBIAN" "$root/usr/lib/gamer-arcade" "$root/usr/bin" \
      "$root/usr/share/applications" "$root/etc/xdg/autostart" \
      "$root/usr/share/icons/hicolor/256x256/apps"
    # uv stays beside the agent, where the agent looks for it; the name on PATH is a link.
    install -m 755 "$release/gamer-arcade-agent" "$uv" "$root/usr/lib/gamer-arcade/"
    ln -s ../lib/gamer-arcade/gamer-arcade-agent "$root/usr/bin/gamer-arcade-agent"
    install -m 644 packaging/gamer-arcade.desktop "$root/usr/share/applications/"
    install -m 644 packaging/gamer-arcade.desktop "$root/etc/xdg/autostart/"
    install -m 644 assets/icon.png "$root/usr/share/icons/hicolor/256x256/apps/gamer-arcade.png"
    cat > "$root/DEBIAN/control" <<CONTROL
Package: gamer-arcade
Version: $version
Architecture: $deb_arch
Maintainer: nyc-design <neil@tapiavala.com>
Depends: libc6 (>= 2.39), libgtk-3-0t64 | libgtk-3-0, libayatana-appindicator3-1, zenity | kdialog, openssh-client
Section: games
Priority: optional
Description: Gamer Arcade Agent with a tray icon
 Runs the Gamer backend's signed commands on this arcade and starts when the user signs in.
CONTROL
    dpkg-deb --root-owner-group --build "$root" "dist/gamer-arcade_${version}_${deb_arch}.deb"

    appdir="$work/AppDir"
    mkdir -p "$appdir/usr/bin" "$appdir/usr/lib"
    install -m 755 "$release/gamer-arcade-agent" "$uv" "$appdir/usr/bin/"
    # The tray library and the libraries only it needs. GTK 3 itself comes from the host.
    for library in libayatana-appindicator3 libayatana-indicator3 libayatana-ido3-0.4 \
      libdbusmenu-glib libdbusmenu-gtk3; do
      cp -a "/usr/lib/$multiarch/$library".so.* "$appdir/usr/lib/"
    done
    cp packaging/gamer-arcade.desktop "$appdir/"
    cp assets/icon.png "$appdir/gamer-arcade.png"
    cat > "$appdir/AppRun" <<'APPRUN'
#!/bin/sh
here=$(dirname "$(readlink -f "$0")")
export LD_LIBRARY_PATH="$here/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$here/usr/bin/gamer-arcade-agent" "$@"
APPRUN
    chmod 755 "$appdir/AppRun"
    appimagetool="$work/appimagetool"
    curl --fail --silent --show-error --location --retry 3 -o "$appimagetool" \
      "https://github.com/AppImage/appimagetool/releases/download/$APPIMAGETOOL_VERSION/appimagetool-$machine.AppImage"
    chmod 755 "$appimagetool"
    # A CI runner has no FUSE, so appimagetool unpacks itself instead of mounting itself.
    ARCH="$machine" APPIMAGE_EXTRACT_AND_RUN=1 "$appimagetool" --no-appstream "$appdir" \
      "dist/Gamer-Arcade-$version-$platform.AppImage"
    ;;
esac

ls -l dist
