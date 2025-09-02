"""The Hobart Parking integration."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, SERVICE_REFRESH_DATA, SERVICE_SET_HIGH_FREQUENCY, SERVICE_RESET_FREQUENCY
from .coordinator import HobartParkingDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Hobart Parking from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    session = async_get_clientsession(hass)
    coordinator = HobartParkingDataUpdateCoordinator(hass, session, entry)

    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register services
    await async_register_services(hass, coordinator)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok


async def async_register_services(hass: HomeAssistant, coordinator: HobartParkingDataUpdateCoordinator) -> None:
    """Register integration services."""
    
    async def refresh_data(call) -> None:
        """Service to refresh parking data immediately."""
        await coordinator.async_request_refresh()

    async def set_high_frequency(call) -> None:
        """Service to enable high frequency updates."""
        duration = call.data.get("duration", 1800)  # Default 30 minutes
        await coordinator.set_high_frequency_mode(duration)

    async def reset_frequency(call) -> None:
        """Service to reset to normal update frequency."""
        coordinator.reset_update_frequency()

    hass.services.async_register(DOMAIN, SERVICE_REFRESH_DATA, refresh_data)
    hass.services.async_register(DOMAIN, SERVICE_SET_HIGH_FREQUENCY, set_high_frequency)
    hass.services.async_register(DOMAIN, SERVICE_RESET_FREQUENCY, reset_frequency)