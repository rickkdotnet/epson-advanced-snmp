"""Constants for Epson Advanced SNMP."""

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "epson_advanced_snmp"
DEFAULT_COMMUNITY = "public"
UPDATE_INTERVAL = timedelta(seconds=30)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR)
STATUS_OPTIONS = ("ready", "printing", "busy", "waiting", "error", "warning", "sleep", "offline", "unknown")
POLL_SECONDS = "poll_seconds"
JOB_METADATA = "job_metadata"