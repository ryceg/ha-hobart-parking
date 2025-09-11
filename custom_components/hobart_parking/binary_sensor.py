"""Binary sensor platform for Hobart Parking integration."""
from __future__ import annotations

import logging
import re
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    MANUFACTURER,
    MODEL,
    ATTR_BAY_NUMBER,
    ATTR_STREET_NAME,
    ATTR_ADDRESS,
    ATTR_PARKING_TYPE,
    ATTR_DISTANCE_FROM_ZONE,
    ATTR_ZONE_NAME,
    ATTR_COORDINATES,
    ATTR_GOOGLE_MAPS,
    ATTR_LAST_UPDATED,
    ICON_PARKING_AVAILABLE,
    ICON_PARKING_UNAVAILABLE,
    ICON_PARKING_ACCESSIBILITY,
    PARKING_TYPE_ACCESSIBILITY,
)
from .coordinator import HobartParkingDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hobart Parking binary sensors based on a config entry."""
    coordinator: HobartParkingDataUpdateCoordinator = hass.data[DOMAIN][
        config_entry.entry_id
    ]

    entities = []
    
    # Create sensors for each parking spot
    for spot in coordinator.parking_spots:
        entities.append(HobartParkingSpotSensor(coordinator, spot))

    # Add summary sensors for each zone
    zones = config_entry.data.get("zones", [])
    for zone in zones:
        entities.append(HobartParkingZoneSensor(coordinator, zone))

    async_add_entities(entities)


class HobartParkingSpotSensor(CoordinatorEntity, BinarySensorEntity):
    """Representation of a parking spot sensor."""

    def __init__(
        self,
        coordinator: HobartParkingDataUpdateCoordinator,
        spot_data: dict[str, Any],
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._spot_data = spot_data
        self._spot_id = self._extract_spot_id(spot_data)
        self._attr_unique_id = f"{DOMAIN}_{self._spot_id}"

    def _extract_spot_id(self, spot_data: dict[str, Any]) -> str:
        """Extract a unique ID from spot data."""
        # Try to extract bay number from name
        name = spot_data.get("properties", {}).get("poi", {}).get("name", "")
        match = re.search(r"Bay (\d+)", name)
        if match:
            return f"bay_{match.group(1)}"
        
        # Fallback to coordinates if no bay number
        coords = spot_data.get("geometry", {}).get("coordinates", [0, 0])
        return f"spot_{abs(hash(f'{coords[0]}_{coords[1]}'))}"

    @property
    def name(self) -> str:
        """Return the name of the sensor."""
        poi = self._spot_data.get("properties", {}).get("poi", {})
        name = poi.get("name", "Unknown Parking Spot")
        return f"Hobart Parking {name}"

    @property
    def is_on(self) -> bool:
        """Return true if the parking spot is available."""
        # Find current spot data in coordinator
        current_spot = self._find_current_spot_data()
        if not current_spot:
            return False
            
        # Check if spot is available based on pin style
        pin_style = current_spot.get("properties", {}).get("pinstyle", "")
        return "hcc-blue" in pin_style

    @property
    def device_class(self) -> BinarySensorDeviceClass:
        """Return the device class."""
        return BinarySensorDeviceClass.OCCUPANCY

    @property
    def icon(self) -> str:
        """Return the icon for the sensor."""
        parking_type = self.extra_state_attributes.get(ATTR_PARKING_TYPE, "")
        
        if parking_type == PARKING_TYPE_ACCESSIBILITY:
            return ICON_PARKING_ACCESSIBILITY
        elif self.is_on:
            return ICON_PARKING_AVAILABLE
        else:
            return ICON_PARKING_UNAVAILABLE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        current_spot = self._find_current_spot_data()
        if not current_spot:
            return {}

        poi = current_spot.get("properties", {}).get("poi", {})
        coordinates = current_spot.get("geometry", {}).get("coordinates", [])
        zone_info = current_spot.get("zone_info", {})
        
        # Extract parking type from attributes
        parking_type = "Unknown"
        for attr in poi.get("attributes", []):
            if attr.get("description") == "Parking Type":
                parking_type = attr.get("value", "Unknown")
                break

        attributes = {
            ATTR_BAY_NUMBER: self._extract_bay_number(poi.get("name", "")),
            ATTR_STREET_NAME: poi.get("streetname", "Unknown"),
            ATTR_ADDRESS: current_spot.get("properties", {}).get("address", "Unknown"),
            ATTR_PARKING_TYPE: parking_type,
            ATTR_COORDINATES: f"{coordinates[1]}, {coordinates[0]}" if len(coordinates) == 2 else "Unknown",
            ATTR_GOOGLE_MAPS: poi.get("googlemaps"),
            ATTR_LAST_UPDATED: poi.get("urbioticalastupdate"),
        }
        
        # Add latitude/longitude for map display only if spot is available
        if len(coordinates) == 2 and self.is_on:
            attributes["latitude"] = coordinates[1]  # GeoJSON uses [lon, lat]
            attributes["longitude"] = coordinates[0]

        # Add zone information if available
        if zone_info:
            attributes[ATTR_ZONE_NAME] = zone_info.get("zone_name")
            attributes[ATTR_DISTANCE_FROM_ZONE] = round(zone_info.get("distance", 0), 1)

        return attributes

    def _extract_bay_number(self, name: str) -> str:
        """Extract bay number from spot name."""
        match = re.search(r"Bay (\d+)", name)
        return match.group(1) if match else "Unknown"

    def _find_current_spot_data(self) -> dict[str, Any] | None:
        """Find current spot data from coordinator."""
        if not self.coordinator.data:
            return None
            
        for spot in self.coordinator.data.get("features", []):
            if self._extract_spot_id(spot) == self._spot_id:
                return spot
        
        return None

    @property
    def device_info(self) -> dict[str, Any]:
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, "hobart_parking_system")},
            "name": "Hobart Parking System",
            "manufacturer": MANUFACTURER,
            "model": MODEL,
        }


class HobartParkingZoneSensor(CoordinatorEntity, BinarySensorEntity):
    """Representation of a zone summary sensor."""

    def __init__(
        self,
        coordinator: HobartParkingDataUpdateCoordinator,
        zone_data: dict[str, Any],
    ) -> None:
        """Initialize the zone sensor."""
        super().__init__(coordinator)
        self._zone_data = zone_data
        self._zone_name = zone_data.get("zone_name", "Unknown Zone")
        self._attr_unique_id = f"{DOMAIN}_zone_{self._zone_name.lower().replace(' ', '_')}"

    @property
    def name(self) -> str:
        """Return the name of the sensor."""
        return f"Hobart Parking {self._zone_name} Available"

    @property
    def is_on(self) -> bool:
        """Return true if there are available spots in the zone."""
        return self._count_available_spots() > 0

    @property
    def device_class(self) -> BinarySensorDeviceClass:
        """Return the device class."""
        return BinarySensorDeviceClass.OCCUPANCY

    @property
    def icon(self) -> str:
        """Return the icon for the sensor."""
        return ICON_PARKING_AVAILABLE if self.is_on else ICON_PARKING_UNAVAILABLE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        available_spots = self._count_available_spots()
        total_spots = self._count_total_spots()
        
        return {
            "available_spots": available_spots,
            "total_spots": total_spots,
            "occupancy_rate": round((1 - available_spots / max(total_spots, 1)) * 100, 1),
            "zone_name": self._zone_name,
            "zone_latitude": self._zone_data.get("latitude"),
            "zone_longitude": self._zone_data.get("longitude"),
            "zone_radius": self._zone_data.get("radius"),
        }

    def _count_available_spots(self) -> int:
        """Count available spots in the zone."""
        if not self.coordinator.data:
            return 0
            
        count = 0
        for spot in self.coordinator.data.get("features", []):
            zone_info = spot.get("zone_info", {})
            if zone_info.get("zone_name") == self._zone_name:
                pin_style = spot.get("properties", {}).get("pinstyle", "")
                if "hcc-blue" in pin_style:
                    count += 1
        
        return count

    def _count_total_spots(self) -> int:
        """Count total spots in the zone."""
        if not self.coordinator.data:
            return 0
            
        count = 0
        for spot in self.coordinator.data.get("features", []):
            zone_info = spot.get("zone_info", {})
            if zone_info.get("zone_name") == self._zone_name:
                count += 1
        
        return count

    @property
    def device_info(self) -> dict[str, Any]:
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, "hobart_parking_system")},
            "name": "Hobart Parking System",
            "manufacturer": MANUFACTURER,
            "model": MODEL,
        }