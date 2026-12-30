# Tuya IPC P2P – Malmberg camera for Home Assistant

This repository is a private working fork for getting the user's **Malmberg Tuya/Smart Life IP camera** working reliably in Home Assistant.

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
- Previous Home Assistant login attempts failed with both country code 46 and Europe / Western Europe selections.
- A previous diagnostic showed the camera/account online and MQTT connected, but the official Tuya stream allocation endpoint failed with a generic remote API error.
- The a1-eu.lifeaiot.com gateway resolved in earlier DNS checks.
- The a1-we.lifeaiot.com gateway returned DNS NXDOMAIN in earlier checks. The SDK's we region mapping therefore needs careful correction or removal; do not assume that changing the region alone fixes authentication.
- The screenshot from the earlier troubleshooting session showed country code 48, while a separate earlier test used 46. Keep these observations distinct.

## Engineering priorities

1. Reproduce and isolate the login failure: token request, password login, country code, region and gateway response.
2. Never log passwords, tokens, camera local keys or other credentials.
3. Preserve upstream protocol behavior unless a test demonstrates a defect.
4. Add offline tests for region/gateway selection and authentication error handling.
5. Verify device discovery and P2P streaming, not just successful login.
6. Keep changes isolated from the upstream author's repository.

## Current status

- Private repository created and GitHub write access confirmed.
- Source integration and SDK still need to be imported/pinned before implementation work.
- No fix is considered verified until the Malmberg camera produces live video in Home Assistant.