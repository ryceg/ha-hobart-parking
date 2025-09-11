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
from homeassistant.helpers import entity_registry as er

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

    async def _get_existing_zones(self) -> dict[str, dict[str, Any]]:
        """Get existing Home Assistant zones."""
        zones = {}
        
        # Get all zone entities
        registry = er.async_get(self.hass)
        zone_entities = [
            entity for entity in registry.entities.values()
            if entity.domain == "zone" and entity.entity_id != "zone.home"
        ]
        
        # Get zone states for coordinates
        for entity in zone_entities:
            state = self.hass.states.get(entity.entity_id)
            if state and state.attributes:
                name = state.attributes.get("friendly_name", entity.entity_id.replace("zone.", ""))
                latitude = state.attributes.get("latitude")
                longitude = state.attributes.get("longitude")
                radius = state.attributes.get("radius", DEFAULT_ZONE_RADIUS)
                
                if latitude is not None and longitude is not None:
                    zones[name] = {
                        CONF_ZONE_NAME: name,
                        CONF_LATITUDE: float(latitude),
                        CONF_LONGITUDE: float(longitude),
                        CONF_RADIUS: int(radius),
                    }
        
        return zones

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                # Validate update interval
                update_interval = user_input[CONF_UPDATE_INTERVAL]
                if not isinstance(update_interval, int) or update_interval < 1 or update_interval > 60:
                    errors[CONF_UPDATE_INTERVAL] = "invalid_update_interval"
                else:
                    # Set fixed API URL and convert minutes to seconds
                    self.config_data[CONF_API_URL] = DEFAULT_API_URL
                    self.config_data[CONF_UPDATE_INTERVAL] = update_interval * 60
                    
                    # Validate API connection
                    await validate_api(self.hass, DEFAULT_API_URL)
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
                    vol.Required(
                        CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL
                    ): vol.Coerce(int),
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
        """Handle zone selection method."""
        existing_zones = await self._get_existing_zones()
        
        # If no existing zones, go directly to manual entry
        if not existing_zones:
            return await self.async_step_manual_zone()
        
        if user_input is not None:
            if user_input.get("use_existing_zone"):
                return await self.async_step_select_zone()
            else:
                return await self.async_step_manual_zone()
        
        # Show selection between existing zones and manual entry
        return self.async_show_form(
            step_id="add_zone",
            data_schema=vol.Schema({
                vol.Optional("use_existing_zone", default=True): bool
            }),
            description_placeholders={
                "existing_zones_count": str(len(existing_zones))
            }
        )

    async def async_step_select_zone(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle selecting from existing zones."""
        existing_zones = await self._get_existing_zones()
        errors: dict[str, str] = {}
        
        if user_input is not None:
            selected_zone_name = user_input["selected_zone"]
            if selected_zone_name in existing_zones:
                zone_data = existing_zones[selected_zone_name]
                # Allow radius override
                if user_input.get(CONF_RADIUS):
                    zone_data[CONF_RADIUS] = user_input[CONF_RADIUS]
                
                self.zones.append(zone_data)
                return await self.async_step_zone_setup()
            else:
                errors["selected_zone"] = "invalid_zone"
        
        zone_options = list(existing_zones.keys())
        
        return self.async_show_form(
            step_id="select_zone",
            data_schema=vol.Schema(
                {
                    vol.Required("selected_zone"): vol.In(zone_options),
                    vol.Optional(CONF_RADIUS): vol.All(int, vol.Range(min=1, max=10000)),
                }
            ),
            errors=errors,
        )

    async def async_step_manual_zone(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle manual zone entry."""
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
            step_id="manual_zone",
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
            # Convert minutes to seconds for storage
            options_data = {CONF_UPDATE_INTERVAL: user_input[CONF_UPDATE_INTERVAL] * 60}
            return self.async_create_entry(title="", data=options_data)

        # Convert seconds to minutes for display
        current_interval_seconds = self.config_entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL * 60)
        current_interval_minutes = current_interval_seconds // 60

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_UPDATE_INTERVAL,
                        default=current_interval_minutes,
                    ): vol.Coerce(int),
                }
            ),
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAPI(HomeAssistantError):
    """Error to indicate invalid API response."""