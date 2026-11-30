import logging

import requests
from django.conf import settings

logger = logging.getLogger("sutradhar")


def fetch_weather(city) -> dict:
    """Fetch current weather from Open-Meteo.

    Any failure is reported in the payload rather than raised, so the
    simulator always remains usable with manually configured scenarios.
    """
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature",
        "hourly": "temperature_2m,relative_humidity_2m",
        "daily": "temperature_2m_max",
        "forecast_days": 3,
        "timezone": "Asia/Kolkata",
    }
    try:
        response = requests.get(
            url, params=params, timeout=settings.OPEN_METEO_TIMEOUT_SECONDS
        )
        response.raise_for_status()
        payload = response.json()
        current = payload.get("current", {})
        hourly = payload.get("hourly", {})
        daily = payload.get("daily", {})
        return {
            "available": True,
            "source": "open-meteo",
            "observed_temperature_c": current.get("temperature_2m"),
            "relative_humidity_percentage": current.get("relative_humidity_2m"),
            "apparent_temperature_c": current.get("apparent_temperature"),
            "observed_at": current.get("time"),
            "forecast_max_c": (daily.get("temperature_2m_max") or [None])[0],
            "forecast_days": daily.get("time") or [],
            "hourly_time": hourly.get("time") or [],
            "hourly_temperature_c": hourly.get("temperature_2m") or [],
            "hourly_relative_humidity_percentage": hourly.get("relative_humidity_2m") or [],
            "note": "Observed and forecast weather. Scenario parameters remain user-defined.",
        }
    except Exception as exc:  # noqa: BLE001 - external API failure must be non-fatal
        logger.warning("Open-Meteo fetch failed: %s", exc)
        return {
            "available": False,
            "source": "open-meteo",
            "error": "Weather service unavailable. Manual scenarios remain available.",
            "note": "Weather is optional; simulation does not depend on it.",
        }