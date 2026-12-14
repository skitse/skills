#!/bin/sh
set -eu
archive=${1:?usage: inspect_archive.sh /path/to/archive.xcarchive}
applications="$archive/Products/Applications"
app=$(find "$applications" -maxdepth 1 -name '*.app' -type d -print -quit)
[ -n "$app" ] || { echo "error: no app bundle found" >&2; exit 2; }
for plist in "$app/Info.plist" "$app"/PlugIns/*.appex/Info.plist; do
  [ -f "$plist" ] || continue
  printf '\n== %s ==\n' "$plist"
  for key in CFBundleIdentifier CFBundleShortVersionString CFBundleVersion DTXcode DTXcodeBuild DTSDKName DTPlatformVersion BuildMachineOSBuild; do
    value=$(/usr/libexec/PlistBuddy -c "Print :$key" "$plist" 2>/dev/null || printf '<missing>')
    printf '%s=%s\n' "$key" "$value"
  done
done
printf '\n== Mach-O build metadata ==\n'
find "$app" -type f -perm -111 -print0 | while IFS= read -r -d '' executable; do
  file -b "$executable" | rg -q 'Mach-O' || continue
  printf '\n-- %s --\n' "$executable"
  xcrun vtool -show-build "$executable"
done
