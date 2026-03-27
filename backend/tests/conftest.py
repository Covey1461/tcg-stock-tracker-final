"""Shared test configuration for TCG Stock Tracker backend tests.

Provides:
- Hypothesis profiles for property-based tests
"""

import os
from hypothesis import HealthCheck, settings

# ---------------------------------------------------------------------------
# Hypothesis profiles
# ---------------------------------------------------------------------------

settings.register_profile(
    "ci",
    max_examples=100,
    suppress_health_check=[HealthCheck.too_slow],
)

settings.register_profile(
    "dev",
    max_examples=50,
    suppress_health_check=[HealthCheck.too_slow],
)

settings.register_profile(
    "fast",
    max_examples=10,
    suppress_health_check=[HealthCheck.too_slow],
)

# Activate profile based on environment variable (default: dev)
_profile = os.environ.get("HYPOTHESIS_PROFILE", "dev")
settings.load_profile(_profile)
