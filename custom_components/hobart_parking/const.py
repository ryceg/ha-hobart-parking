"""Constants for the Hobart Parking integration."""
from datetime import timedelta

# Integration constants
DOMAIN = "hobart_parking"
NAME = "Hobart Parking"
VERSION = "1.0.0"

# Configuration keys
CONF_API_URL = "api_url"
CONF_ZONES = "zones"
CONF_UPDATE_INTERVAL = "update_interval"
CONF_ZONE_NAME = "zone_name"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_RADIUS = "radius"
CONF_PARKING_TYPES = "parking_types"

# Default values
DEFAULT_API_URL = "https://parkmyride.au/api/AzureMapsService/MapData/"
DEFAULT_UPDATE_INTERVAL = 300  # 5 minutes in seconds
DEFAULT_ZONE_RADIUS = 500  # 500 meters
DEFAULT_HIGH_FREQ_INTERVAL = 30  # 30 seconds for high frequency mode

# API constants
API_TIMEOUT = 30
API_MAP_TYPE = "ParkingSpot"
API_FILTER_DESCRIPTION = "Available Spot"
API_FILTER_VALUE = "Yes"

# Parking types
PARKING_TYPE_STANDARD = "Standard"
PARKING_TYPE_ACCESSIBILITY = "Accessibility"
PARKING_TYPES = [PARKING_TYPE_STANDARD, PARKING_TYPE_ACCESSIBILITY]

# Update intervals
UPDATE_INTERVAL_NORMAL = timedelta(seconds=DEFAULT_UPDATE_INTERVAL)
UPDATE_INTERVAL_HIGH_FREQ = timedelta(seconds=DEFAULT_HIGH_FREQ_INTERVAL)

# Service names
SERVICE_REFRESH_DATA = "refresh_data"
SERVICE_SET_HIGH_FREQUENCY = "set_high_frequency"
SERVICE_RESET_FREQUENCY = "reset_frequency"

# Entity attributes
ATTR_BAY_NUMBER = "bay_number"
ATTR_STREET_NAME = "street_name"
ATTR_ADDRESS = "address"
ATTR_PARKING_TYPE = "parking_type"
ATTR_DISTANCE_FROM_ZONE = "distance_from_zone"
ATTR_ZONE_NAME = "zone_name"
ATTR_COORDINATES = "coordinates"
ATTR_GOOGLE_MAPS = "google_maps"
ATTR_LAST_UPDATED = "last_updated"

# Device info
MANUFACTURER = "City of Hobart"
MODEL = "ParkMyRide"

# Icons
ICON_PARKING_AVAILABLE = "mdi:parking"
ICON_PARKING_UNAVAILABLE = "mdi:parking-off"
ICON_PARKING_ACCESSIBILITY = "mdi:wheelchair-accessibility"