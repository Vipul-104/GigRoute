"""Shared settings for the simulated Pune marketplace. No file I/O."""

from datetime import date, timedelta

RANDOM_SEED = 42
DEMO_DATE = date(2026, 12, 28)
HISTORY_START = DEMO_DATE - timedelta(days=90)
HISTORY_END = DEMO_DATE - timedelta(days=1)
OPEN_END = DEMO_DATE + timedelta(days=6)

# Pune local hours. End is exclusive, so 24 means the next midnight.
SHIFT_HOURS = {"Morning": (6, 12), "Afternoon": (12, 18), "Evening": (18, 24)}

# Approximate (latitude, longitude) in degrees, not individual GPS positions.
AREA_CENTERS = {
    "Kothrud": (18.5074, 73.8076),
    "Karve Nagar": (18.4898, 73.8203),
    "Deccan": (18.5148, 73.8359),  # Deccan Gymkhana
    "Baner": (18.5597, 73.7799),
    "Wakad": (18.5993, 73.7625),
    "Hinjewadi": (18.5946, 73.7185),
    "Viman Nagar": (18.5665, 73.9122),
    "Hadapsar": (18.4995, 73.9256),
    "Shivajinagar": (18.5306, 73.8474),
    "Kharadi": (18.5510, 73.9350),
}
WAREHOUSE_RADIUS_KM = 2.0


def within_demo_bounds(latitude: float, longitude: float) -> bool:
    """Screen numeric coordinates before the separate area-distance check."""
    return 18.35 <= latitude <= 18.75 and 73.60 <= longitude <= 74.10
