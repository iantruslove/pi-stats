# pi-stats

Raspberry Pi statistics collector that publishes data to MQTT in InfluxDB line protocol format.

## Features

- **Weather Data**: Fetches current weather conditions from Open-Meteo for configured locations
- **USGS Stream Gauges**: Fetches real-time water level and flow data from USGS monitoring sites
- **CPU Temperature**: Reads Raspberry Pi CPU temperature (requires `vcgencmd`)

All data is published to an MQTT broker in InfluxDB line protocol format for easy ingestion into time-series databases.

## Installation

Requires Python 3.11+.

```bash
# Clone the repository
git clone https://github.com/yourusername/pi-stats.git
cd pi-stats

# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv sync

# For development (includes linting, testing tools)
uv sync --group dev
```

## Configuration

Copy the example environment file and edit it with your MQTT broker details:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:

```env
MQTT_BROKER=192.168.0.1
MQTT_PORT=1883
MQTT_USERNAME=admin
MQTT_PASSWORD=your-password
LOG_LEVEL=INFO
```

## Usage

### Weather Data

Fetches current weather for 13 configured locations (Nevada/California region) and publishes to MQTT:

```bash
# Run with MQTT publishing
uv run pi-stats-weather

# Dry run (print to stdout without publishing)
uv run pi-stats-weather --dry-run
```

### USGS Stream Gauges

Fetches data from 25 USGS water monitoring sites (Truckee, Yuba, Walker, Carson basins):

```bash
# Run with MQTT publishing
uv run pi-stats-usgs

# Dry run
uv run pi-stats-usgs --dry-run
```

### CPU Temperature

Reads Raspberry Pi CPU temperature (must be run on a Raspberry Pi):

```bash
# Run with MQTT publishing
uv run pi-stats-cpu-temp

# Dry run
uv run pi-stats-cpu-temp --dry-run
```

### Running as Modules

You can also run the scripts as Python modules:

```bash
uv run python -m pi_stats.scripts.weather --dry-run
uv run python -m pi_stats.scripts.usgs_gauges --dry-run
uv run python -m pi_stats.scripts.cpu_temp --dry-run
```

## Scheduling

These scripts are designed to be run periodically via cron or systemd timers:

```cron
# Run weather every 15 minutes
*/15 * * * * cd /path/to/pi-stats && /path/to/.venv/bin/python -m pi_stats.scripts.weather

# Run USGS gauges every 15 minutes
*/15 * * * * cd /path/to/pi-stats && /path/to/.venv/bin/python -m pi_stats.scripts.usgs_gauges

# Run CPU temp every 5 minutes
*/5 * * * * cd /path/to/pi-stats && /path/to/.venv/bin/python -m pi_stats.scripts.cpu_temp
```

## Development

This project uses [just](https://github.com/casey/just) as a command runner. Run `just` to see all available commands.

### Quick Reference

```bash
just              # List all commands
just install-dev  # Install with dev dependencies
just check        # Run linting + type checking
just test         # Run tests
just test-cov     # Run tests with coverage
just lint-fix     # Auto-fix linting issues
just format       # Format code
```

### Linting and Formatting

```bash
just lint         # Run ruff linter
just lint-fix     # Auto-fix linting issues
just format       # Run ruff formatter
just format-check # Check formatting without changes
```

### Type Checking

```bash
just typecheck    # Run mypy
```

### Testing

```bash
just test         # Run all tests
just test-cov     # Run with coverage report
```

### Pre-commit Hooks

```bash
just hooks-install  # Install pre-commit hooks
just hooks-run      # Run hooks on all files
```

### Running Scripts

```bash
just weather-dry  # Weather dry-run
just usgs-dry     # USGS dry-run
just cpu-temp-dry # CPU temp dry-run
```

## Project Structure

```
pi-stats/
├── pi_stats/
│   ├── __init__.py
│   ├── common/
│   │   ├── __init__.py
│   │   ├── config.py      # Configuration with .env support
│   │   ├── influx.py      # InfluxDB line protocol formatting
│   │   └── mqtt.py        # MQTT publisher wrapper
│   └── scripts/
│       ├── __init__.py
│       ├── cpu_temp.py    # CPU temperature collector
│       ├── usgs_gauges.py # USGS stream gauge collector
│       └── weather.py     # Weather data collector
├── tests/
│   ├── test_config.py
│   ├── test_influx.py
│   └── test_mqtt.py
├── justfile              # Task runner commands
├── pyproject.toml
├── .env.example
└── README.md
```

## MQTT Topics

| Script | Topic Pattern | Example |
|--------|--------------|---------|
| Weather | `weather/{location_id}/current` | `weather/reno_nv/current` |
| USGS | `hydro/usgs/{site_no}/iv` | `hydro/usgs/10348000/iv` |
| CPU Temp | `raspberrypi/{hostname}/temperature` | `raspberrypi/pi4/temperature` |

## License

MIT
