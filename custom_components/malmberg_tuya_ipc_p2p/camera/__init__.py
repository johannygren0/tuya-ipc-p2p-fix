"""Camera platform for tuya_ipc_p2p."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from .live_camera import TuyaIpcP2pCamera
from .qr_cloud_camera import TuyaQrCloudCamera

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import TuyaIpcP2pConfigData, TuyaIpcP2pConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: TuyaIpcP2pConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up one camera entity per configured camera."""
    if entry.data.get("auth_type") == "qr":
        async_add_entities(
            TuyaQrCloudCamera(entry.runtime_data.client, camera)
            for camera in entry.data["cameras"]
        )
        return

    data = entry.runtime_data
    async_add_entities(
        TuyaIpcP2pCamera(
            data.coordinator,
            camera,
            data.sessions[camera["device_id"]],
            data.stream_server,
        )
        for camera in cast("TuyaIpcP2pConfigData", entry.data)["cameras"]
    )
