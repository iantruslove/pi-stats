# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/claude-code) when working with this codebase.

## Project Overview

pi-stats is a Python project for collecting environmental and system data on a Raspberry Pi and publishing it to an MQTT broker in InfluxDB line protocol format. The data is consumed by a time-series database for monitoring and visualization.

## Architecture

### Package Structure

```
pi_stats/
├── common/           # Shared utilities
│   ├── config.py     # Environment-based configuration
│   ├── mqtt.py       # MQTT client wrapper (context manager)
│   └── influx.py     # InfluxDB line protocol formatting
└── scripts/          # Standalone data collectors
    ├── cpu_temp.py   # Raspberry Pi CPU temperature
    ├── weather.py    # Open-Meteo weather API
    └── usgs_gauges.py # USGS water monitoring API
```

### Key Patterns

1. **Configuration**: All settings come from environment variables (loaded via `python-dotenv`). Scripts use typed settings dataclasses from `config.py`.

2. **MQTT Publishing**: The `MQTTPublisher` class in `mqtt.py` is a context manager that handles connection/disconnection cleanly.

3. **InfluxDB Line Protocol**: The `build_influx_line()` function in `influx.py` handles proper escaping and formatting.

4. **Script Pattern**: Each script follows the same pattern:
   - `main()` - CLI entry point with argparse
   - `run(dry_run=False)` - Main logic, returns exit code
   - Domain-specific fetch/publish functions

## Common Commands

Use `just` for common tasks (run `just` to see all commands):

```bash
just install-dev  # Install with dev dependencies
just check        # Run linting + type checking
just test         # Run tests
just test-cov     # Run tests with coverage
just lint-fix     # Auto-fix linting issues
just format       # Format code
just weather-dry  # Run weather script (dry-run)
just usgs-dry     # Run USGS script (dry-run)
just clean        # Clean build artifacts
```

Or use uv directly:

```bash
uv sync --group dev
uv run pytest
uv run ruff check .
uv run mypy pi_stats tests
```

## Data Sources

- **Weather**: Open-Meteo API (free, no auth required)
- **USGS Gauges**: USGS Instantaneous Values API (free, no auth required)
- **CPU Temp**: `vcgencmd measure_temp` (Raspberry Pi only)

## Configuration

All configuration via environment variables (see `.env.example`):
- `MQTT_BROKER`, `MQTT_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`
- `LOG_LEVEL`
- Script-specific topic templates and measurement names

## Testing

Tests are in `tests/` and use pytest. The common modules have good coverage:
- `test_influx.py` - Line protocol formatting and escaping
- `test_mqtt.py` - MQTT client with mocked paho-mqtt
- `test_config.py` - Settings loading from environment

Scripts are designed to be testable via dependency injection (settings passed in).

## Adding New Data Collectors

1. Create a new settings class in `config.py` inheriting from `Settings`
2. Create the script in `scripts/` following the existing pattern
3. Add an entry point in `pyproject.toml` under `[project.scripts]`
4. Add tests for any new common utilities
