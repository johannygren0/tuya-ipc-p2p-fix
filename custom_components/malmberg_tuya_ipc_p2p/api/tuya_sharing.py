"""Tuya QR-sharing client used by the experimental cloud-stream path.

All methods on this class are synchronous. Call them through
Home Assistant's executor so requests never block the event loop.
"""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import Any

from tuya_sharing import LoginControl, Manager, SharingTokenListener

LOGGER = logging.getLogger(__name__)

TUYA_CLIENT_ID = "HA_3y9q4ak7g4ephrvke"
TUYA_SCHEMA = "haauthorize"
STREAM_PROTOCOL_PREFERENCE = ("hls", "flv", "rtmp")


class TuyaTokenListener(SharingTokenListener):
    """Keep refreshed tokens available for persistence by the integration."""

    def __init__(
        self,
        token_info: dict[str, Any],
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.token_info = token_info
        self._on_update = on_update

    def update_token(self, token_info: dict[str, Any]) -> None:
        """Replace and persist the token payload after a refresh."""
        self.token_info.update(token_info)
        if self._on_update is not None:
            self._on_update(dict(self.token_info))


class TuyaQrLogin:
    """Small wrapper around Tuya's official QR-sharing login API."""

    def __init__(self) -> None:
        self._login = LoginControl()
        self.last_response: dict[str, Any] | None = None

    def request_qr(self, user_code: str) -> str:
        """Request a QR token and return the Tuya app deep link."""
        response = self._login.qr_code(TUYA_CLIENT_ID, TUYA_SCHEMA, user_code)
        self.last_response = dict(response)
        if not response.get("success"):
            raise TuyaSharingError(
                response.get("msg", "Tuya rejected the QR request"),
                response.get("code"),
            )
        qr_token = response.get("result", {}).get("qrcode")
        if not qr_token:
            raise TuyaSharingError("Tuya did not return a QR token")
        return str(qr_token)

    def close(self) -> None:
        """Close the QR login HTTP session."""
        self._login.session.close()

    def check_login(self, qr_token: str, user_code: str) -> dict[str, Any] | None:
        """Return the authenticated session after the app approves the QR code."""
        success, response = self._login.login_result(
            qr_token, TUYA_CLIENT_ID, user_code
        )
        self.last_response = dict(response)
        if not success:
            return None
        required = ("t", "uid", "access_token", "refresh_token", "expire_time", "terminal_id", "endpoint")
        missing = [key for key in required if not response.get(key)]
        if missing:
            raise TuyaSharingError(
                "Tuya login response is missing: " + ", ".join(missing)
            )
        return {
            "t": response["t"],
            "uid": response["uid"],
            "expire_time": response["expire_time"],
            "access_token": response["access_token"],
            "refresh_token": response["refresh_token"],
            "terminal_id": response["terminal_id"],
            "endpoint": response["endpoint"],
        }


class TuyaSharingError(Exception):
    """A QR-sharing API error with an optional Tuya error code."""

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


class TuyaCloudStreamClient:
    """Authenticated Tuya-sharing session for device discovery and stream URLs."""

    def __init__(
        self,
        user_code: str,
        token_info: dict[str, Any],
        token_updated: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.token_info = token_info
        self._token_listener = TuyaTokenListener(self.token_info, token_updated)
        self._manager = Manager(
            TUYA_CLIENT_ID,
            user_code,
            token_info["terminal_id"],
            token_info["endpoint"],
            token_info,
            self._token_listener,
        )

    def discover_devices(self) -> list[dict[str, Any]]:
        """Fetch the account's devices, including their local keys and categories."""
        self._manager.update_device_cache()
        return [
            {
                "device_id": device.id,
                "name": device.name,
                "category": device.category,
                "online": device.online,
                "local_key": device.local_key,
                "product_name": device.product_name,
            }
            for device in self._manager.device_map.values()
        ]

    def allocate_stream(self, device_id: str, protocol: str = "rtsp") -> str:
        """Ask Tuya for a time-limited live-stream URL."""
        if protocol not in {"rtsp", "hls", "flv", "rtmp"}:
            raise ValueError("Supported stream protocols are rtsp, hls, flv, and rtmp")
        url = self._manager.get_device_stream_allocate(device_id, protocol)
        if not url:
            raise TuyaSharingError(
                f"Tuya did not allocate a {protocol.upper()} stream for device {device_id}"
            )
        # Log only the protocol and host, never credentials, query strings,
        # or the device-specific proxy path. This makes real-device diagnostics
        # useful without leaking stream access tokens.
        from urllib.parse import urlsplit

        parsed = urlsplit(str(url))
        LOGGER.debug(
            "Tuya allocated %s stream for %s: scheme=%s host=%s path_suffix=%s",
            protocol.upper(),
            device_id,
            parsed.scheme,
            parsed.hostname or "unknown",
            parsed.path.rsplit("/", 1)[-1][:32] or "(none)",
        )
        # Validate the returned URL before passing it to FFmpeg. Some EU
        # accounts return an RTSP echo_show proxy even for HLS requests; that
        # URL fails in FFmpeg with "Invalid data found when processing input".
        normalized = str(url).lower()
        if protocol == "hls" and (
            not normalized.startswith(("http://", "https://"))
            or not normalized.split("?", 1)[0].endswith(".m3u8")
        ):
            raise TuyaSharingError(
                f"Tuya returned a non-HLS URL for an HLS request on device {device_id}"
            )
        if protocol == "rtsp" and not normalized.startswith(("rtsp://", "rtsps://")):
            raise TuyaSharingError(
                f"Tuya returned a non-RTSP URL for an RTSP request on device {device_id}"
            )
        if protocol == "flv" and not normalized.startswith(("http://", "https://")):
            raise TuyaSharingError(
                f"Tuya returned a non-HTTP URL for an FLV request on device {device_id}"
            )
        if protocol == "rtmp" and not normalized.startswith(("rtmp://", "rtmps://")):
            raise TuyaSharingError(
                f"Tuya returned a non-RTMP URL for an RTMP request on device {device_id}"
            )
        return str(url)

    def allocate_compatible_stream(self, device_id: str) -> str:
        """Allocate the first stream format that is actually compatible.

        Tuya cameras vary: some only expose HLS even though RTSP allocation
        succeeds. In particular, EU echo_show RTSPS proxy URLs are known to
        fail in FFmpeg. Never fall back to RTSP for this cloud-camera path.
        """
        failures: list[str] = []
        for protocol in STREAM_PROTOCOL_PREFERENCE:
            try:
                return self.allocate_stream(device_id, protocol)
            except Exception as err:
                failures.append(f"{protocol.upper()}: {type(err).__name__}")
                LOGGER.warning(
                    "Tuya %s stream allocation failed for %s: %s",
                    protocol.upper(),
                    device_id,
                    str(err)[:240],
                )
        raise TuyaSharingError(
            f"No compatible Tuya stream for device {device_id} "
            f"(tried {', '.join(failures)})"
        )

    def close(self) -> None:
        """Close the SDK's HTTP session."""
        session = getattr(self._manager.customer_api, "session", None)
        if session is not None:
            session.close()
