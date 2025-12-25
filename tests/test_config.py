"""Tests for configuration management."""

import os
from unittest.mock import patch

from pi_stats.common.config import (
    CPUTempSettings,
    Settings,
    USGSSettings,
    WeatherSettings,
)


class TestSettings:
    """Tests for base Settings class."""

    def test_defaults(self) -> None:
        settings = Settings()
        assert settings.mqtt_broker == "localhost"
        assert settings.mqtt_port == 1883
        assert settings.mqtt_username is None
        assert settings.mqtt_password is None
        assert settings.log_level == "INFO"

    def test_from_env_with_defaults(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings.from_env()
            assert settings.mqtt_broker == "localhost"
            assert settings.mqtt_port == 1883

    def test_from_env_with_values(self) -> None:
        env = {
            "MQTT_BROKER": "192.168.1.100",
            "MQTT_PORT": "1884",
            "MQTT_USERNAME": "admin",
            "MQTT_PASSWORD": "secret123",
            "LOG_LEVEL": "DEBUG",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = Settings.from_env()
            assert settings.mqtt_broker == "192.168.1.100"
            assert settings.mqtt_port == 1884
            assert settings.mqtt_username == "admin"
            assert settings.mqtt_password == "secret123"
            assert settings.log_level == "DEBUG"

    def test_empty_username_becomes_none(self) -> None:
        env = {
            "MQTT_USERNAME": "",
            "MQTT_PASSWORD": "",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = Settings.from_env()
            assert settings.mqtt_username is None
            assert settings.mqtt_password is None


class TestWeatherSettings:
    """Tests for WeatherSettings class."""

    def test_defaults(self) -> None:
        settings = WeatherSettings()
        assert settings.mqtt_topic_template == "weather/{location_id}/current"
        assert settings.influx_measurement == "weather_current"

    def test_from_env_inherits_base(self) -> None:
        env = {
            "MQTT_BROKER": "192.168.1.100",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = WeatherSettings.from_env()
            assert settings.mqtt_broker == "192.168.1.100"

    def test_from_env_with_weather_specific(self) -> None:
        env = {
            "WEATHER_MQTT_TOPIC_TEMPLATE": "custom/weather/{location_id}",
            "WEATHER_INFLUX_MEASUREMENT": "custom_weather",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = WeatherSettings.from_env()
            assert settings.mqtt_topic_template == "custom/weather/{location_id}"
            assert settings.influx_measurement == "custom_weather"


class TestUSGSSettings:
    """Tests for USGSSettings class."""

    def test_defaults(self) -> None:
        settings = USGSSettings()
        assert settings.mqtt_topic_template == "hydro/usgs/{site_no}/iv"
        assert settings.influx_measurement == "usgs_gauge"

    def test_from_env_with_usgs_specific(self) -> None:
        env = {
            "USGS_MQTT_TOPIC_TEMPLATE": "custom/usgs/{site_no}",
            "USGS_INFLUX_MEASUREMENT": "custom_gauge",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = USGSSettings.from_env()
            assert settings.mqtt_topic_template == "custom/usgs/{site_no}"
            assert settings.influx_measurement == "custom_gauge"


class TestCPUTempSettings:
    """Tests for CPUTempSettings class."""

    def test_defaults(self) -> None:
        settings = CPUTempSettings()
        assert settings.mqtt_topic_template == "raspberrypi/{hostname}/temperature"
        # hostname is set from os.uname().nodename

    def test_from_env_with_hostname(self) -> None:
        env = {
            "HOSTNAME": "mypi",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = CPUTempSettings.from_env()
            assert settings.hostname == "mypi"

    def test_from_env_with_custom_topic(self) -> None:
        env = {
            "CPU_TEMP_MQTT_TOPIC_TEMPLATE": "sensors/{hostname}/cpu",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = CPUTempSettings.from_env()
            assert settings.mqtt_topic_template == "sensors/{hostname}/cpu"
