#!/bin/sh
set -eu
: "${ASC_USERNAME:?set ASC_USERNAME}"
: "${ASC_APP_PASSWORD:?set ASC_APP_PASSWORD to an app-specific password}"
: "${ASC_PROVIDER_PUBLIC_ID:?set ASC_PROVIDER_PUBLIC_ID}"
ipa=${1:?usage: upload_and_poll.sh /path/to/app.ipa}
output=$(xcrun altool --upload-app -f "$ipa" -t ios \
  -u "$ASC_USERNAME" -p '@env:ASC_APP_PASSWORD' \
  --provider-public-id "$ASC_PROVIDER_PUBLIC_ID" 2>&1) || { printf '%s\n' "$output" >&2; exit 1; }
printf '%s\n' "$output"
delivery=$(printf '%s\n' "$output" | sed -n 's/^Delivery UUID: //p' | tail -1)
[ -n "$delivery" ] || { echo 'error: no Delivery UUID returned' >&2; exit 1; }
xcrun altool --build-status --delivery-id "$delivery" \
  -u "$ASC_USERNAME" -p '@env:ASC_APP_PASSWORD' \
  --provider-public-id "$ASC_PROVIDER_PUBLIC_ID"
