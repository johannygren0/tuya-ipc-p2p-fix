# Tuya IPC P2P – Malmberg camera for Home Assistant

This repository is a private working fork for getting the **Malmberg Tuya/Smart Life IP camera** working reliably in Home Assistant.

## Primary goal

A successful sign-in is only the first milestone. The end goal is that the Malmberg camera:

1. Authenticates against the correct Tuya account and data centre.
2. Is discovered and added as a Home Assistant camera device.
3. Establishes and maintains the native Tuya P2P video session.
4. Displays live video and snapshots in Home Assistant.
5. Reconnects cleanly after network or camera interruptions.

The integration must be tested end-to-end against the actual Malmberg camera before calling the task complete.

## Known investigation notes

- The Tuya/Smart Life app accepts the user's account credentials.
- Previous Home Assistant login attempts failed with country code 46 and Europe / Western Europe selections.
- A separate earlier screenshot showed country code 48. These observations must not be conflated.
- A previous diagnostic showed the account/device online and MQTT connected, while the stream allocation endpoint failed with a generic remote API error.
- The `a1-eu.lifeaiot.com` gateway resolved in earlier DNS checks.
- The `a1-we.lifeaiot.com` gateway returned DNS NXDOMAIN in earlier checks. The integration's region dropdown now excludes `we`, but this is not proof that `eu` is the correct region or that login is fixed.

## Current implementation

- The upstream Home Assistant integration source is present under `custom_components/tuya_ipc_p2p/`.
- The integration manifest pins `tuya-ipc-p2p-sdk==0.1.3`.
- The region selector excludes the known-unresolvable `we` option. The SDK itself still contains `we` in its region constants; this fork does not silently remap it to `eu`.
- A GitHub Actions workflow validates the manifest, compiles the integration, and checks that the pinned SDK imports on Python 3.13 and 3.14.

## Engineering priorities

1. Isolate login failures by stage: token request, password login, country code, region and gateway response.
2. Never log passwords, tokens, camera local keys or other credentials.
3. Preserve upstream protocol behavior unless a test demonstrates a defect.
4. Verify device discovery and P2P streaming, not just successful login.
5. Keep changes isolated from the upstream author's repository.

## Verification status

Static validation is automated in GitHub Actions. No live test against the user's Home Assistant instance or Malmberg camera has yet been performed. The task is not complete until live video and reconnect behavior are verified in Home Assistant.
