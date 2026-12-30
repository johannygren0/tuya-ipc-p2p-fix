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
        """Allocate a fresh HLS URL from Tuya.

        The EU echo_show RTSP proxy is known to fail in FFmpeg with
        "Invalid data found when processing input". Do not fall back to RTSP
        when HLS is unavailable, because that can return the same broken URL.
        """
        device_id = self._camera["device_id"]
        try:
            return await self.hass.async_add_executor_job(
                self._client.allocate_stream, device_id, "hls"
            )
        except Exception as err:
            LOGGER.error(
                "Tuya HLS stream allocation failed for %s; no RTSP fallback "
                "will be attempted because the EU echo_show RTSP proxy is "
                "not FFmpeg-compatible: %s",
                device_id,
                err,
            )
            return None

    async def async_camera_image(
        self,
        width: int | None = None,
        height: int | None = None,
    ) -> bytes | None:
        """No still-image endpoint is provided by this cloud stream API."""
        return None
