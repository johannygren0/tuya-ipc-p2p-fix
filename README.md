# Tuya IPC P2P for Home Assistant

Custom Home Assistant integration for Tuya-based IP cameras using the Tuya P2P protocol.

## Installation with HACS

1. Open HACS in Home Assistant.
2. Open the three-dot menu and select **Custom repositories**.
3. Add this repository URL: `https://github.com/johannygren0/tuya-ipc-p2p-fix`
4. Select **Integration** as the category.
5. Find **Tuya IPC P2P** in HACS and download it.
6. Restart Home Assistant.
7. Go to **Settings → Devices & services → Add integration** and search for **Tuya IPC P2P**.
8. Enter the Tuya/Smart Life account details in Home Assistant.

## Notes

- The integration uses the Tuya IPC P2P SDK and requires internet access to the Tuya services.
- Camera compatibility depends on the camera firmware and Tuya P2P implementation.
- A successful account login does not guarantee that a camera's P2P video session can be established.
- Do not share your Tuya password, camera local keys, tokens, or unredacted diagnostics.

## Development and verification

The GitHub Actions workflow performs static validation and dependency import checks. Live video must be verified with the target camera and Home Assistant installation before compatibility can be claimed.

## License

See [LICENSE](LICENSE).
