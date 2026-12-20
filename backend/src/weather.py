"""Open-Meteo weather fetcher with tight timeouts and graceful cold-wave fallback."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Dict, Tuple

from .pin_data import compute_feels_like_c, resolve_pin

COLD_WAVE_THRESHOLD_C = 6.0  # Triggers SNS alert when feels-like <= 6.0°C


def fetch_weather_for_pin(
    pin_code: str,
    timeout_sec: float = 4.0,
    allow_live_network: bool = True,
    simulated_drop_c: float = 0.0,
) -> Dict[str, object]:
    """Fetch current 2m temp & wind speed from Open-Meteo (free, no API key).

    Falls back cleanly to baseline regional winter temperatures if Open-Meteo
    is unreachable or times out, so cold-wave dispatch never breaks.
    """
    info = resolve_pin(pin_code)
    lat = float(info["lat"])
    lng = float(info["lng"])

    temp_c = float(info["base_temp_c"])
    wind_kmh = 9.0
    source = "fallback"

    if allow_live_network:
        url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lng}&current=temperature_2m,wind_speed_10m"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "WarmthGrid/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                if resp.status == 200:
                    payload = json.loads(resp.read().decode("utf-8"))
                    curr = payload.get("current") or {}
                    if "temperature_2m" in curr:
                        temp_c = float(curr["temperature_2m"])
                        wind_kmh = float(curr.get("wind_speed_10m", 6.0))
                        source = "open-meteo"
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            source = "fallback"

    if simulated_drop_c > 0:
        temp_c = round(temp_c - simulated_drop_c, 1)
        wind_kmh = round(max(wind_kmh, 14.0), 1)
        source = "simulated" if source != "open-meteo" else "open-meteo+simulated"

    feels_like_c = compute_feels_like_c(temp_c, wind_kmh)
    return {
        "pin_code": str(info["pin_code"]),
        "city": str(info["city"]),
        "temp_c": round(temp_c, 1),
        "wind_kmh": round(wind_kmh, 1),
        "feels_like_c": feels_like_c,
        "source": source,
        "is_cold_wave": feels_like_c <= COLD_WAVE_THRESHOLD_C,
    }


def classify_cold_severity(feels_like_c: float, threshold_c: float = COLD_WAVE_THRESHOLD_C) -> Tuple[str, str]:
    """Return (severity, short_label) for a given feels-like temperature."""
    if feels_like_c <= 2.5:
        return "critical", "Severe Cold Wave"
    if feels_like_c <= threshold_c:
        return "warning", "Cold Wave Alert"
    if feels_like_c <= 10.0:
        return "info", "Chilly Night"
    return "info", "Normal"
