"""
Centralized configuration constants.
Matches the NEW training pipeline (untitled14.py).
"""
from datetime import datetime

# ---------- Model Features ----------
CAT_COLS = ["Make", "Type", "Origin", "Color", "Options",
            "Fuel_Type", "Gear_Type", "Region"]

NUM_COLS = ["Year", "Engine_Size", "Mileage", "Car_Age",
            "Mileage_Per_Year", "Make_Freq"]

FEATURES = CAT_COLS + NUM_COLS

CURRENT_YEAR = datetime.now().year

# ---------- Validation Limits ----------
YEAR_MIN = 2000
YEAR_MAX = CURRENT_YEAR + 1
MILEAGE_MAX = 500_000
ENGINE_SIZE_MIN = 0.5
ENGINE_SIZE_MAX = 8.0

# ---------- Price Segments (for CI) ----------
PRICE_SEGMENTS = {
    "<30K":     (0, 30_000),
    "30-60K":   (30_000, 60_000),
    "60-100K":  (60_000, 100_000),
    "100-200K": (100_000, 200_000),
    "200K+":    (200_000, float("inf")),
}
