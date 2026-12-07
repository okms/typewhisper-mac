#!/bin/bash
# Build the direct-distribution fork in its separate Debug data domain.
set -euo pipefail
cd "$(dirname "$0")/.."
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
scripts/ensure_metal_toolchain.sh
scripts/seed_onnxruntime_artifacts.sh

derived=.build/NO
xcodebuild build -project TypeWhisper.xcodeproj -scheme TypeWhisper \
    -configuration Debug -destination 'platform=macOS,arch=arm64' \
    -derivedDataPath "$derived" -skipPackagePluginValidation \
    -disableAutomaticPackageResolution CODE_SIGN_IDENTITY=- \
    CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO

product="$derived/Build/Products/Debug/TypeWhisper Dev.app"
# Keep the daily-use app outside DerivedData, where xcodebuild test injects XCTest bundles.
app="build/TypeWhisper NO.app"
mkdir -p "$app"
rsync -a --delete --delete-excluded --exclude='*.xctest' "$product/" "$app/"
for plugin in LocalLLMPlugin ParakeetPlugin; do
    test -x "$app/Contents/PlugIns/$plugin.bundle/Contents/MacOS/$plugin"
done
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
echo "$PWD/$app"
