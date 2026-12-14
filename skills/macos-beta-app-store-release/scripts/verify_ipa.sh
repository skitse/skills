#!/bin/sh
set -eu
ipa=${1:?usage: verify_ipa.sh /path/to/app.ipa}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
unzip -q "$ipa" -d "$work"
app=$(find "$work/Payload" -maxdepth 1 -name '*.app' -type d -print -quit)
[ -n "$app" ] || { echo 'error: no app bundle in IPA' >&2; exit 2; }
failed=0
for bundle in "$app" "$app"/PlugIns/*.appex; do
  [ -d "$bundle" ] || continue
  echo "== $(basename "$bundle") =="
  if ! codesign --verify --deep --strict "$bundle"; then failed=1; continue; fi
  authority=$(codesign -dvv "$bundle" 2>&1 | sed -n 's/^Authority=//p' | head -1)
  printf 'Authority: %s\n' "$authority"
  printf '%s' "$authority" | grep -q 'Apple Distribution' || { echo 'error: not distribution-signed' >&2; failed=1; }
  entitlements="$work/$(basename "$bundle").entitlements.plist"
  codesign -d --entitlements :- "$bundle" > "$entitlements" 2>/dev/null || true
  task_allow=$(plutil -extract get-task-allow raw -o - "$entitlements" 2>/dev/null || printf 'false')
  [ "$task_allow" = 'false' ] || { echo 'error: get-task-allow=true' >&2; failed=1; }
  if [ -n "${REQUIRED_ENTITLEMENT:-}" ]; then
    plutil -extract "$REQUIRED_ENTITLEMENT" raw -o - "$entitlements" >/dev/null 2>&1 || { echo "error: missing $REQUIRED_ENTITLEMENT" >&2; failed=1; }
  fi
done
[ "$failed" -eq 0 ] || exit 1
echo 'IPA verification passed.'
