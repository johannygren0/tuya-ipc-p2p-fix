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

The QR/cloud-stream implementation is on the default `main` branch as version `2.1.2-beta.1` on the generation-2 candidate branch. Install or update the repository through HACS using the default branch. The candidate build requests HLS first, then FLV and RTMP. It rejects RTSP echo_show proxy URLs even if Tuya returns one for an HLS request, and never falls back to the known-broken RTSP path.

If HACS does not offer the latest commit, install the ZIP manually: download the [main branch ZIP](https://github.com/johannygren0/tuya-ipc-p2p-fix/archive/refs/heads/main.zip), extract it, copy `custom_components/malmberg_tuya_ipc_p2p` into Home Assistant's `/config/custom_components/` directory (back up the existing folder first), then restart Home Assistant.

After installing and restarting:

1. In the Tuya app, open **Me → Settings → Account and Security → User Code** and copy the User Code.
2. Add **Tuya IPC P2P** in Home Assistant and enter that User Code. No Tuya password is requested.
3. Scan the QR code shown by Home Assistant with the Tuya app and approve the connection.
4. Home Assistant discovers supported camera devices and creates camera entities.
5. Open the camera entity and test the live stream.

The integration requests a fresh stream URL when a stream starts. It tries HLS, FLV, then RTMP. The stream allocation diagnostic logs protocol and host only; it does not log credentials or the full URL.

## Notes and current test status

- The QR login uses Tuya's official Home Assistant authorization client ID and QR flow.
- SDK calls are executed outside Home Assistant's event loop.
- Access-token refreshes are written back to the config entry; diagnostics redact QR credentials and tokens.
- Automated CI validates the manifest, compiles the integration, installs both SDKs, imports the adapter and runs adapter unit tests on Python 3.13 and 3.14.
- QR/User Code login and camera discovery have already been confirmed on the target account. The remaining acceptance test is live video from the target Malmberg camera; CI cannot prove that without the real camera session.
- The target camera previously received an EU `rtsps://.../v1/proxy/echo_show/...` URL that FFmpeg rejected. The candidate therefore tries HLS first and explicitly refuses to mistake that RTSPS proxy for an HLS playlist.
- Do not share your Tuya User Code, password, camera local keys, tokens, or unredacted diagnostics.

## Development and verification

The GitHub Actions workflow performs static validation and SDK adapter unit tests, including HLS-first selection, fallback ordering, and RTSP exclusion. Live video must still be verified with the target camera and Home Assistant installation before compatibility can be claimed.

## License

See [LICENSE](LICENSE).
