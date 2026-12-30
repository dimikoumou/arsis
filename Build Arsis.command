#!/bin/bash
# Makes "Arsis.app": one app with everything inside, that runs on a Mac with nothing installed.
# Needs once: Apple's command line tools (xcode-select --install) and uv. Internet for the libraries.
set -euo pipefail
cd "$(dirname "$0")"
export MACOSX_DEPLOYMENT_TARGET=14.0               # everything inside must run on macOS 14, whatever this Mac has
APP_NAME="Arsis"; BUNDLE_ID="app.arsis"; DIR="$PWD"
[[ -f arsis/brand.py && -f requirements.lock ]] || { echo "Keep this file in the Arsis folder."; exit 1; }
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
[[ "$(uname -m)" == arm64 ]] || { echo "Build this on a Mac with an Apple chip."; exit 1; }
command -v swiftc >/dev/null || { echo "Install Apple's tools first: xcode-select --install"; exit 1; }
command -v uv >/dev/null || { echo "Install uv first: brew install uv"; exit 1; }
VER="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' arsis/brand.py)"

# Everything is made in a new, empty folder. Old builds are never deleted, only left in build/.
B="$DIR/build"; WORK="$B/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$B" "$DIR/dist" "$WORK"
APP="$WORK/$APP_NAME.app"; R="$APP/Contents/Resources"; E="$R/engine"
mkdir -p "$APP/Contents/MacOS" "$E/bin" "$E/app"

echo "1/5  Python"
uv python install 3.12 --install-dir "$B/python" >/dev/null
cp -R "$(ls -d "$B"/python/cpython-3.12*-macos-aarch64-none | head -1)/" "$E/python"
PY="$E/python/bin/python3"
find "$E/python/lib" -name EXTERNALLY-MANAGED -type f -delete

echo "2/5  Libraries"
uv pip install -q --python "$PY" --python-platform aarch64-apple-darwin --only-binary :all: --no-deps -r requirements.lock
SP="$E/python/lib/python3.12/site-packages"
# parts of Python the app never uses
find "${E:?}/python/lib" -maxdepth 1 \( -name 'tcl*' -o -name 'tk*' -o -name 'itcl*' -o -name 'thread2*' \) -prune -exec find {} -delete \;
for d in idlelib tkinter turtledemo ensurepip; do if [[ -d "${E:?}/python/lib/python3.12/$d" ]]; then find "${E:?}/python/lib/python3.12/$d" -delete; fi; done
"$PY" credits.py "$SP" "$E/CREDITS.txt"

echo "3/5  Audio converter"
FF="$B/ffmpeg-n7.1-macos14"
if [[ ! -x "$FF/ffprobe" ]]; then
  [[ -d "$FF" ]] || git clone -q --depth 1 -b n7.1 https://github.com/FFmpeg/FFmpeg "$FF"
  ( cd "$FF" && ./configure --disable-everything --disable-autodetect --disable-doc --disable-network --disable-ffplay \
    --enable-ffmpeg --enable-ffprobe --enable-protocol=file,pipe --enable-demuxer=mp3,wav,aiff,flac,mov,aac \
    --enable-decoder=mp3,mp3float,aac,alac,flac,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s24be,pcm_s32le,pcm_s32be,pcm_f32le,pcm_u8 \
    --enable-parser=mpegaudio,aac,flac --enable-encoder=pcm_s16le,pcm_f32le --enable-muxer=wav,md5,pcm_f32le,pcm_s16le,null \
    --enable-filter=aresample,aformat,anull,atrim > configure.log && make -j8 > make.log 2>&1 )
fi
cp "$FF/ffmpeg" "$FF/ffprobe" "$E/bin/"
"$E/bin/ffmpeg" -hide_banner -version | head -1 | sed 's/^/     /'
MIN="$(vtool -show-build "$E/bin/ffmpeg" 2>/dev/null | awk '/minos/{print $2; exit}')"
case "$MIN" in 14*|13*|12*|11*|"") ;; *) echo "The audio converter needs macOS $MIN, but the app promises 14."; exit 1;; esac

echo "4/5  App"
cp -R arsis LICENSES.md "$E/app/"
# nothing in the app needs to know whose Mac made it
find "$E/python/bin" -type f ! -name 'python*' -delete
{ LC_ALL=C grep -rlI "$DIR" "$E" || true; } | while IFS= read -r f; do LC_ALL=C sed -i '' -e "s|$APP|/Arsis.app|g" -e "s|$DIR/build/python|/python|g" -e "s|$DIR|/Arsis|g" "$f"; done
"$PY" -m compileall -q -f -s "$E" -p "" --invalidation-mode unchecked-hash "$E/app" "$E/python/lib/python3.12" >/dev/null || true    # a quick start
cp mac/AppIcon.icns "$E/CREDITS.txt" "$R/"
swiftc -O mac/main.swift -o "$APP/Contents/MacOS/$APP_NAME" -target arm64-apple-macos14.0 -framework Cocoa -framework WebKit
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>$APP_NAME</string><key>CFBundleDisplayName</key><string>$APP_NAME</string>
<key>CFBundleIdentifier</key><string>$BUNDLE_ID</string><key>CFBundleExecutable</key><string>$APP_NAME</string>
<key>CFBundleIconFile</key><string>AppIcon</string><key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$VER</string><key>CFBundleVersion</key><string>$VER</string>
<key>LSMinimumSystemVersion</key><string>14.0</string><key>NSHighResolutionCapable</key><true/>
<key>LSApplicationCategoryType</key><string>public.app-category.music</string>
<key>NSDesktopFolderUsageDescription</key><string>To find your rekordbox export and your tracks.</string>
<key>NSDocumentsFolderUsageDescription</key><string>To find your rekordbox export and your tracks.</string>
<key>NSDownloadsFolderUsageDescription</key><string>To find your rekordbox export and your tracks.</string>
<key>NSRemovableVolumesUsageDescription</key><string>To read tracks on your external drives.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST
# On this Mac the app runs the code of this folder, so updates need no new build. Never in a copy for customers.
if [[ "${ARSIS_RELEASE:-}" != 1 ]]; then plutil -insert ArsisProject -string "$DIR" "$APP/Contents/Info.plist"; fi
sign() { local out; if ! out="$(codesign --force --timestamp --options runtime --entitlements mac/entitlements.plist -s "$ARSIS_SIGN" "$@" 2>&1)"; then echo "$out"; echo "Signing failed: $1"; return 1; fi; }
if [[ -n "${ARSIS_SIGN:-}" ]]; then                # for customers: every program inside is signed, then the app
  while IFS= read -r f; do if file -b "$f" | grep -q Mach-O; then sign "$f"; fi; done < <(find "$E" -type f \( -name '*.so' -o -name '*.dylib' -o -perm +111 \))
  sign "$APP"; codesign --verify --deep --strict "$APP"
else
  codesign --force --deep -s - "$APP" 2>/dev/null
fi

echo "5/5  Checking it runs with nothing but itself"
( cd "$E/app" && env -i HOME="$HOME" PATH="$E/bin:/usr/bin:/bin" \
  PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR="$WORK/check/numba" \
  ARSIS_DATA="$WORK/check" ARSIS_LOGS="$WORK/check" "$PY" -m arsis.selfcheck )

OUT="$DIR/dist/$APP_NAME.app"
[[ -e "$OUT" ]] && mv "$OUT" "$WORK/previous.app"
mv "$APP" "$OUT"
# the app's old name: put it away, so only one icon is left
if [[ -e "$DIR/dist/Pad Four.app" ]] && ! pgrep -f "Pad Four.app/Contents/MacOS" >/dev/null; then mv "$DIR/dist/Pad Four.app" "$WORK/"; fi
echo ""
echo "Done: $OUT ($(du -sh "$OUT" | cut -f1))"
if [[ -z "${ARSIS_QUIET:-}" ]]; then open -R "$OUT"; fi
