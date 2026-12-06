PROJECT_NAME = "Gold Chart"
VERSION = "0.2.0"
TIMEZONE = "Africa/Windhoek"

SERIES = {
    "DTWEXBGS": {
        "name": "US Broad Trade-Weighted Dollar Index",
        "source": "FRED",
        "unit": "index points",
        "native_frequency": "daily",
    },
    "DFII10": {
        "name": "10-Year TIPS Real Yield",
        "source": "FRED",
        "unit": "percent",
        "native_frequency": "daily",
    },
}

CHART_METHODS = ["dual_axis", "base_100", "z_score"]
DEFAULT_CHART_METHOD = "base_100"

AVAILABLE_FREQUENCIES = ["daily", "weekly", "monthly"]
DEFAULT_FREQUENCY = "daily"

DISPLAY_RANGES = ["1M", "3M", "6M", "1Y", "5Y", "MAX"]

LIVE_DATA_ENABLED = False
TELEGRAM_ENABLED = False
