import os
from pathlib import Path

APP_NAME = "دستیار هوشمند بهنام آذرخرداد"
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
REQUEST_TIMEOUT_MS = int(os.getenv("REQUEST_TIMEOUT_MS", "15000"))
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
CORS_ORIGINS = [x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()]


def cors_origins():
    if CORS_ORIGINS:
        return CORS_ORIGINS
    if ENVIRONMENT == "development":
        return ["http://localhost:3000", "http://10.0.2.2:8000"]
    return []
