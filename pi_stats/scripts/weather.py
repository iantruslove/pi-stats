#!/usr/bin/env python3
"""Fetch current weather conditions and publish to MQTT in InfluxDB line protocol.

Metrics (per location):
- temperature_f        (°F, 2 m)
- temperature_c        (°C, derived)
- pressure_msl_hpa     (hPa, mean sea level)
- wind_speed_mph       (mph, 10 m)
- wind_direction_deg   (degrees, 10 m)
- precipitation_mm     (mm)

Data source: Open-Meteo (no API key required).
"""

import argparse
import logging
import sys
import time
from typing import Any

import requests

from pi_stats.common.config import WeatherSettings, load_env_file
from pi_stats.common.influx import build_influx_line
from pi_stats.common.mqtt import MQTTPublisher

logger = logging.getLogger(__name__)

# Open-Meteo endpoint
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Open-Meteo query parameters
OPEN_METEO_PARAMS_BASE: dict[str, str] = {
    "current": ",".join([
        "temperature_2m",
        "pressure_msl",
        "wind_speed_10m",
        "wind_direction_10m",
        "precipitation",
    ]),
    "temperature_unit": "fahrenheit",
    "wind_speed_unit": "mph",
    "precipitation_unit": "mm",
    "timezone": "auto",
}

# Locations to query (application data, not secrets)
LOCATIONS: list[dict[str, Any]] = [
    # Nevada
    {"id": "carson_city_nv", "name": "Carson City, NV", "state": "NV",
     "latitude": 39.1638, "longitude": -119.7674},
    {"id": "home", "name": "Home", "state": "NV",
     "latitude": 39.48101, "longitude": -119.84292},
    {"id": "reno_nv", "name": "Reno, NV", "state": "NV",
     "latitude": 39.5296329, "longitude": -119.8138027},
    {"id": "sparks_nv", "name": "Sparks, NV", "state": "NV",
     "latitude": 39.5349, "longitude": -119.753},
    {"id": "verdi_nv", "name": "Verdi, NV", "state": "NV",
     "latitude": 39.51824, "longitude": -119.98881},
    # California
    {"id": "roseville_ca", "name": "Roseville, CA", "state": "CA",
     "latitude": 38.752125, "longitude": -121.288010},
    {"id": "grass_valley_ca", "name": "Grass Valley, CA", "state": "CA",
     "latitude": 39.219063, "longitude": -121.061058},
    {"id": "truckee_ca", "name": "Truckee, CA", "state": "CA",
     "latitude": 39.32796, "longitude": -120.18325},
    {"id": "donner_summit_ca", "name": "Donner Summit, CA", "state": "CA",
     "latitude": 39.326571, "longitude": -120.392981},
    {"id": "auburn_ca", "name": "Auburn, CA", "state": "CA",
     "latitude": 38.896564, "longitude": -121.076889},
    {"id": "floriston_ca", "name": "Floriston, CA", "state": "CA",
     "latitude": 39.39463, "longitude": -120.02131},
    {"id": "kingvale_ca", "name": "Kingvale, CA", "state": "CA",
     "latitude": 39.321, "longitude": -120.43831},
    {"id": "meyers_ca", "name": "Meyers, CA", "state": "CA",
     "latitude": 38.8561111111, "longitude": -120.0130555556},
]


def fetch_weather_for_location(location: dict[str, Any]) -> dict[str, Any] | None:
    """Fetch weather data from Open-Meteo for a single location.

    Args:
        location: Location dictionary with id, name, latitude, longitude.

    Returns:
        Dictionary of field values, or None on error.
    """
    params = dict(OPEN_METEO_PARAMS_BASE)
    params["latitude"] = str(location["latitude"])
    params["longitude"] = str(location["longitude"])

    try:
        resp = requests.get(OPEN_METEO_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        logger.error("Request failed for %s: %s", location["id"], e)
        return None

    current = data.get("current") or {}
    if not current:
        logger.error("No 'current' block in response for %s", location["id"])
        return None

    fields: dict[str, Any] = {}

    def add_field(dst_key: str, src_key: str) -> None:
        value = current.get(src_key)
        if value is not None:
            try:
                fields[dst_key] = float(value)
            except (TypeError, ValueError):
                logger.warning(
                    "Non-numeric value for %s at %s: %r", dst_key, location["id"], value
                )

    add_field("temperature_f", "temperature_2m")
    add_field("pressure_msl_hpa", "pressure_msl")
    add_field("wind_speed_mph", "wind_speed_10m")
    add_field("wind_direction_deg", "wind_direction_10m")
    add_field("precipitation_mm", "precipitation")

    # Derive Celsius temperature
    temp_f = current.get("temperature_2m")
    if temp_f is not None:
        try:
            temp_c = (float(temp_f) - 32.0) * (5.0 / 9.0)
            fields["temperature_c"] = round(temp_c, 1)
        except (TypeError, ValueError):
            pass

    if not fields:
        logger.warning("No usable fields for %s", location["id"])
        return None

    return fields


def publish_weather(settings: WeatherSettings, dry_run: bool = False) -> None:
    """Fetch weather for all locations and publish to MQTT.

    Args:
        settings: Weather settings instance.
        dry_run: If True, print instead of publishing.
    """
    timestamp_ns = int(time.time() * 1_000_000_000)
    messages: list[tuple[str, str]] = []

    for loc in LOCATIONS:
        fields = fetch_weather_for_location(loc)
        if not fields:
            continue

        tags = {
            "location_id": loc["id"],
            "location_name": loc["name"],
            "state": loc.get("state"),
        }

        try:
            line = build_influx_line(
                settings.influx_measurement,
                tags=tags,
                fields=fields,
                timestamp_ns=timestamp_ns,
            )
        except ValueError as e:
            logger.error("Failed to build Influx line for %s: %s", loc["id"], e)
            continue

        topic = settings.mqtt_topic_template.format(location_id=loc["id"])
        messages.append((topic, line))

    if dry_run:
        for topic, line in messages:
            print(f"{topic} {line}")
        return

    if not messages:
        logger.info("No weather data to publish")
        return

    try:
        with MQTTPublisher(
            broker=settings.mqtt_broker,
            port=settings.mqtt_port,
            username=settings.mqtt_username,
            password=settings.mqtt_password,
        ) as publisher:
            for topic, line in messages:
                logger.info("Publishing to %s", topic)
                publisher.publish(topic, line)
    except Exception as e:
        logger.error("Failed to publish to MQTT: %s", e)


def run(dry_run: bool = False) -> int:
    """Main entry point.

    Args:
        dry_run: If True, print what would be sent instead of publishing.

    Returns:
        Exit code (0 for success).
    """
    load_env_file()
    settings = WeatherSettings.from_env()

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stderr,
    )

    publish_weather(settings, dry_run=dry_run)
    return 0


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Fetch current weather for configured locations and publish to MQTT."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be sent to MQTT instead of publishing.",
    )
    args = parser.parse_args()

    sys.exit(run(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
