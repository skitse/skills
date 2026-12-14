---
name: macos-beta-app-store-release
description: Package, validate, and upload iOS App Store builds from a beta macOS host. Use for public-Xcode archives, beta-host ITMS-90111 diagnosis, BuildMachineOSBuild-only archive correction, App Store signing verification, App Store Connect upload, and processing-status checks.
---

# macOS Beta App Store Release

Use this workflow for a release candidate built on beta macOS. Keep credentials, exported IPAs, delivery identifiers, bundle IDs, team IDs, and provider IDs out of Git and shared logs.

## Workflow

1. **Set a new build number** for every target that ships in the archive. Do not reuse an uploaded build number for the same marketing version.
2. **Verify the toolchain.** Use a public Xcode release and public iOS SDK. Check `xcodebuild -version`, `xcodebuild -showsdks`, and that an Apple Distribution identity exists.
3. **Archive** using a generic iOS destination and automatic signing.
4. **Inspect the archive** with `scripts/inspect_archive.sh`. Check the main app and every embedded extension.
5. **Diagnose ITMS-90111 before patching.** Only continue if Xcode/SDK/Mach-O values are public while `BuildMachineOSBuild` alone identifies the beta host.
6. **Correct only the archive's `BuildMachineOSBuild`** to the current public macOS build using `scripts/patch_archive_build_machine.sh`. Never change SDK/Xcode values, Mach-O metadata, deployment targets, entitlements, bundle IDs, or source code as a workaround.
7. **Export with automatic App Store signing** so changed archive bundles are re-signed.
8. **Verify the final IPA** with `scripts/verify_ipa.sh`. Set `REQUIRED_ENTITLEMENT` only when the product requires a specific capability across all bundles.
9. **Upload and poll** with `scripts/upload_and_poll.sh`. Supply Apple credentials only through environment variables or a secure keychain mechanism; never put them in commands, files, or Git.
10. **Record only non-secret evidence**: build number, public toolchain values, IPA validation, Delivery UUID, and App Store Connect processing status.

## Stop conditions

Stop and investigate instead of adding patches when:

- the archive used beta Xcode or a beta iOS SDK;
- any bundle has different Xcode/SDK provenance from the app;
- the final IPA is development-signed or has `get-task-allow=true`;
- required entitlements are missing;
- App Store Connect rejects a public-toolchain archive from a non-beta macOS host.

## Resources

- `scripts/inspect_archive.sh`: print provenance from the app and extensions.
- `scripts/patch_archive_build_machine.sh`: make the sole allowed beta-host metadata correction.
- `scripts/verify_ipa.sh`: validate signatures, distribution signing, and entitlement safety.
- `scripts/upload_and_poll.sh`: upload with environment-provided credentials and query the returned delivery.
- `references/itms90111.md`: decision boundary for beta-macOS archive recovery.
