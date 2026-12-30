#!/bin/bash
# The last step: puts your Gumroad product on the website and in the app. Run it again to change something.
set -euo pipefail
cd "$(dirname "$0")"
echo "Payment for Arsis. You need your product open in Gumroad. None of this is a password."
echo
echo "1. The link people buy from. In Gumroad: Share, or the address of your product page."
echo "   It looks like https://yourname.gumroad.com/l/arsis"
read -r -p "   Paste it: " LINK
echo
echo "2. The product ID. In Gumroad: open the product, Content, click the License key block."
read -r -p "   Paste it: " PRODUCT
echo
echo "3. Who sells it, for the terms page. The name on the Gumroad account (a parent, or a business name)."
read -r -p "   Name: " SELLER
echo
/usr/bin/python3 site/payment.py "$LINK" "$PRODUCT" "$SELLER"
/usr/bin/python3 site/build.py >/dev/null
NEW="$(mktemp -d)/Website.zip"
( cd site/public && /usr/bin/zip -qr "$NEW" . -x '.*' )
mv -f "$NEW" Website.zip
echo "Done. Website.zip now has a working Buy button."
echo "Last thing: drag Website.zip onto \"Drop files to deploy\" in Netlify (it opens now)."
echo "Then buy it yourself with a 100% off code and unlock the app with the key."
open "https://app.netlify.com/projects/arsis-app/overview"; open -R Website.zip
