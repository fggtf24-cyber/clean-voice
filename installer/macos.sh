#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -m)" == arm64 && "$(uname -s)" == Darwin ]]
version=$(awk -F '"' '/^version = /{print $2; exit}' Cargo.toml)
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
mkdir -p dist
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
chmod 755 "$stage"
id=io.github.fggtf24-cyber.clean-voice
for format in vst3 clap; do
    folder=$(echo "$format" | tr '[:lower:]' '[:upper:]')
    bundle="$stage/$folder/Clean Voice.$format"
    mkdir -p "$stage/$folder"
    ditto "target/bundled/Clean Voice.$format" "$bundle"
    info="$bundle/Contents/Info.plist"
    plutil -replace CFBundleIdentifier -string "$id.$format" "$info"
    plutil -replace CFBundleVersion -string "$version" "$info"
    plutil -replace CFBundleShortVersionString -string "$version" "$info"
    lipo "$bundle/Contents/MacOS/Clean Voice" -verify_arch arm64
    codesign --force --sign - "$bundle"
    codesign --verify --strict --verbose "$bundle"
done

pkgbuild --root "$stage" --identifier "$id" --version "$version" \
    --install-location /Library/Audio/Plug-Ins --ownership recommended \
    "dist/CleanVoice-$version-macOS-arm64.pkg"
