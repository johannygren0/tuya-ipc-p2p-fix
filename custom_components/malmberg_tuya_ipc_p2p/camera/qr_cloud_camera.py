"""Camera entity backed by Tuya's cloud-allocated live stream."""

from __future__ import annotations

from typing import Any

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.helpers.device_registry import DeviceInfo

from ..api.tuya_sharing import TuyaCloudStreamClient
from ..const import DOMAIN, LOGGER


class TuyaQrCloudCamera(Camera):
    """Tuya IPC camera using a short-lived cloud stream URL."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(
        self, client: TuyaCloudStreamClient, camera: dict[str, Any]
    ) -> None:
        """Initialize the camera."""
        super().__init__()
        self._client = client
        self._camera = camera
        # There is no independent snapshot endpoint for QR/cloud cameras.
        # Let Home Assistant extract stills from the live stream instead.
        self.use_stream_for_stills = True
        self._attr_unique_id = f"{camera['device_id']}_qr_camera"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, camera["device_id"])},
            name=self._attr_name,
            manufacturer="Tuya",
            model=camera.get("product_name") or camera.get("category") or "IP camera",
        )

    @property
    def available(self) -> bool:
        """Cloud camera is available while its config entry is loaded."""
        return True

    async def stream_source(self) -> str | None:
        """Allocate a stream using the most FFmpeg-friendly Tuya protocols.

        Avoid RTSP: this account's EU echo_show proxy URL is known to fail
        in FFmpeg. Try HLS first, then FLV and RTMP, which the Tuya sharing
        SDK also supports.
        """
        device_id = self._camera["device_id"]
        for protocol in ("hls", "flv", "rtmp"):
            try:
                return await self.hass.async_add_executor_job(
                    self._client.allocate_stream, device_id, protocol
                )
            except Exception as err:
                LOGGER.warning(
                    "Tuya %s stream allocation failed for %s: %s",
                    protocol.upper(),
                    device_id,
                    err,
                )
        LOGGER.error(
            "Tuya could not allocate an HLS, FLV, or RTMP stream for %s",
            device_id,
        )
        return None

    async def async_camera_image(
        self,
        width: int | None = None,
        height: int | None = None,
    ) -> bytes | None:
        """No still-image endpoint is provided by this cloud stream API."""
        return None
