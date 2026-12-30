"""Unit tests for the Tuya QR/cloud-stream SDK adapter."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

MODULE_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "malmberg_tuya_ipc_p2p"
    / "api"
    / "tuya_sharing.py"
)
SPEC = importlib.util.spec_from_file_location("tuya_sharing_adapter", MODULE_PATH)
assert SPEC and SPEC.loader
ADAPTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ADAPTER)


def test_qr_login_request_and_approval() -> None:
    """The adapter uses the official HA client id and returns the session."""
    login = Mock()
    login.qr_code.return_value = {
        "success": True,
        "result": {"qrcode": "qr-token"},
    }
    login.login_result.return_value = (
        True,
        {
            "t": 123,
            "uid": "user-1",
            "expire_time": 3600,
            "access_token": "access",
            "refresh_token": "refresh",
            "terminal_id": "terminal",
            "endpoint": "https://example.invalid",
        },
    )
    with patch.object(ADAPTER, "LoginControl", return_value=login):
        flow = ADAPTER.TuyaQrLogin()
        assert flow.request_qr("user-code") == "qr-token"
        result = flow.check_login("qr-token", "user-code")
        flow.close()

    assert result is not None
    assert result["uid"] == "user-1"
    assert result["endpoint"] == "https://example.invalid"
    login.qr_code.assert_called_once_with(
        ADAPTER.TUYA_CLIENT_ID, ADAPTER.TUYA_SCHEMA, "user-code"
    )
    login.login_result.assert_called_once_with(
        "qr-token", ADAPTER.TUYA_CLIENT_ID, "user-code"
    )


def test_cloud_device_discovery_and_stream_allocation() -> None:
    """The client discovers devices and validates HLS and RTSP URLs."""
    device = SimpleNamespace(
        id="camera-1",
        name="Malmberg camera",
        category="sp",
        online=True,
        local_key="local-key",
        product_name="IP Camera",
    )
    manager = Mock()
    manager.device_map = {"camera-1": device}
    manager.get_device_stream_allocate.side_effect = [
        "https://example.invalid/live/index.m3u8",
        "rtsp://example.invalid/live",
        "https://example.invalid/live/camera.flv",
        "rtmp://example.invalid/live/camera",
    ]

    with patch.object(ADAPTER, "Manager", return_value=manager):
        client = ADAPTER.TuyaCloudStreamClient(
            "user-code",
            {
                "terminal_id": "terminal",
                "endpoint": "https://example.invalid",
                "uid": "user-1",
                "t": 123,
                "expire_time": 3600,
                "access_token": "access",
                "refresh_token": "refresh",
            },
        )
        devices = client.discover_devices()
        hls_url = client.allocate_stream("camera-1", "hls")
        rtsp_url = client.allocate_stream("camera-1", "rtsp")
        flv_url = client.allocate_stream("camera-1", "flv")
        rtmp_url = client.allocate_stream("camera-1", "rtmp")
        client.close()

    assert devices == [
        {
            "device_id": "camera-1",
            "name": "Malmberg camera",
            "category": "sp",
            "online": True,
            "local_key": "local-key",
            "product_name": "IP Camera",
        }
    ]
    assert hls_url == "https://example.invalid/live/index.m3u8"
    assert rtsp_url == "rtsp://example.invalid/live"
    assert flv_url == "https://example.invalid/live/camera.flv"
    assert rtmp_url == "rtmp://example.invalid/live/camera"
    assert manager.get_device_stream_allocate.call_args_list == [
        __import__("unittest").mock.call("camera-1", "hls"),
        __import__("unittest").mock.call("camera-1", "rtsp"),
        __import__("unittest").mock.call("camera-1", "flv"),
        __import__("unittest").mock.call("camera-1", "rtmp"),
    ]


def test_hls_allocation_rejects_rtsp_proxy_url() -> None:
    """An RTSP proxy URL must not be mistaken for an HLS playlist."""
    manager = Mock()
    manager.get_device_stream_allocate.return_value = (
        "rtsps://aws-tractor2.tuyaeu.com:443/v1/proxy/echo_show/example"
    )

    with patch.object(ADAPTER, "Manager", return_value=manager):
        client = ADAPTER.TuyaCloudStreamClient(
            "user-code",
            {
                "terminal_id": "terminal",
                "endpoint": "https://example.invalid",
                "uid": "user-1",
                "t": 123,
                "expire_time": 3600,
                "access_token": "access",
                "refresh_token": "refresh",
            },
        )
        try:
            client.allocate_stream("camera-1", "hls")
        except ADAPTER.TuyaSharingError as err:
            assert "non-HLS URL" in str(err)
        else:
            raise AssertionError("RTSP URL was incorrectly accepted as HLS")
        finally:
            client.close()
