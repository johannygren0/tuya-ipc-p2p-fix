"""Regression tests for preserving Tuya QR approval responses."""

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


def test_qr_login_keeps_pending_or_rejected_response() -> None:
    """A failed poll remains distinguishable from a response with no details."""
    login = Mock()
    login.login_result.return_value = (
        False,
        {"code": "USER_NOT_APPROVED", "msg": "User has not approved"},
    )

    with patch.object(ADAPTER, "LoginControl", return_value=login):
        flow = ADAPTER.TuyaQrLogin()
        result = flow.check_login("qr-token", "user-code")

    assert result is None
    assert flow.last_response == {
        "code": "USER_NOT_APPROVED",
        "msg": "User has not approved",
    }
    login.login_result.assert_called_once_with(
        "qr-token", ADAPTER.TUYA_CLIENT_ID, "user-code"
    )


def test_qr_login_clears_previous_response_on_success() -> None:
    """A successful approval replaces the last failed poll response."""
    login = Mock()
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
        flow.last_response = {"code": "USER_NOT_APPROVED", "msg": "pending"}
        result = flow.check_login("qr-token", "user-code")

    assert result is not None
    assert result["uid"] == "user-1"
    assert flow.last_response["uid"] == "user-1"
