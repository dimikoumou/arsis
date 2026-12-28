#!/bin/zsh
# Build "TrackSense Studio.app" into ~/Applications (and optionally add it to the Dock: --dock).
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP="$HOME/Applications/TrackSense Studio.app"
TMP="$(mktemp -d)"
mkdir -p "$TMP/TrackSense Studio.app/Contents/MacOS" "$TMP/TrackSense Studio.app/Contents/Resources"
swiftc -O "$DIR/tools/studio_app/main.swift" -o "$TMP/TrackSense Studio.app/Contents/MacOS/TrackSense Studio" \
  -framework Cocoa -framework WebKit
"$DIR/.venv/bin/python" "$DIR/tools/studio_app/make_icon.py" "$TMP/AppIcon.iconset"
iconutil -c icns "$TMP/AppIcon.iconset" -o "$TMP/TrackSense Studio.app/Contents/Resources/AppIcon.icns"
VER="$("$DIR/.venv/bin/python" -c 'import sys; sys.path.insert(0, "'"$DIR"'"); import tracksense; print(tracksense.__version__)')"
cat > "$TMP/TrackSense Studio.app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>TrackSense Studio</string>
  <key>CFBundleDisplayName</key><string>TrackSense Studio</string>
  <key>CFBundleIdentifier</key><string>local.tracksense.studio</string>
  <key>CFBundleExecutable</key><string>TrackSense Studio</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VER</string>
  <key>CFBundleVersion</key><string>$VER</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSApplicationCategoryType</key><string>public.app-category.music</string>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
  <key>TSProjectDir</key><string>$DIR</string>
</dict></plist>
PLIST
codesign --force --deep -s - "$TMP/TrackSense Studio.app" >/dev/null 2>&1 || true
mkdir -p "$HOME/Applications"
rm -rf "$APP"
mv "$TMP/TrackSense Studio.app" "$APP"
rm -rf "$TMP"
echo "built: $APP"
if [[ "${1:-}" == "--dock" ]]; then
  if ! defaults read com.apple.dock persistent-apps | grep -q "TrackSense%20Studio.app"; then
    defaults write com.apple.dock persistent-apps -array-add "<dict><key>tile-data</key><dict><key>file-data</key><dict><key>_CFURLString</key><string>file://${APP// /%20}/</string><key>_CFURLStringType</key><integer>15</integer></dict></dict></dict>"
    killall Dock
    echo "added to the Dock"
  fi
fi
