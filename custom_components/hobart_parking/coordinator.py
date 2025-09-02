"""Data update coordinator for Hobart Parking."""
from __future__ import annotations

import asyncio
import logging
import math
from datetime import datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    API_TIMEOUT,
    API_MAP_TYPE,
    API_FILTER_DESCRIPTION,
    API_FILTER_VALUE,
    CONF_API_URL,
    CONF_ZONES,
    CONF_UPDATE_INTERVAL,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS,
    CONF_ZONE_NAME,
    UPDATE_INTERVAL_NORMAL,
    UPDATE_INTERVAL_HIGH_FREQ,
    DEFAULT_API_URL,
    DEFAULT_UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class HobartParkingDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching parking data from ParkMyRide API."""

    def __init__(
        self,
        hass: HomeAssistant,
        session: aiohttp.ClientSession,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        self.session = session
        self.entry = entry
        self._high_freq_end_time: datetime | None = None
        
        # Configuration
        self.api_url = entry.data.get(CONF_API_URL, DEFAULT_API_URL)
        self.zones = entry.data.get(CONF_ZONES, [])
        self.update_interval_seconds = entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=self.update_interval_seconds),
            always_update=False,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch parking data from API."""
        try:
            # Check if we should return to normal frequency
            if (
                self._high_freq_end_time
                and datetime.now() >= self._high_freq_end_time
            ):
                self.reset_update_frequency()

            # Fetch data from API
            raw_data = await self._fetch_parking_data()
            
            # Filter parking spots by configured zones
            filtered_data = self._filter_by_zones(raw_data)
            
            _LOGGER.debug(
                "Updated parking data: %d total spots, %d in configured zones",
                len(raw_data.get("features", [])),
                len(filtered_data.get("features", []))
            )
            
            return filtered_data

        except Exception as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err

    async def _fetch_parking_data(self) -> dict[str, Any]:
        """Fetch parking data from the ParkMyRide API."""
        params = {
            "mapType": API_MAP_TYPE,
            "filterdescription": API_FILTER_DESCRIPTION,
            "filtervalue": API_FILTER_VALUE,
            "f": "json",
        }
        
        try:
            async with self.session.get(
                self.api_url,
                params=params,
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
            ) as response:
                response.raise_for_status()
                data = await response.json()
                
                if not isinstance(data, dict) or "features" not in data:
                    raise UpdateFailed("Invalid response format from API")
                
                return data

        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Error fetching data from API: {err}") from err
        except asyncio.TimeoutError as err:
            raise UpdateFailed("Timeout while fetching data from API") from err

    def _filter_by_zones(self, data: dict[str, Any]) -> dict[str, Any]:
        """Filter parking spots by configured zones."""
        if not self.zones:
            _LOGGER.warning("No zones configured, returning all parking spots")
            return data

        filtered_features = []
        
        for feature in data.get("features", []):
            # Extract coordinates from feature
            coordinates = feature.get("geometry", {}).get("coordinates", [])
            if len(coordinates) != 2:
                continue
                
            spot_lon, spot_lat = coordinates
            
            # Check if spot is within any configured zone
            for zone in self.zones:
                if self._is_spot_in_zone(spot_lat, spot_lon, zone):
                    # Add zone information to the feature
                    feature["zone_info"] = {
                        "zone_name": zone.get(CONF_ZONE_NAME, "Unknown"),
                        "distance": self._calculate_distance(
                            spot_lat, spot_lon,
                            zone[CONF_LATITUDE], zone[CONF_LONGITUDE]
                        )
                    }
                    filtered_features.append(feature)
                    break

        return {
            **data,
            "features": filtered_features
        }

    def _is_spot_in_zone(
        self, 
        spot_lat: float, 
        spot_lon: float, 
        zone: dict[str, Any]
    ) -> bool:
        """Check if a parking spot is within a zone."""
        zone_lat = zone[CONF_LATITUDE]
        zone_lon = zone[CONF_LONGITUDE]
        zone_radius = zone[CONF_RADIUS]
        
        distance = self._calculate_distance(spot_lat, spot_lon, zone_lat, zone_lon)
        return distance <= zone_radius

    def _calculate_distance(
        self, 
        lat1: float, 
        lon1: float, 
        lat2: float, 
        lon2: float
    ) -> float:
        """Calculate distance between two points using Haversine formula."""
        # Convert latitude and longitude from degrees to radians
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        
        # Haversine formula
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        # Radius of earth in meters
        r = 6371000
        return c * r

    async def set_high_frequency_mode(self, duration_seconds: int) -> None:
        """Enable high frequency updates for a specified duration."""
        self._high_freq_end_time = datetime.now() + timedelta(seconds=duration_seconds)
        self.update_interval = UPDATE_INTERVAL_HIGH_FREQ
        
        _LOGGER.info(
            "Enabled high frequency mode for %d seconds", 
            duration_seconds
        )
        
        # Trigger immediate update
        await self.async_request_refresh()

    def reset_update_frequency(self) -> None:
        """Reset to normal update frequency."""
        self._high_freq_end_time = None
        self.update_interval = UPDATE_INTERVAL_NORMAL
        _LOGGER.info("Reset to normal update frequency")

    @property
    def parking_spots(self) -> list[dict[str, Any]]:
        """Get list of parking spots."""
        if not self.data:
            return []
        return self.data.get("features", [])