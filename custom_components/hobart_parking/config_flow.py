"""Config flow for Hobart Parking integration."""
from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DOMAIN,
    CONF_API_URL,
    CONF_ZONES,
    CONF_UPDATE_INTERVAL,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS,
    CONF_ZONE_NAME,
    DEFAULT_API_URL,
    DEFAULT_UPDATE_INTERVAL,
    DEFAULT_ZONE_RADIUS,
    API_MAP_TYPE,
    API_TIMEOUT,
)

_LOGGER = logging.getLogger(__name__)


async def validate_api(hass: HomeAssistant, api_url: str) -> dict[str, Any]:
    """Validate the API URL by making a test request."""
    session = async_get_clientsession(hass)
    
    try:
        async with session.get(
            api_url,
            params={"mapType": API_MAP_TYPE, "f": "json"},
            timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
        ) as response:
            response.raise_for_status()
            data = await response.json()
            
            if not isinstance(data, dict) or "features" not in data:
                raise InvalidAPI("Invalid API response format")
            
            return {"title": f"Connected to {api_url}"}
            
    except aiohttp.ClientError as err:
        raise CannotConnect(f"Cannot connect to API: {err}") from err
    except Exception as err:
        raise InvalidAPI(f"Invalid API response: {err}") from err


class HobartParkingConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Hobart Parking."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self.config_data: dict[str, Any] = {}
        self.zones: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                info = await validate_api(self.hass, user_input[CONF_API_URL])
                self.config_data[CONF_API_URL] = user_input[CONF_API_URL]
                self.config_data[CONF_UPDATE_INTERVAL] = user_input[CONF_UPDATE_INTERVAL]
                return await self.async_step_zone_setup()
                
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAPI:
                errors["base"] = "invalid_api"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_URL, default=DEFAULT_API_URL): str,
                    vol.Required(
                        CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL
                    ): vol.All(int, vol.Range(min=30, max=3600)),
                }
            ),
            errors=errors,
        )

    async def async_step_zone_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle zone configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            if user_input.get("add_zone"):
                return await self.async_step_add_zone()
            else:
                # Finish setup
                self.config_data[CONF_ZONES] = self.zones
                return self.async_create_entry(
                    title="Hobart Parking",
                    data=self.config_data,
                )

        zones_info = [
            f"{zone[CONF_ZONE_NAME]} ({zone[CONF_LATITUDE]}, {zone[CONF_LONGITUDE]}, {zone[CONF_RADIUS]}m)"
            for zone in self.zones
        ]

        return self.async_show_form(
            step_id="zone_setup",
            data_schema=vol.Schema(
                {
                    vol.Optional("add_zone", default=len(self.zones) == 0): bool,
                }
            ),
            errors=errors,
            description_placeholders={
                "zones": "\n".join(zones_info) if zones_info else "No zones configured yet"
            },
        )

    async def async_step_add_zone(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle adding a zone."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                # Validate coordinates
                lat = float(user_input[CONF_LATITUDE])
                lon = float(user_input[CONF_LONGITUDE])
                radius = int(user_input[CONF_RADIUS])
                
                if not (-90 <= lat <= 90):
                    errors[CONF_LATITUDE] = "invalid_latitude"
                elif not (-180 <= lon <= 180):
                    errors[CONF_LONGITUDE] = "invalid_longitude"
                elif radius <= 0:
                    errors[CONF_RADIUS] = "invalid_radius"
                else:
                    # Add zone
                    zone = {
                        CONF_ZONE_NAME: user_input[CONF_ZONE_NAME],
                        CONF_LATITUDE: lat,
                        CONF_LONGITUDE: lon,
                        CONF_RADIUS: radius,
                    }
                    self.zones.append(zone)
                    return await self.async_step_zone_setup()
                    
            except ValueError:
                errors["base"] = "invalid_coordinates"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="add_zone",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ZONE_NAME): str,
                    vol.Required(CONF_LATITUDE): str,
                    vol.Required(CONF_LONGITUDE): str,
                    vol.Required(CONF_RADIUS, default=DEFAULT_ZONE_RADIUS): int,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return HobartParkingOptionsFlowHandler(config_entry)


class HobartParkingOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for Hobart Parking integration."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_UPDATE_INTERVAL,
                        default=self.config_entry.data.get(
                            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
                        ),
                    ): vol.All(int, vol.Range(min=30, max=3600)),
                }
            ),
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAPI(HomeAssistantError):
    """Error to indicate invalid API response."""