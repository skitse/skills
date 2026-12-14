#!/bin/sh
set -eu
archive=${1:?usage: patch_archive_build_machine.sh /path/to/archive.xcarchive PUBLIC_MACOS_BUILD}
public_build=${2:?usage: patch_archive_build_machine.sh /path/to/archive.xcarchive PUBLIC_MACOS_BUILD}
applications="$archive/Products/Applications"
app=$(find "$applications" -maxdepth 1 -name '*.app' -type d -print -quit)
[ -n "$app" ] || { echo "error: no app bundle found" >&2; exit 2; }
for plist in "$app/Info.plist" "$app"/PlugIns/*.appex/Info.plist; do
  [ -f "$plist" ] || continue
  /usr/libexec/PlistBuddy -c "Set :BuildMachineOSBuild $public_build" "$plist"
  printf 'patched %s\n' "$plist"
done
echo 'Only BuildMachineOSBuild was changed. Export with automatic App Store signing next.'
