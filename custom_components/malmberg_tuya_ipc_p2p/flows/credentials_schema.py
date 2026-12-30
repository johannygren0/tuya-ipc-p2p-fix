"""Form schema of the account."""

from typing import TYPE_CHECKING

import probatio
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers import selector

if TYPE_CHECKING:
    from ..models import TuyaIpcP2pCredentials


def build_credentials_schema(
    known: TuyaIpcP2pCredentials | None = None,
) -> probatio.Schema:
    """Return the account form; country and region are selected automatically."""
    return probatio.Schema(
        {
            probatio.Required(
                CONF_EMAIL,
                default=known["email"] if known else probatio.UNDEFINED,
            ): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL),
            ),
            probatio.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD),
            ),
        },
    )
