"""Configuration management with environment variable support."""

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Settings:
    """Application settings loaded from environment variables."""

    # MQTT settings
    mqtt_broker: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str | None = None
    mqtt_password: str | None = None

    # Logging
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        """Load settings from environment variables."""
        return cls(
            mqtt_broker=os.getenv("MQTT_BROKER", "localhost"),
            mqtt_port=int(os.getenv("MQTT_PORT", "1883")),
            mqtt_username=os.getenv("MQTT_USERNAME") or None,
            mqtt_password=os.getenv("MQTT_PASSWORD") or None,
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )


@dataclass
class WeatherSettings(Settings):
    """Settings specific to the weather script."""

    mqtt_topic_template: str = "weather/{location_id}/current"
    influx_measurement: str = "weather_current"

    @classmethod
    def from_env(cls) -> "WeatherSettings":
        """Load weather settings from environment variables."""
        base = Settings.from_env()
        return cls(
            mqtt_broker=base.mqtt_broker,
            mqtt_port=base.mqtt_port,
            mqtt_username=base.mqtt_username,
            mqtt_password=base.mqtt_password,
            log_level=base.log_level,
            mqtt_topic_template=os.getenv(
                "WEATHER_MQTT_TOPIC_TEMPLATE", "weather/{location_id}/current"
            ),
            influx_measurement=os.getenv("WEATHER_INFLUX_MEASUREMENT", "weather_current"),
        )


@dataclass
class USGSSettings(Settings):
    """Settings specific to the USGS gauges script."""

    mqtt_topic_template: str = "hydro/usgs/{site_no}/iv"
    influx_measurement: str = "usgs_gauge"

    @classmethod
    def from_env(cls) -> "USGSSettings":
        """Load USGS settings from environment variables."""
        base = Settings.from_env()
        return cls(
            mqtt_broker=base.mqtt_broker,
            mqtt_port=base.mqtt_port,
            mqtt_username=base.mqtt_username,
            mqtt_password=base.mqtt_password,
            log_level=base.log_level,
            mqtt_topic_template=os.getenv("USGS_MQTT_TOPIC_TEMPLATE", "hydro/usgs/{site_no}/iv"),
            influx_measurement=os.getenv("USGS_INFLUX_MEASUREMENT", "usgs_gauge"),
        )


@dataclass
class CPUTempSettings(Settings):
    """Settings specific to the CPU temperature script."""

    hostname: str = field(default_factory=lambda: os.uname().nodename)
    mqtt_topic_template: str = "raspberrypi/{hostname}/temperature"

    @classmethod
    def from_env(cls) -> "CPUTempSettings":
        """Load CPU temp settings from environment variables."""
        base = Settings.from_env()
        hostname = os.getenv("HOSTNAME") or os.uname().nodename
        return cls(
            mqtt_broker=base.mqtt_broker,
            mqtt_port=base.mqtt_port,
            mqtt_username=base.mqtt_username,
            mqtt_password=base.mqtt_password,
            log_level=base.log_level,
            hostname=hostname,
            mqtt_topic_template=os.getenv(
                "CPU_TEMP_MQTT_TOPIC_TEMPLATE", "raspberrypi/{hostname}/temperature"
            ),
        )


def load_env_file(env_file: Path | None = None) -> None:
    """Load environment variables from a .env file.

    Args:
        env_file: Path to the .env file. If None, looks for .env in current
                  directory and parent directories.
    """
    if env_file:
        load_dotenv(env_file)
    else:
        load_dotenv()


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    load_env_file()
    return Settings.from_env()
