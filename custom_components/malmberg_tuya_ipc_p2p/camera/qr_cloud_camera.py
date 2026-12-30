"""Camera entity backed by Tuya's cloud-allocated RTSP stream."""

from __future__ import annotations

from typing import Any

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.helpers.device_registry import DeviceInfo

from ..api.tuya_sharing import TuyaCloudStreamClient, TuyaSharingError
from ..const import DOMAIN, LOGGER


class TuyaQrCloudCamera(Camera):
    """Tuya IPC camera using a short-lived cloud RTSP URL."""

    _attr_has_entity_name = True
    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(
        self, client: TuyaCloudStreamClient, camera: dict[str, Any]
    ) -> None:
        """Initialize the camera."""
        super().__init__()
        self._client = client
        self._camera = camera
        self._attr_unique_id = f"{camera['device_id']}_qr_camera"
        self._attr_name = camera.get("name") or "Tuya camera"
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
        """Allocate a fresh RTSP URL; Tuya stream URLs are time-limited."""
        try:
            return await self.hass.async_add_executor_job(
                self._client.allocate_stream, self._camera["device_id"], "rtsp"
            )
        except TuyaSharingError:
            LOGGER.debug(
                "RTSP allocation failed for %s; trying HLS",
                self._camera["device_id"],
            )
            return await self.hass.async_add_executor_job(
                self._client.allocate_stream, self._camera["device_id"], "hls"
            )
