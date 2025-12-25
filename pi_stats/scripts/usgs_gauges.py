#!/usr/bin/env python3
"""Fetch USGS stream gauge data and publish to MQTT in InfluxDB line protocol.

Fetches instantaneous values (IV) from USGS water monitoring sites and
publishes them to MQTT topics for ingestion into InfluxDB or similar.
"""

import argparse
import logging
import sys
from datetime import datetime
from typing import Any

import requests

from pi_stats.common.config import USGSSettings, load_env_file
from pi_stats.common.influx import build_influx_line, datetime_to_ns
from pi_stats.common.mqtt import MQTTPublisher

logger = logging.getLogger(__name__)

# USGS instantaneous values (IV) API endpoint
USGS_IV_URL = "https://waterservices.usgs.gov/nwis/iv/"

# USGS parameter codes mapped to field names
PARAMETERS: dict[str, str] = {
    "00060": "discharge_cfs",         # Streamflow (cfs)
    "00065": "gage_height_ft",        # Gage height (ft)
    "00010": "water_temp_c",          # Water temperature (°C)
    "00300": "dissolved_oxygen_mgL",  # Dissolved Oxygen (mg/L)
    "00301": "dissolved_oxygen_pct",  # Dissolved Oxygen (% saturation)
    "00400": "ph",                    # pH (unitless)
    "63680": "turbidity_ntu",         # Turbidity (NTU/FNU)
    "00020": "air_temp_c",            # Air temperature (°C)
    "00025": "barometric_pressure",   # Barometric pressure
    "00035": "relative_humidity_pct", # Relative humidity (%)
}

# USGS monitoring sites (application data, not secrets)
SITES: list[dict[str, Any]] = [
    # Truckee basin
    {"site_no": "10337500", "name": "Truckee R at Tahoe City, CA", "basin": "Truckee"},
    {"site_no": "10338000", "name": "Truckee R nr Truckee, CA", "basin": "Truckee"},
    {"site_no": "10344500", "name": "Little Truckee R bl Boca Dam nr Truckee, CA", "basin": "Truckee"},
    {"site_no": "10348000", "name": "Truckee R at Reno, NV", "basin": "Truckee"},
    {"site_no": "10348200", "name": "Truckee R nr Sparks, NV", "basin": "Truckee"},
    {"site_no": "10350000", "name": "Truckee R at Vista, NV", "basin": "Truckee"},
    {"site_no": "10351300", "name": "Truckee Canal nr Wadsworth, NV", "basin": "Truckee"},
    # Yuba basin
    {"site_no": "11410000", "name": "M Yuba R nr North San Juan, CA", "basin": "Yuba"},
    {"site_no": "11413000", "name": "N Yuba R bl Goodyears Bar, CA", "basin": "Yuba"},
    {"site_no": "11418000", "name": "Yuba R bl Englebright Dam nr Smartsville, CA", "basin": "Yuba"},
    {"site_no": "11421000", "name": "Yuba R nr Marysville, CA", "basin": "Yuba"},
    # Walker basin
    {"site_no": "10293000", "name": "E Walker R nr Bridgeport, CA", "basin": "Walker"},
    {"site_no": "10293500", "name": "E Walker R abv Strosnider Ditch nr Mason, NV", "basin": "Walker"},
    {"site_no": "10294000", "name": "E Walker R abv Mason Valley nr Mason, NV", "basin": "Walker"},
    {"site_no": "10295000", "name": "E Walker R nr Mason, NV", "basin": "Walker"},
    {"site_no": "10296000", "name": "W Walker R bl L Walker R nr Coleville, CA", "basin": "Walker"},
    {"site_no": "10296500", "name": "W Walker R nr Coleville, CA", "basin": "Walker"},
    {"site_no": "10297500", "name": "W Walker R at Hoye Brg nr Wellington, NV", "basin": "Walker"},
    {"site_no": "10298500", "name": "W Walker R nr Wellington, NV", "basin": "Walker"},
    {"site_no": "10300000", "name": "W Walker R nr Hudson, NV", "basin": "Walker"},
    {"site_no": "10301000", "name": "Walker R at Mason, NV", "basin": "Walker"},
    {"site_no": "10301500", "name": "Walker R nr Wabuska, NV", "basin": "Walker"},
    # Carson basin
    {"site_no": "10308200", "name": "E Fk Carson R blw Markleeville Ck nr Markleeville, CA", "basin": "Carson"},
    {"site_no": "10309000", "name": "E Fk Carson R nr Gardnerville, NV", "basin": "Carson"},
    {"site_no": "10311000", "name": "Carson R nr Carson City, NV", "basin": "Carson"},
]


def fetch_usgs_iv_multi(
    site_nos: list[str],
    parameter_codes: list[str],
) -> dict[str, dict[str, tuple[float, datetime]]]:
    """Fetch latest instantaneous values for multiple sites in a single request.

    Args:
        site_nos: List of USGS site numbers.
        parameter_codes: List of USGS parameter codes to fetch.

    Returns:
        Nested dict: {site_no: {param_code: (value, datetime)}}.
    """
    if not site_nos:
        return {}

    params = {
        "sites": ",".join(site_nos),
        "parameterCd": ",".join(parameter_codes),
        "format": "json",
    }

    try:
        resp = requests.get(USGS_IV_URL, params=params, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.error("Error fetching USGS data: %s", e)
        return {}

    try:
        data = resp.json()
    except ValueError as e:
        logger.error("Invalid JSON from USGS: %s", e)
        return {}

    result: dict[str, dict[str, tuple[float, datetime]]] = {}

    time_series = data.get("value", {}).get("timeSeries", [])
    if not time_series:
        logger.warning("No timeSeries in USGS response")
        return result

    for series in time_series:
        try:
            source_info = series.get("sourceInfo", {})
            site_code = source_info.get("siteCode", [{}])[0].get("value")

            variable = series.get("variable", {})
            var_code = variable.get("variableCode", [{}])[0].get("value")

            if not site_code or not var_code or var_code not in parameter_codes:
                continue

            values_list = series.get("values", [])
            if not values_list:
                continue

            value_entries = values_list[0].get("value", [])
            if not value_entries:
                continue

            latest = value_entries[-1]
            value_str = latest.get("value")
            dt_str = latest.get("dateTime")

            if value_str is None or dt_str is None:
                continue

            value_float = float(value_str)
            dt_obj = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))

            result.setdefault(site_code, {})[var_code] = (value_float, dt_obj)

        except (KeyError, IndexError, ValueError, TypeError) as e:
            logger.warning("Error parsing series from USGS: %s", e)
            continue

    return result


def build_site_influx_line(
    measurement: str,
    site: dict[str, Any],
    values: dict[str, tuple[float, datetime]],
) -> str | None:
    """Build an Influx line protocol string for one USGS site.

    Args:
        measurement: InfluxDB measurement name.
        site: Site configuration dictionary.
        values: Dict of {param_code: (value, datetime)} for this site.

    Returns:
        Influx line protocol string, or None if no valid fields.
    """
    site_no = site["site_no"]
    site_name = site.get("name", site_no)
    basin = site.get("basin")

    tags: dict[str, str | None] = {
        "site_no": site_no,
        "site_name": site_name,
        "basin": basin,
    }

    fields: dict[str, float] = {}
    latest_ts_ns: int | None = None

    for param_code, field_name in PARAMETERS.items():
        if param_code not in values:
            continue
        value, dt_obj = values[param_code]
        fields[field_name] = value

        ts_ns = datetime_to_ns(dt_obj)
        if latest_ts_ns is None or ts_ns > latest_ts_ns:
            latest_ts_ns = ts_ns

    if not fields:
        return None

    return build_influx_line(measurement, tags, fields, latest_ts_ns)


def publish_gauges(settings: USGSSettings, dry_run: bool = False) -> None:
    """Fetch USGS gauge data and publish to MQTT.

    Args:
        settings: USGS settings instance.
        dry_run: If True, print instead of publishing.
    """
    if not SITES:
        logger.warning("No sites configured")
        return

    site_nos = [site["site_no"] for site in SITES]
    param_codes = list(PARAMETERS.keys())

    logger.info("Fetching USGS data for %d sites", len(site_nos))
    all_values = fetch_usgs_iv_multi(site_nos, param_codes)

    messages: list[tuple[str, str]] = []

    for site in SITES:
        site_no = site["site_no"]
        site_name = site.get("name", site_no)

        site_values = all_values.get(site_no, {})
        if not site_values:
            logger.warning("No values for site %s (%s)", site_no, site_name)
            continue

        line = build_site_influx_line(settings.influx_measurement, site, site_values)
        if not line:
            logger.warning("No fields for site %s (%s)", site_no, site_name)
            continue

        topic = settings.mqtt_topic_template.format(site_no=site_no)
        messages.append((topic, line))

    if dry_run:
        for topic, line in messages:
            print(f"{topic} {line}")
        return

    if not messages:
        logger.info("No USGS data to publish")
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
    settings = USGSSettings.from_env()

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stderr,
    )

    publish_gauges(settings, dry_run=dry_run)
    return 0


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Fetch USGS gauge data and publish to MQTT in Influx line protocol."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print messages that would be sent to MQTT, but do not publish.",
    )
    args = parser.parse_args()

    sys.exit(run(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
