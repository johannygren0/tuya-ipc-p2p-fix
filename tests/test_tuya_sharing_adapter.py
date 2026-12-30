"""Unit tests for the Tuya QR/cloud-stream SDK adapter."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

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



def _make_client(manager: Mock):
    """Build a client with a mocked Tuya manager."""
    with patch.object(ADAPTER, "Manager", return_value=manager):
        return ADAPTER.TuyaCloudStreamClient(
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


def test_rejects_unsupported_protocol_before_calling_sdk() -> None:
    """Invalid protocol names must never reach the Tuya SDK."""
    manager = Mock()
    client = _make_client(manager)
    try:
        try:
            client.allocate_stream("camera-1", "mjpeg")
        except ValueError as err:
            assert "Supported stream protocols" in str(err)
        else:
            raise AssertionError("Unsupported protocol was accepted")
        manager.get_device_stream_allocate.assert_not_called()
    finally:
        client.close()


def test_rejects_invalid_flv_and_rtmp_urls() -> None:
    """FLV and RTMP allocations must return their expected URL schemes."""
    manager = Mock()
    manager.get_device_stream_allocate.side_effect = [
        "rtsp://example.invalid/live",
        "https://example.invalid/live",
    ]
    client = _make_client(manager)
    try:
        for protocol in ("flv", "rtmp"):
            try:
                client.allocate_stream("camera-1", protocol)
            except ADAPTER.TuyaSharingError:
                pass
            else:
                raise AssertionError(f"Invalid {protocol} URL was accepted")
    finally:
        client.close()


def test_hls_signed_playlist_url_is_accepted() -> None:
    """A signed HLS playlist remains valid when it has a query string."""
    manager = Mock()
    manager.get_device_stream_allocate.return_value = (
        "https://example.invalid/live/index.m3u8?token=secret"
    )
    client = _make_client(manager)
    try:
        assert client.allocate_stream("camera-1", "hls").endswith(
            "index.m3u8?token=secret"
        )
    finally:
        client.close()


def test_stream_diagnostic_does_not_log_credentials_or_query(caplog) -> None:
    """Stream diagnostics expose host/protocol but not URL secrets."""
    import logging

    caplog.set_level(logging.DEBUG, logger=ADAPTER.LOGGER.name)
    manager = Mock()
    manager.get_device_stream_allocate.return_value = (
        "https://user:password@example.invalid/live/index.flv?token=secret"
    )
    client = _make_client(manager)
    try:
        client.allocate_stream("camera-1", "flv")
    finally:
        client.close()

    logs = " ".join(record.getMessage() for record in caplog.records)
    assert "example.invalid" in logs
    assert "password" not in logs
    assert "secret" not in logs
    assert "user:" not in logs


def test_compatible_stream_prefers_hls_and_never_uses_rtsp() -> None:
    """HLS is selected first because this camera's EU RTSPS proxy is broken."""
    manager = Mock()
    manager.get_device_stream_allocate.side_effect = [
        "https://example.invalid/hls/camera.m3u8?sign=secret",
    ]
    client = _make_client(manager)
    try:
        url = client.allocate_compatible_stream("camera-1")
    finally:
        client.close()

    assert url.startswith("https://example.invalid/hls/")
    manager.get_device_stream_allocate.assert_called_once_with("camera-1", "hls")


def test_compatible_stream_falls_back_when_hls_returns_echo_show_proxy() -> None:
    """An RTSPS echo_show URL returned for HLS is rejected before FLV fallback."""
    manager = Mock()
    manager.get_device_stream_allocate.side_effect = [
        "rtsps://aws-tractor2.tuyaeu.com:443/v1/proxy/echo_show/example",
        "https://example.invalid/live/camera.flv",
    ]
    client = _make_client(manager)
    try:
        url = client.allocate_compatible_stream("camera-1")
    finally:
        client.close()

    assert url == "https://example.invalid/live/camera.flv"
    assert manager.get_device_stream_allocate.call_args_list == [
        call("camera-1", "hls"),
        call("camera-1", "flv"),
    ]


def test_compatible_stream_fails_without_trying_rtsp() -> None:
    """If HLS/FLV/RTMP fail, do not retry the known-broken RTSP proxy."""
    manager = Mock()
    manager.get_device_stream_allocate.side_effect = [
        "rtsps://aws-tractor2.tuyaeu.com:443/v1/proxy/echo_show/hls",
        "rtsps://aws-tractor2.tuyaeu.com:443/v1/proxy/echo_show/flv",
        "https://example.invalid/not-rtmp",
    ]
    client = _make_client(manager)
    try:
        try:
            client.allocate_compatible_stream("camera-1")
        except ADAPTER.TuyaSharingError as err:
            assert "No compatible Tuya stream" in str(err)
        else:
            raise AssertionError("An incompatible stream was accepted")
    finally:
        client.close()

    assert manager.get_device_stream_allocate.call_args_list == [
        call("camera-1", "hls"),
        call("camera-1", "flv"),
        call("camera-1", "rtmp"),
    ]
