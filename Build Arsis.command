#!/bin/bash
# Makes "Arsis.app": one app with everything inside, that runs on a Mac with nothing installed.
# Needs once: Apple's command line tools (xcode-select --install) and uv. Internet for the libraries.
set -euo pipefail
cd "$(dirname "$0")"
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
mkdir -p "$APP/Contents/MacOS" "$E/bin" "$E/app" "$E/models/huggingface"

echo "1/6  Python"
uv python install 3.12 --install-dir "$B/python" >/dev/null
cp -R "$(ls -d "$B"/python/cpython-3.12*-macos-aarch64-none | head -1)/" "$E/python"
PY="$E/python/bin/python3"
find "$E/python/lib" -name EXTERNALLY-MANAGED -type f -delete

echo "2/6  Libraries (a few minutes the first time)"
uv pip install -q --python "$PY" --no-deps -r requirements.lock
uv pip install -q --python "$PY" cython==3.3.2
uv pip install -q --python "$PY" --no-deps --no-build-isolation "git+https://github.com/CPJKU/madmom@27f032e8947204902c675e5e341a3faf5dc86dae"
SP="$E/python/lib/python3.12/site-packages"
# madmom's model files are for non-commercial use only. The app does not use them: they must not ship.
find "${SP:?}/madmom/models" -type f ! -name '*.py' -delete
if find "${SP:?}/madmom" -name '*.pkl' | grep -q .; then echo "madmom models still there: stopping"; exit 1; fi
uv pip uninstall -q --python "$PY" cython

echo "3/6  Audio converter"
FF="$B/ffmpeg-n7.1"
if [[ ! -x "$FF/ffprobe" ]]; then
  [[ -d "$FF" ]] || git clone -q --depth 1 -b n7.1 https://github.com/FFmpeg/FFmpeg "$FF"
  ( cd "$FF" && ./configure --disable-everything --disable-autodetect --disable-doc --disable-network --disable-ffplay \
    --enable-ffmpeg --enable-ffprobe --enable-protocol=file,pipe --enable-demuxer=mp3,wav,aiff,flac,mov,aac \
    --enable-decoder=mp3,mp3float,aac,alac,flac,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s24be,pcm_s32le,pcm_s32be,pcm_f32le,pcm_u8 \
    --enable-parser=mpegaudio,aac,flac --enable-encoder=pcm_s16le,pcm_f32le --enable-muxer=wav,md5,pcm_f32le,pcm_s16le,null \
    --enable-filter=aresample,aformat,anull,atrim > configure.log && make -j8 > make.log 2>&1 )
fi
cp "$FF/ffmpeg" "$FF/ffprobe" "$E/bin/"

echo "4/6  Models"
HF="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
( cd "$DIR" && HF_HUB_CACHE="$E/models/huggingface" PYTHONPATH="$DIR" ARSIS_DATA="$WORK/check" ARSIS_LOGS="$WORK/check" "$PY" - "$HF" <<'PYEOF'
import os, shutil, sys
from arsis.natten_shim import install
install()
from allin1.models import load_pretrained_model
from demucs.hf import DEFAULT_NAMESPACE, hf_repo_name
from demucs.pretrained import get_model
have, dest = sys.argv[1], os.environ["HF_HUB_CACHE"]
for repo in ("taejunkim/allinone", f"{DEFAULT_NAMESPACE}/{hf_repo_name('htdemucs')}"):
    d = "models--" + repo.replace("/", "--")
    if os.path.isdir(os.path.join(have, d)):          # already on this Mac: no download
        shutil.copytree(os.path.join(have, d), os.path.join(dest, d), symlinks=True, dirs_exist_ok=True)
load_pretrained_model("harmonix-all", device="cpu")
get_model("htdemucs")
print("     models load")
PYEOF
)

echo "5/6  App"
cp -R arsis LICENSES.md "$E/app/"
find "${E:?}" -name '*.pyc' -type f -delete
cp mac/AppIcon.icns "$R/"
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
codesign --force --deep -s - "$APP" 2>/dev/null

echo "6/6  Checking it runs with nothing but itself"
( cd "$E/app" && env -i HOME="$HOME" PATH="$E/bin:/usr/bin:/bin" HF_HUB_OFFLINE=1 HF_HUB_CACHE="$E/models/huggingface" \
  PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR="$WORK/check/numba" MPLCONFIGDIR="$WORK/check/mpl" \
  ARSIS_DATA="$WORK/check" ARSIS_LOGS="$WORK/check" "$PY" -m arsis.selfcheck )

OUT="$DIR/dist/$APP_NAME.app"
[[ -e "$OUT" ]] && mv "$OUT" "$WORK/previous.app"
mv "$APP" "$OUT"
# the app's old name: put it away, so only one icon is left
if [[ -e "$DIR/dist/Pad Four.app" ]] && ! pgrep -f "Pad Four.app/Contents/MacOS" >/dev/null; then mv "$DIR/dist/Pad Four.app" "$WORK/"; fi
echo ""
echo "Done: $OUT ($(du -sh "$OUT" | cut -f1))"
open -R "$OUT"
