"""Tests for InfluxDB line protocol formatting."""

from datetime import UTC, datetime

import pytest

from pi_stats.common.influx import (
    build_influx_line,
    datetime_to_ns,
)


class TestDatetimeToNs:
    """Tests for datetime_to_ns function."""

    def test_utc_datetime(self) -> None:
        dt = datetime(2024, 1, 15, 12, 30, 45, tzinfo=UTC)
        ns = datetime_to_ns(dt)
        assert ns == 1705321845000000000

    def test_naive_datetime_assumes_utc(self) -> None:
        dt = datetime(2024, 1, 15, 12, 30, 45)
        ns = datetime_to_ns(dt)
        assert ns == 1705321845000000000

    def test_epoch(self) -> None:
        dt = datetime(1970, 1, 1, 0, 0, 0, tzinfo=UTC)
        ns = datetime_to_ns(dt)
        assert ns == 0


class TestBuildInfluxLine:
    """Tests for build_influx_line function."""

    def test_simple_line(self) -> None:
        line = build_influx_line(
            measurement="cpu",
            tags={"host": "server1"},
            fields={"usage": 45.5},
        )
        assert line == "cpu,host=server1 usage=45.5"

    def test_with_timestamp(self) -> None:
        line = build_influx_line(
            measurement="cpu",
            tags={"host": "server1"},
            fields={"usage": 45.5},
            timestamp_ns=1705321845000000000,
        )
        assert line == "cpu,host=server1 usage=45.5 1705321845000000000"

    def test_multiple_tags_sorted(self) -> None:
        line = build_influx_line(
            measurement="weather",
            tags={"location": "reno", "state": "NV", "country": "US"},
            fields={"temp": 72.0},
        )
        # Tags should be sorted alphabetically
        assert line == "weather,country=US,location=reno,state=NV temp=72.0"

    def test_multiple_fields_sorted(self) -> None:
        line = build_influx_line(
            measurement="weather",
            tags={"location": "reno"},
            fields={"temp": 72.0, "humidity": 30, "pressure": 1013.25},
        )
        # Fields should be sorted alphabetically
        assert "humidity=30i" in line
        assert "pressure=1013.25" in line
        assert "temp=72.0" in line

    def test_integer_field_has_suffix(self) -> None:
        line = build_influx_line(
            measurement="count",
            tags={},
            fields={"value": 42},
        )
        assert line == "count value=42i"

    def test_boolean_field(self) -> None:
        line = build_influx_line(
            measurement="status",
            tags={},
            fields={"active": True, "error": False},
        )
        assert "active=t" in line
        assert "error=f" in line

    def test_string_field(self) -> None:
        line = build_influx_line(
            measurement="log",
            tags={},
            fields={"message": "hello world"},
        )
        assert line == 'log message="hello world"'

    def test_escapes_spaces_in_tags(self) -> None:
        line = build_influx_line(
            measurement="weather",
            tags={"location": "Carson City"},
            fields={"temp": 70.0},
        )
        assert r"location=Carson\ City" in line

    def test_escapes_commas_in_tags(self) -> None:
        line = build_influx_line(
            measurement="test",
            tags={"label": "a,b,c"},
            fields={"value": 1.0},
        )
        assert r"label=a\,b\,c" in line

    def test_escapes_equals_in_tags(self) -> None:
        line = build_influx_line(
            measurement="test",
            tags={"equation": "x=1"},
            fields={"value": 1.0},
        )
        assert r"equation=x\=1" in line

    def test_escapes_quotes_in_string_field(self) -> None:
        line = build_influx_line(
            measurement="log",
            tags={},
            fields={"message": 'He said "hello"'},
        )
        assert r'"He said \"hello\""' in line

    def test_none_tags_skipped(self) -> None:
        line = build_influx_line(
            measurement="test",
            tags={"a": "1", "b": None, "c": "3"},
            fields={"value": 1.0},
        )
        assert "a=1" in line
        assert "c=3" in line
        assert "b=" not in line

    def test_none_fields_skipped(self) -> None:
        line = build_influx_line(
            measurement="test",
            tags={},
            fields={"a": 1.0, "b": None, "c": 3.0},
        )
        assert "a=1.0" in line
        assert "c=3.0" in line
        assert "b=" not in line

    def test_empty_fields_raises(self) -> None:
        with pytest.raises(ValueError, match="At least one non-None field"):
            build_influx_line(
                measurement="test",
                tags={},
                fields={},
            )

    def test_all_none_fields_raises(self) -> None:
        with pytest.raises(ValueError, match="At least one non-None field"):
            build_influx_line(
                measurement="test",
                tags={},
                fields={"a": None, "b": None},
            )

    def test_no_tags(self) -> None:
        line = build_influx_line(
            measurement="test",
            tags={},
            fields={"value": 42.0},
        )
        assert line == "test value=42.0"

    def test_measurement_with_spaces_escaped(self) -> None:
        line = build_influx_line(
            measurement="my measurement",
            tags={},
            fields={"value": 1.0},
        )
        assert line.startswith(r"my\ measurement")
