"""InfluxDB line protocol formatting utilities."""

from datetime import UTC, datetime
from typing import Any


def datetime_to_ns(dt: datetime) -> int:
    """Convert a datetime to nanoseconds since Unix epoch (UTC).

    Args:
        dt: A datetime object. If naive (no timezone), assumes UTC.

    Returns:
        Nanoseconds since Unix epoch.
    """
    dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    return int(dt.timestamp() * 1_000_000_000)


def _escape_tag_or_measurement(value: str) -> str:
    """Escape special characters in Influx tag keys, tag values, or measurement names.

    Escapes: backslash, space, comma, equals sign.
    """
    return (
        value.replace("\\", "\\\\")
        .replace(" ", r"\ ")
        .replace(",", r"\,")
        .replace("=", r"\=")
    )


def _escape_field_string(value: str) -> str:
    """Escape a string value for use as an Influx field value.

    Wraps the value in double quotes and escapes internal backslashes and quotes.
    """
    return '"' + value.replace("\\", "\\\\").replace('"', r"\"") + '"'


def _format_field_value(value: Any) -> str:
    """Format a Python value as an Influx field value.

    Args:
        value: The value to format.

    Returns:
        The Influx line protocol representation of the value.
    """
    if isinstance(value, bool):
        return "t" if value else "f"
    elif isinstance(value, int):
        # Use 'i' suffix for explicit integers
        return f"{value}i"
    elif isinstance(value, float):
        return repr(value)
    else:
        return _escape_field_string(str(value))


def build_influx_line(
    measurement: str,
    tags: dict[str, str | None],
    fields: dict[str, Any],
    timestamp_ns: int | None = None,
) -> str:
    """Build an InfluxDB line protocol string.

    Format: measurement,tag1=val1,tag2=val2 field1=1.23,field2="foo" 1234567890

    Args:
        measurement: The measurement name.
        tags: Dictionary of tag key-value pairs. None values are skipped.
        fields: Dictionary of field key-value pairs. None values are skipped.
        timestamp_ns: Optional timestamp in nanoseconds since Unix epoch.

    Returns:
        An InfluxDB line protocol string.

    Raises:
        ValueError: If no valid fields are provided.
    """
    # Filter out None values from fields
    valid_fields = {k: v for k, v in fields.items() if v is not None}
    if not valid_fields:
        raise ValueError("At least one non-None field is required for Influx line")

    # Format measurement
    m = _escape_tag_or_measurement(measurement)

    # Format tags (sorted for consistent output)
    tag_parts = []
    for k, v in sorted(tags.items()):
        if v is not None:
            escaped_key = _escape_tag_or_measurement(str(k))
            escaped_val = _escape_tag_or_measurement(str(v))
            tag_parts.append(f"{escaped_key}={escaped_val}")

    prefix = f"{m},{','.join(tag_parts)}" if tag_parts else m

    # Format fields (sorted for consistent output)
    field_parts = []
    for k, v in sorted(valid_fields.items()):
        escaped_key = _escape_tag_or_measurement(str(k))
        field_val = _format_field_value(v)
        field_parts.append(f"{escaped_key}={field_val}")

    field_str = ",".join(field_parts)

    # Combine all parts
    if timestamp_ns is None:
        return f"{prefix} {field_str}"
    else:
        return f"{prefix} {field_str} {timestamp_ns:d}"
