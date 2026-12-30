# Tuya IPC P2P for Home Assistant

Custom Home Assistant integration for Tuya-based IP cameras. Existing entries can continue to use the original Tuya P2P path; new entries use Tuya's official QR authorization and cloud-allocated camera streams.

## Installation with HACS

1. Open HACS in Home Assistant.
2. Open the three-dot menu and select **Custom repositories**.
3. Add this repository URL: `https://github.com/johannygren0/tuya-ipc-p2p-fix`
4. Select **Integration** as the category.
5. Find **Tuya IPC P2P** in HACS and download it.
6. Restart Home Assistant.
7. Go to **Settings → Devices & services → Add integration** and search for **Tuya IPC P2P**.

## QR login test build

The QR/cloud-stream implementation is currently on the `feature/tuya-qr-cloud-stream` branch as version `2.1.0-beta.1`. To test that build, install that branch rather than the default `main` branch:

[Download the QR test branch as ZIP](https://github.com/johannygren0/tuya-ipc-p2p-fix/archive/refs/heads/feature/tuya-qr-cloud-stream.zip)

If HACS does not offer the feature branch in its version selector, install the ZIP manually: extract it, copy the folder `custom_components/malmberg_tuya_ipc_p2p` into Home Assistant's `/config/custom_components/` directory (replace the existing folder after making a backup), then restart Home Assistant.

After installing and restarting:

1. In the Tuya app, open **Me → Settings → Account and Security → User Code** and copy the User Code.
2. Add **Tuya IPC P2P** in Home Assistant and enter that User Code. No Tuya password is requested.
3. Scan the QR code shown by Home Assistant with the Tuya app and approve the connection.
4. Home Assistant discovers supported camera devices and creates camera entities.
5. Open the camera entity and test the live stream.

The integration requests a fresh RTSP stream URL when a stream starts and tries HLS if RTSP allocation is rejected.

## Notes and current test status

- The QR login uses Tuya's official Home Assistant authorization client ID and QR flow.
- SDK calls are executed outside Home Assistant's event loop.
- Access-token refreshes are written back to the config entry; diagnostics redact QR credentials and tokens.
- Automated CI validates the manifest, compiles the integration, installs both SDKs, imports the adapter and runs adapter unit tests on Python 3.13 and 3.14.
- The QR flow and stream allocation still need a live test with the target Tuya account and Malmberg camera. RTSP/HLS support depends on Tuya's cloud support and the camera firmware; it is not claimed as verified yet.
- Do not share your Tuya User Code, password, camera local keys, tokens, or unredacted diagnostics.

## Development and verification

The GitHub Actions workflow performs static validation and SDK adapter unit tests. Live video must be verified with the target camera and Home Assistant installation before compatibility can be claimed.

## License

See [LICENSE](LICENSE).
