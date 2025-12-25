#!/usr/bin/env python3
"""Read Raspberry Pi CPU temperature and publish to MQTT.

This script reads the CPU temperature using the vcgencmd utility
(available on Raspberry Pi) and publishes it to an MQTT topic.
"""

import argparse
import logging
import subprocess
import sys

from pi_stats.common.config import CPUTempSettings, load_env_file
from pi_stats.common.mqtt import MQTTPublisher

logger = logging.getLogger(__name__)


def get_cpu_temperature() -> float | None:
    """Get the CPU temperature from vcgencmd.

    Returns:
        The CPU temperature in Celsius, or None if it couldn't be read.
    """
    try:
        result = subprocess.run(
            ["vcgencmd", "measure_temp"],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        # Output format: "temp=45.0'C"
        temp_str = result.stdout.strip()
        temp_str = temp_str.replace("temp=", "").replace("'C", "")
        return float(temp_str)
    except FileNotFoundError:
        logger.error("vcgencmd not found - this script requires a Raspberry Pi")
        return None
    except subprocess.TimeoutExpired:
        logger.error("Timeout reading CPU temperature")
        return None
    except (ValueError, subprocess.CalledProcessError) as e:
        logger.error("Error reading CPU temperature: %s", e)
        return None


def run(dry_run: bool = False) -> int:
    """Main entry point.

    Args:
        dry_run: If True, print what would be sent instead of publishing.

    Returns:
        Exit code (0 for success, 1 for failure).
    """
    load_env_file()
    settings = CPUTempSettings.from_env()

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stderr,
    )

    temperature = get_cpu_temperature()
    if temperature is None:
        return 1

    topic = settings.mqtt_topic_template.format(hostname=settings.hostname)
    payload = str(temperature)

    if dry_run:
        print(f"{topic} {payload}")
        return 0

    try:
        with MQTTPublisher(
            broker=settings.mqtt_broker,
            port=settings.mqtt_port,
            username=settings.mqtt_username,
            password=settings.mqtt_password,
        ) as publisher:
            logger.info("Publishing %.1f°C to %s", temperature, topic)
            if publisher.publish(topic, payload):
                return 0
            return 1
    except Exception as e:
        logger.error("Failed to publish to MQTT: %s", e)
        return 1


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Read Raspberry Pi CPU temperature and publish to MQTT."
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
