"""Config flow for the LK ICS.2 integration."""

import logging
from typing import Any

from modbus_connection import ModbusSerialParams
import probatio

from homeassistant.components.modbus import async_get_temporary_unit
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    HomeAssistantError,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SerialPortSelector,
)

from .const import CONF_SERIAL_PORT, CONF_UNIT, CONF_ZONE_COUNT, DOMAIN
from .lk_modbus.const import DEFAULT_ZONE_COUNT, MAX_ZONES

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_SERIAL_PORT): SerialPortSelector(),
        probatio.Required(CONF_UNIT, default=1): probatio.All(
            NumberSelector(
                NumberSelectorConfig(min=1, max=247, mode=NumberSelectorMode.BOX)
            ),
            probatio.Coerce(int),
        ),
        probatio.Required(CONF_ZONE_COUNT, default=DEFAULT_ZONE_COUNT): probatio.All(
            NumberSelector(
                NumberSelectorConfig(min=1, max=MAX_ZONES, mode=NumberSelectorMode.BOX)
            ),
            probatio.Coerce(int),
        ),
    }
)


async def validate_input(
    hass: HomeAssistant, user_input: dict[str, Any]
) -> dict[str, Any]:
    """Validate the user input allows us to connect."""

    async with async_get_temporary_unit(
        hass,
        ModbusSerialParams(
            device=user_input[CONF_SERIAL_PORT], baudrate=38400, framer="rtu"
        ),
        unit_id=user_input[CONF_UNIT],
    ) as unit:
        try:
            await unit.read_input_registers(1000, 1)
        except HomeAssistantError as err:
            raise CannotConnect from err
        except Exception as err:
            raise CannotConnect from err

    return {"title": "LK ICS.2 Controller"}


class LKICS2ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for LK ICS.2."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except # noqa: BLE001
                errors["base"] = "unknown"
            else:
                unique_id = f"{user_input[CONF_SERIAL_PORT]}_{user_input[CONF_UNIT]}"
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfigure flow."""
        errors: dict[str, str] = {}

        entry = self._get_reconfigure_entry()

        if user_input is not None:
            try:
                await validate_input(self.hass, user_input)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except # noqa: BLE001
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data=user_input,
                    reason="reconfigure_successful",
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, entry.data
            ),
            errors=errors,
        )


class CannotConnect(Exception):
    """Error to indicate we cannot connect."""
