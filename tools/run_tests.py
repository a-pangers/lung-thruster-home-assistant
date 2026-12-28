"""Starts pytest with the newest Home Assistant, which is a little ahead of the newest test package."""

import sys

import homeassistant  # noqa: F401  Must come before anything that brings httpx.
from homeassistant.components import logger

# The test package for 2026.10 still asks for this one.
if not hasattr(logger, "_clear_logger_overwrites"):
    logger._clear_logger_overwrites = lambda hass: None

import pytest

sys.exit(pytest.main(sys.argv[1:]))
