"""Configuration, read from environment variables (or a .env file)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

BASE_DIR = Path(__file__).resolve().parent

# Data source: "kobo", "odk" or "demo"
DATA_SOURCE = os.getenv("DATA_SOURCE", "demo").lower()

# KoboToolbox (https://kf.kobotoolbox.org or https://eu.kobotoolbox.org or your own server)
KOBO_URL = os.getenv("KOBO_URL", "https://kf.kobotoolbox.org").rstrip("/")
KOBO_TOKEN = os.getenv("KOBO_TOKEN", "")
KOBO_ASSET_UID = os.getenv("KOBO_ASSET_UID", "")

# ODK Central
ODK_URL = os.getenv("ODK_URL", "").rstrip("/")
ODK_EMAIL = os.getenv("ODK_EMAIL", "")
ODK_PASSWORD = os.getenv("ODK_PASSWORD", "")
ODK_PROJECT_ID = os.getenv("ODK_PROJECT_ID", "1")
ODK_FORM_ID = os.getenv("ODK_FORM_ID", "dca_pilot_survey")

# XLSForm used to translate choice codes into labels
XLSFORM_PATH = Path(os.getenv("XLSFORM_PATH", BASE_DIR / "form" / "DCA_Pilot_Mapping_Monitoring_XLSForm.xlsx"))

# Cache lifetime for API data, in seconds
CACHE_TTL = int(os.getenv("CACHE_TTL", "600"))
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "60"))

# Number of fake submissions in demo mode
DEMO_RECORDS = int(os.getenv("DEMO_RECORDS", "180"))

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8050"))
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
