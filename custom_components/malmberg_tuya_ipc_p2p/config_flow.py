"""Config flow for tuya_ipc_p2p."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.core import callback
from homeassistant.helpers import selector
import voluptuous as vol
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.util import slugify

from .api.tuya_sharing import TuyaCloudStreamClient, TuyaQrLogin, TuyaSharingError
from .api import (
    TuyaIpcP2pApiClient,
    TuyaIpcP2pApiClientAuthenticationError,
    TuyaIpcP2pApiClientCommunicationError,
    TuyaIpcP2pApiClientError,
)
from .const import DOMAIN, LOGGER
from .flows import TuyaIpcP2pOptionsFlow, build_credentials_schema

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .models import (
        TuyaIpcP2pCameraConfig,
        TuyaIpcP2pConfigData,
        TuyaIpcP2pConfigEntry,
        TuyaIpcP2pCredentials,
    )


class TuyaIpcP2pFlowHandler(ConfigFlow, domain=DOMAIN):
    """Config flow for Tuya IPC P2P."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with nothing discovered."""
        self._cameras: list[TuyaIpcP2pCameraConfig] = []
        self._qr_login = TuyaQrLogin()
        self._user_code = ""
        self._qr_token = ""
        self._reauth_entry = None

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        """Start with Tuya's official QR authorization flow."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            self._user_code = user_input["user_code"].strip()
            try:
                self._qr_token = await self.hass.async_add_executor_job(
                    self._qr_login.request_qr, self._user_code
                )
                return await self.async_step_scan()
            except TuyaSharingError as exception:
                LOGGER.warning(
                    "Tuya QR request was rejected (code=%s): %s",
                    exception.code or "unknown",
                    str(exception)[:240],
                )
                errors["base"] = "qr_request_failed"
                placeholders = {
                    "code": str(exception.code or "unknown")[:80],
                    "msg": str(exception)[:240],
                }
            except Exception:
                LOGGER.exception("Could not request a Tuya QR login")
                errors["base"] = "connection"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required("user_code"): str,
            }),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_scan(self, user_input=None) -> ConfigFlowResult:
        """Wait for approval in the Tuya app, then discover IPC devices."""
        qr_schema = vol.Schema({
            vol.Optional("qr"): selector.QrCodeSelector(
                selector.QrCodeSelectorConfig(
                    data=f"tuyaSmart--qrLogin?token={self._qr_token}",
                    scale=5,
                    error_correction_level=selector.QrErrorCorrectionLevel.QUARTILE,
                )
            )
        })
        if user_input is None:
            return self.async_show_form(
                step_id="scan", data_schema=qr_schema,
                description_placeholders={"code": "", "msg": ""},
            )

        try:
            token_info = await self.hass.async_add_executor_job(
                self._qr_login.check_login, self._qr_token, self._user_code
            )
            if token_info is None:
                response = self._qr_login.last_response or {}
                self._qr_token = await self.hass.async_add_executor_job(
                    self._qr_login.request_qr, self._user_code
                )
                return self.async_show_form(
                    step_id="scan", data_schema=vol.Schema({
                        vol.Optional("qr"): selector.QrCodeSelector(
                            selector.QrCodeSelectorConfig(
                                data=f"tuyaSmart--qrLogin?token={self._qr_token}",
                                scale=5,
                                error_correction_level=selector.QrErrorCorrectionLevel.QUARTILE,
                            )
                        )
                    }),
                    errors={"base": "qr_not_approved"},
                    description_placeholders={
                        "code": str(response.get("code", "unknown"))[:80],
                        "msg": str(response.get("msg", "No message returned"))[:240],
                    },
                )

            await self.hass.async_add_executor_job(self._qr_login.close)
            client = await self.hass.async_add_executor_job(
                TuyaCloudStreamClient, self._user_code, token_info
            )
            try:
                devices = await self.hass.async_add_executor_job(client.discover_devices)
            finally:
                await self.hass.async_add_executor_job(client.close)

            camera_categories = {"sp", "dghsxj", "cdsxj", "ipc", "camera"}
            cameras = [
                {
                    "device_id": item["device_id"],
                    "name": item["name"],
                    "category": item.get("category") or "",
                    "product_name": item.get("product_name") or "",
                }
                for item in devices
                if (item.get("category") or "").lower() in camera_categories
                or any(word in (item.get("product_name") or "").lower() for word in ("camera", "ipc", "malmberg"))
            ]
            if not cameras:
                return self.async_show_form(
                    step_id="scan", data_schema=qr_schema,
                    errors={"base": "no_cameras"},
                )

            entry_data = {
                "auth_type": "qr",
                "user_code": self._user_code,
                "token_info": token_info,
                "cameras": cameras,
            }
            if self._reauth_entry is not None:
                return self.async_update_reload_and_abort(
                    self._reauth_entry, data_updates=entry_data
                )

            await self.async_set_unique_id(str(token_info["uid"]))
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Tuya QR", data=entry_data)
        except TuyaSharingError as exception:
            LOGGER.warning(
                "Tuya QR operation failed (code=%s): %s",
                exception.code or "unknown",
                str(exception)[:240],
            )
            return self.async_show_form(
                step_id="scan", data_schema=qr_schema,
                errors={"base": "qr_login_failed"},
                description_placeholders={
                    "code": str(exception.code or "unknown")[:80],
                    "msg": str(exception)[:240],
                },
            )
        except Exception:
            LOGGER.exception("Tuya QR login or camera discovery failed")
            return self.async_show_form(
                step_id="scan", data_schema=qr_schema,
                errors={"base": "connection"},
            )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: TuyaIpcP2pConfigEntry,  # noqa: ARG004 -- part of the signature Home Assistant calls
    ) -> TuyaIpcP2pOptionsFlow:
        """Return the options flow handler."""
        return TuyaIpcP2pOptionsFlow()

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, str],
    ) -> ConfigFlowResult:
        """Start reauthentication with the account's existing QR user code."""
        if entry_data.get("auth_type") == "qr":
            self._reauth_entry = self._get_reauth_entry()
            self._user_code = entry_data["user_code"]
            return await self.async_step_reauth_confirm()
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: TuyaIpcP2pCredentials | None = None,
    ) -> ConfigFlowResult:
        """Confirm reauthentication; QR entries receive a fresh app approval."""
        if self._reauth_entry is not None:
            if user_input is None:
                return self.async_show_form(step_id="reauth_confirm")
            try:
                self._qr_token = await self.hass.async_add_executor_job(
                    self._qr_login.request_qr, self._user_code
                )
                return await self.async_step_scan()
            except Exception:
                LOGGER.exception("Could not start Tuya QR reauthentication")
                return self.async_show_form(
                    step_id="reauth_confirm", errors={"base": "qr_request_failed"}
                )

        return await self._async_update_account(
            "reauth_confirm", self._get_reauth_entry(), user_input, discover=False
        )

    async def async_step_reconfigure(
        self,
        user_input: TuyaIpcP2pCredentials | None = None,
    ) -> ConfigFlowResult:
        """Edit the account and refresh the camera list from it."""
        entry = self._get_reconfigure_entry()
        if entry.data.get("auth_type") == "qr":
            self._reauth_entry = entry
            self._user_code = entry.data["user_code"]
            if user_input is None:
                return self.async_show_form(step_id="reconfigure")
            try:
                self._qr_token = await self.hass.async_add_executor_job(
                    self._qr_login.request_qr, self._user_code
                )
                return await self.async_step_scan()
            except Exception:
                LOGGER.exception("Could not start Tuya QR reconfiguration")
                return self.async_show_form(
                    step_id="reconfigure", errors={"base": "qr_request_failed"}
                )
        return await self._async_update_account(
            "reconfigure", entry, user_input, discover=True
        )

    async def _async_update_account(
        self,
        step_id: str,
        entry: TuyaIpcP2pConfigEntry,
        user_input: TuyaIpcP2pCredentials | None,
        *,
        discover: bool,
    ) -> ConfigFlowResult:
        """Show the account form and update the entry once the account works."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = {**user_input, "country_code": "46", "region": "eu"}
            errors = await self._async_validate(user_input, discover=discover)
            if not errors:
                await self.async_set_unique_id(slugify(user_input["email"]))
                self._abort_if_unique_id_mismatch()
                found = {"cameras": self._cameras} if discover else {}
                return self.async_update_reload_and_abort(
                    entry, data_updates={**user_input, **found}
                )
        return self.async_show_form(
            step_id=step_id,
            data_schema=build_credentials_schema(
                user_input or cast("TuyaIpcP2pConfigData", entry.data)
            ),
            errors=errors,
        )

    async def _async_validate(
        self, user_input: TuyaIpcP2pCredentials, *, discover: bool
    ) -> dict[str, str]:
        """Test the account and return the form errors, empty on success."""
        session = async_create_clientsession(self.hass, auto_cleanup=False)
        client = TuyaIpcP2pApiClient(
            email=user_input["email"],
            password=user_input["password"],
            country_code=user_input["country_code"],
            region=user_input["region"],
            session=session,
        )
        try:
            await client.async_verify_credentials()
            if discover:
                self._cameras = await client.async_discover_cameras()
        except TuyaIpcP2pApiClientAuthenticationError as exception:
            # The SDK wraps refusals from both the token and password-login
            # endpoints in the same exception. Keep the gateway's API name and
            # refusal reason in the HA log so a region/token failure is not
            # mistaken for a confirmed bad password. Never log credentials.
            gateway_error = getattr(exception.__cause__, "__cause__", None)
            api = getattr(gateway_error, "api", "")
            code = getattr(gateway_error, "code", "")
            message = str(exception)
            LOGGER.warning(
                "Tuya authentication was refused (region=%s, api=%s, code=%s): %s",
                user_input["region"],
                api,
                code,
                message,
            )
            if code in {"USER_PASSWD_WRONG", "PASSWORD_WRONG", "USER_PASSWORD_ERROR"}:
                return {"base": "invalid_password"}
            if code in {"USER_NOT_EXIST", "USER_NOT_EXISTS", "EMAIL_NOT_REGISTERED"}:
                return {"base": "account_not_found"}
            if api == "smartlife.m.user.username.token.get":
                return {"base": "account_lookup_rejected"}
            if api == "smartlife.m.user.email.password.login":
                return {"base": "login_rejected"}
            return {"base": "auth"}
        except TuyaIpcP2pApiClientCommunicationError as exception:
            LOGGER.debug("Tuya cloud unreachable: %s", exception)
            return {"base": "connection"}
        except TuyaIpcP2pApiClientError:
            LOGGER.exception("Failed to validate the account")
            return {"base": "unknown"}
        finally:
            session.detach()
        if discover and not self._cameras:
            return {"base": "no_cameras"}
        return {}
