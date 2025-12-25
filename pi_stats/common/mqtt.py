"""MQTT client wrapper for publishing messages."""

import logging
from types import TracebackType

import paho.mqtt.client as mqtt

logger = logging.getLogger(__name__)


class MQTTPublisher:
    """Context manager for MQTT publishing.

    Usage:
        with MQTTPublisher(broker="192.168.0.72") as publisher:
            publisher.publish("my/topic", "payload")
    """

    def __init__(
        self,
        broker: str,
        port: int = 1883,
        username: str | None = None,
        password: str | None = None,
        keepalive: int = 60,
    ) -> None:
        """Initialize the MQTT publisher.

        Args:
            broker: MQTT broker hostname or IP address.
            port: MQTT broker port (default: 1883).
            username: Optional username for authentication.
            password: Optional password for authentication.
            keepalive: Keepalive interval in seconds (default: 60).
        """
        self.broker = broker
        self.port = port
        self.username = username
        self.password = password
        self.keepalive = keepalive
        self._client: mqtt.Client | None = None
        self._connected = False

    def connect(self) -> None:
        """Connect to the MQTT broker."""
        if self._connected:
            return

        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

        if self.username:
            self._client.username_pw_set(self.username, self.password)

        try:
            self._client.connect(self.broker, self.port, self.keepalive)
            self._connected = True
            logger.debug("Connected to MQTT broker %s:%d", self.broker, self.port)
        except Exception as e:
            logger.error("Failed to connect to MQTT broker %s:%d: %s", self.broker, self.port, e)
            raise

    def disconnect(self) -> None:
        """Disconnect from the MQTT broker."""
        if self._client and self._connected:
            self._client.disconnect()
            self._connected = False
            logger.debug("Disconnected from MQTT broker")

    def publish(
        self,
        topic: str,
        payload: str,
        qos: int = 0,
        retain: bool = False,
        wait: bool = True,
    ) -> bool:
        """Publish a message to an MQTT topic.

        Args:
            topic: The MQTT topic to publish to.
            payload: The message payload.
            qos: Quality of Service level (0, 1, or 2).
            retain: Whether to retain the message on the broker.
            wait: Whether to wait for publish confirmation.

        Returns:
            True if publish succeeded, False otherwise.
        """
        if not self._client or not self._connected:
            logger.error("Cannot publish: not connected to MQTT broker")
            return False

        try:
            result = self._client.publish(topic, payload=payload, qos=qos, retain=retain)
            if wait:
                result.wait_for_publish()
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                logger.error("MQTT publish failed for topic %s (rc=%d)", topic, result.rc)
                return False
            logger.debug("Published to %s", topic)
            return True
        except Exception as e:
            logger.error("Failed to publish to topic %s: %s", topic, e)
            return False

    def __enter__(self) -> "MQTTPublisher":
        """Enter context manager."""
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit context manager."""
        self.disconnect()
