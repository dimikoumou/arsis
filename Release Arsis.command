#!/bin/bash
# Makes the download for customers: a disk image, signed and checked by Apple if you have a developer account.
# Where to buy is asked from the website, so this copy stays good when the shop opens later ("Add payment.command").
# With an Apple Developer account, once in Terminal:  xcrun notarytool store-credentials arsis
# Without one it still makes a copy, but Macs warn before opening it. 20 songs are free; a key opens the rest.
set -euo pipefail
cd "$(dirname "$0")"
VER="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' arsis/brand.py)"
blank="$(/usr/bin/python3 -c 'import json; d=json.load(open("arsis/shop.json")); print(", ".join(k for k in ("site","support_email") if not d[k] or d[k].endswith(".example")))')"
ID="$(security find-identity -v -p codesigning | sed -n 's/.*"\(Developer ID Application: .*\)"/\1/p' | head -1)"
KIND="customer"
if [[ -n "$blank" ]]; then echo "Still empty in arsis/shop.json: $blank"; KIND="test"; fi
if [[ -z "$ID" && "$KIND" == customer ]]; then echo "No Apple Developer ID on this Mac: people will have to press Open Anyway once. A note about that goes in."; KIND="unsigned"; fi
if [[ "$KIND" == test ]]; then
  echo; echo "So this will be a TEST copy, not for sale. It goes on in 10 seconds; close this window to stop."; read -r -t 10 || true
fi
KEEP=""; if [[ -e dist/Arsis.app ]]; then KEEP="build/mine-$(date +%Y%m%d-%H%M%S).app"; mv dist/Arsis.app "$KEEP"; fi
back() { if [[ -n "$KEEP" && -e "$KEEP" ]]; then if [[ -e dist/Arsis.app ]]; then mv dist/Arsis.app "build/unfinished-$(date +%s).app"; fi; mv "$KEEP" dist/Arsis.app; fi; }
trap back EXIT                                 # your own copy always comes back, also when something fails
ARSIS_RELEASE=1 ARSIS_SIGN="$ID" ARSIS_QUIET=1 "./Build Arsis.command"
S="$(mktemp -d)"; mkdir "$S/Arsis"
mv dist/Arsis.app "$S/Arsis/"; ln -s /Applications "$S/Arsis/Applications"
NAME="dist/Arsis-$VER.dmg"; if [[ -z "$ID" ]]; then cp "launch/Read me first.txt" "$S/Arsis/"; fi
if [[ "$KIND" == test ]]; then NAME="dist/Arsis-$VER-test.dmg"; fi
hdiutil create -quiet -volname Arsis -srcfolder "$S/Arsis" -ov -format UDZO "$NAME"
if [[ -n "$ID" ]]; then
  codesign --force --timestamp -s "$ID" "$NAME"
  echo "Sending it to Apple to be checked (a few minutes)"
  xcrun notarytool submit "$NAME" --keychain-profile arsis --wait
  xcrun stapler staple "$NAME"
  spctl -a -t open --context context:primary-signature -v "$NAME"
fi
echo; echo "Done: $NAME ($(du -h "$NAME" | cut -f1 | tr -d ' '))"
if [[ "$KIND" != test ]]; then echo "This is the file for your Gumroad product, and the one to give to DJs."; fi
open -R "$NAME"
