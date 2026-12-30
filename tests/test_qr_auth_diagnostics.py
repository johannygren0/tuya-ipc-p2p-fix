"""Regression tests for Tuya QR request and approval responses."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import Mock, patch

MODULE_PATH = (
    Path(__file__).parents[1]
    / "custom_components"
    / "malmberg_tuya_ipc_p2p"
    / "api"
    / "tuya_sharing.py"
)
SPEC = spec_from_file_location("tuya_qr_diagnostics_adapter", MODULE_PATH)
assert SPEC and SPEC.loader
ADAPTER = module_from_spec(SPEC)
SPEC.loader.exec_module(ADAPTER)


def test_qr_request_preserves_success_response() -> None:
    login = Mock()
    login.qr_code.return_value = {"success": True, "result": {"qrcode": "qr-token"}}
    with patch.object(ADAPTER, "LoginControl", return_value=login):
        flow = ADAPTER.TuyaQrLogin()
        assert flow.request_qr("user-code") == "qr-token"
    assert flow.last_response == {"success": True, "result": {"qrcode": "qr-token"}}
    login.qr_code.assert_called_once_with(
        ADAPTER.TUYA_CLIENT_ID, ADAPTER.TUYA_SCHEMA, "user-code"
    )


def test_qr_request_preserves_rejection_code_and_message() -> None:
    login = Mock()
    login.qr_code.return_value = {
        "success": False, "code": "USER_CODE_INVALID", "msg": "Invalid user code"
    }
    with patch.object(ADAPTER, "LoginControl", return_value=login):
        flow = ADAPTER.TuyaQrLogin()
        try:
            flow.request_qr("user-code")
        except ADAPTER.TuyaSharingError as error:
            assert error.code == "USER_CODE_INVALID"
            assert str(error) == "Invalid user code"
        else:
            raise AssertionError("Expected TuyaSharingError")
    assert flow.last_response["code"] == "USER_CODE_INVALID"


def test_qr_login_keeps_pending_or_rejected_response() -> None:
    login = Mock()
    login.login_result.return_value = (
        False, {"code": "USER_NOT_APPROVED", "msg": "User has not approved"}
    )
    with patch.object(ADAPTER, "LoginControl", return_value=login):
        flow = ADAPTER.TuyaQrLogin()
        result = flow.check_login("qr-token", "user-code")
    assert result is None
    assert flow.last_response == {
        "code": "USER_NOT_APPROVED", "msg": "User has not approved"
    }


def test_qr_login_clears_previous_response_on_success() -> None:
    login = Mock()
    login.login_result.return_value = (
        True,
        {
            "t": 123, "uid": "user-1", "expire_time": 3600,
            "access_token": "access", "refresh_token": "refresh",
            "terminal_id": "terminal", "endpoint": "https://example.invalid",
        },
    )
    with patch.object(ADAPTER, "LoginControl", return_value=login):
        flow = ADAPTER.TuyaQrLogin()
        flow.last_response = {"code": "USER_NOT_APPROVED", "msg": "pending"}
        result = flow.check_login("qr-token", "user-code")
    assert result is not None
    assert result["uid"] == "user-1"
    assert flow.last_response["uid"] == "user-1"
