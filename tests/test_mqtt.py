"""Tests for MQTT publisher."""

from unittest.mock import MagicMock, patch

import pytest

from pi_stats.common.mqtt import MQTTPublisher


class TestMQTTPublisher:
    """Tests for MQTTPublisher class."""

    def test_init_stores_config(self) -> None:
        publisher = MQTTPublisher(
            broker="192.168.1.1",
            port=1884,
            username="user",
            password="pass",
            keepalive=120,
        )
        assert publisher.broker == "192.168.1.1"
        assert publisher.port == 1884
        assert publisher.username == "user"
        assert publisher.password == "pass"
        assert publisher.keepalive == 120

    def test_init_defaults(self) -> None:
        publisher = MQTTPublisher(broker="localhost")
        assert publisher.broker == "localhost"
        assert publisher.port == 1883
        assert publisher.username is None
        assert publisher.password is None
        assert publisher.keepalive == 60

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_connect_creates_client(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        publisher.connect()

        mock_client.connect.assert_called_once_with("localhost", 1883, 60)
        assert publisher._connected is True

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_connect_with_auth(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(
            broker="localhost",
            username="admin",
            password="secret",
        )
        publisher.connect()

        mock_client.username_pw_set.assert_called_once_with("admin", "secret")

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_connect_without_auth(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        publisher.connect()

        mock_client.username_pw_set.assert_not_called()

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_disconnect(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        publisher.connect()
        publisher.disconnect()

        mock_client.disconnect.assert_called_once()
        assert publisher._connected is False

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_disconnect_when_not_connected(self, mock_client_class: MagicMock) -> None:
        publisher = MQTTPublisher(broker="localhost")
        publisher.disconnect()  # Should not raise

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_publish_success(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.rc = 0  # MQTT_ERR_SUCCESS
        mock_client.publish.return_value = mock_result
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        publisher.connect()
        success = publisher.publish("test/topic", "payload")

        assert success is True
        mock_client.publish.assert_called_once_with(
            "test/topic", payload="payload", qos=0, retain=False
        )
        mock_result.wait_for_publish.assert_called_once()

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_publish_without_wait(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.rc = 0
        mock_client.publish.return_value = mock_result
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        publisher.connect()
        publisher.publish("test/topic", "payload", wait=False)

        mock_result.wait_for_publish.assert_not_called()

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_publish_failure_returns_false(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.rc = 1  # Non-zero = error
        mock_client.publish.return_value = mock_result
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        publisher.connect()
        success = publisher.publish("test/topic", "payload")

        assert success is False

    def test_publish_when_not_connected_returns_false(self) -> None:
        publisher = MQTTPublisher(broker="localhost")
        success = publisher.publish("test/topic", "payload")
        assert success is False

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_context_manager(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        with MQTTPublisher(broker="localhost") as publisher:
            assert publisher._connected is True
            mock_client.connect.assert_called_once()

        mock_client.disconnect.assert_called_once()

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_context_manager_with_exception(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        with pytest.raises(ValueError), MQTTPublisher(broker="localhost"):
            raise ValueError("test error")

        # Should still disconnect even when exception occurs
        mock_client.disconnect.assert_called_once()

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_connect_failure_raises(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_client.connect.side_effect = ConnectionRefusedError("Connection refused")
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        with pytest.raises(ConnectionRefusedError):
            publisher.connect()

    @patch("pi_stats.common.mqtt.mqtt.Client")
    def test_publish_with_qos_and_retain(self, mock_client_class: MagicMock) -> None:
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.rc = 0
        mock_client.publish.return_value = mock_result
        mock_client_class.return_value = mock_client

        publisher = MQTTPublisher(broker="localhost")
        publisher.connect()
        publisher.publish("test/topic", "payload", qos=1, retain=True)

        mock_client.publish.assert_called_once_with(
            "test/topic", payload="payload", qos=1, retain=True
        )
