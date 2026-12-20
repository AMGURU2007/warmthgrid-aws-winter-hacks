"""Indian winter-belt PIN code directory and geo utilities for WarmthGrid."""

from __future__ import annotations

import math
import re
from typing import Dict, Optional, Tuple

PIN_RE = re.compile(r"^[1-8][0-9]{5}$")

# Curated real North/Central India coordinates (approx centroid per PIN code)
# Used for instant offline-safe distance math + Open-Meteo lookup + SVG map plotting.
PIN_DIRECTORY: Dict[str, Dict[str, object]] = {
    "110006": {"city": "Delhi (Old Delhi)", "state": "Delhi", "lat": 28.6619, "lng": 77.2274, "base_temp_c": 5.2},
    "110013": {"city": "Delhi (Sarai Kale Khan)", "state": "Delhi", "lat": 28.5892, "lng": 77.2569, "base_temp_c": 5.8},
    "110024": {"city": "Delhi (Lajpat Nagar)", "state": "Delhi", "lat": 28.5677, "lng": 77.2433, "base_temp_c": 6.4},
    "110085": {"city": "Delhi (Rohini)", "state": "Delhi", "lat": 28.7041, "lng": 77.1025, "base_temp_c": 4.9},
    "122001": {"city": "Gurugram", "state": "Haryana", "lat": 28.4595, "lng": 77.0266, "base_temp_c": 6.1},
    "201301": {"city": "Noida", "state": "Uttar Pradesh", "lat": 28.5706, "lng": 77.3272, "base_temp_c": 6.0},
    "226001": {"city": "Lucknow (Hazratganj)", "state": "Uttar Pradesh", "lat": 26.8467, "lng": 80.9462, "base_temp_c": 7.2},
    "226010": {"city": "Lucknow (Gomti Nagar)", "state": "Uttar Pradesh", "lat": 26.8542, "lng": 81.0052, "base_temp_c": 7.5},
    "208001": {"city": "Kanpur", "state": "Uttar Pradesh", "lat": 26.4499, "lng": 80.3319, "base_temp_c": 6.8},
    "302001": {"city": "Jaipur (Civil Lines)", "state": "Rajasthan", "lat": 26.9124, "lng": 75.7873, "base_temp_c": 7.9},
    "302015": {"city": "Jaipur (Malviya Nagar)", "state": "Rajasthan", "lat": 26.8549, "lng": 75.8243, "base_temp_c": 8.1},
    "160017": {"city": "Chandigarh", "state": "Chandigarh", "lat": 30.7398, "lng": 76.7827, "base_temp_c": 4.4},
    "143001": {"city": "Amritsar", "state": "Punjab", "lat": 31.6340, "lng": 74.8723, "base_temp_c": 3.5},
    "141001": {"city": "Ludhiana", "state": "Punjab", "lat": 30.9010, "lng": 75.8573, "base_temp_c": 4.1},
    "248001": {"city": "Dehradun", "state": "Uttarakhand", "lat": 30.3165, "lng": 78.0322, "base_temp_c": 4.2},
    "190001": {"city": "Srinagar", "state": "Jammu & Kashmir", "lat": 34.0837, "lng": 74.7973, "base_temp_c": 0.4},
    "171001": {"city": "Shimla", "state": "Himachal Pradesh", "lat": 31.1048, "lng": 77.1734, "base_temp_c": 1.8},
    "800001": {"city": "Patna", "state": "Bihar", "lat": 25.5941, "lng": 85.1376, "base_temp_c": 8.6},
    "462001": {"city": "Bhopal", "state": "Madhya Pradesh", "lat": 23.2599, "lng": 77.4126, "base_temp_c": 9.5},
    "452001": {"city": "Indore", "state": "Madhya Pradesh", "lat": 22.7196, "lng": 75.8577, "base_temp_c": 10.4},
}

# Region prefix fallbacks for any valid 6-digit Indian PIN code outside the curated table
PREFIX_FALLBACK: Dict[str, Tuple[str, float, float, float]] = {
    "11": ("Delhi NCR", 28.6139, 77.2090, 5.8),
    "12": ("Haryana", 28.4595, 77.0266, 6.2),
    "13": ("Haryana North", 29.9695, 76.8783, 5.4),
    "14": ("Punjab", 30.9010, 75.8573, 4.3),
    "15": ("Punjab West", 30.2110, 74.9455, 4.5),
    "16": ("Chandigarh", 30.7333, 76.7794, 4.4),
    "17": ("Himachal Pradesh", 31.1048, 77.1734, 2.2),
    "18": ("Jammu", 32.7266, 74.8570, 5.0),
    "19": ("Kashmir", 34.0837, 74.7973, 0.8),
    "20": ("West UP / NCR", 28.5355, 77.3910, 6.2),
    "21": ("Prayagraj Region", 25.4358, 81.8463, 7.6),
    "22": ("Awadh / Lucknow", 26.8467, 80.9462, 7.2),
    "24": ("Uttarakhand / Bareilly", 29.9457, 78.1642, 5.2),
    "30": ("Rajasthan East", 26.9124, 75.7873, 8.0),
    "31": ("Rajasthan South", 24.5854, 73.7125, 9.4),
    "32": ("Rajasthan SE", 25.2138, 75.8648, 8.8),
    "45": ("Madhya Pradesh West", 22.7196, 75.8577, 10.2),
    "46": ("Madhya Pradesh Central", 23.2599, 77.4126, 9.6),
    "80": ("Bihar / Patna", 25.5941, 85.1376, 8.6),
}


def validate_pin_code(pin_code: str) -> str:
    """Validate and normalize a 6-digit Indian PIN code."""
    cleaned = str(pin_code or "").strip()
    if not PIN_RE.match(cleaned):
        raise ValueError(
            f"Invalid Indian PIN code '{cleaned}'. Must be 6 digits starting with 1-8."
        )
    return cleaned


def resolve_pin(pin_code: str) -> Dict[str, object]:
    """Return city, coordinates, and baseline winter temp for any valid Indian PIN."""
    pin = validate_pin_code(pin_code)
    if pin in PIN_DIRECTORY:
        entry = PIN_DIRECTORY[pin]
        return {
            "pin_code": pin,
            "city": str(entry["city"]),
            "state": str(entry["state"]),
            "lat": float(entry["lat"]),
            "lng": float(entry["lng"]),
            "base_temp_c": float(entry["base_temp_c"]),
            "known_pin": True,
        }
    prefix = pin[:2]
    if prefix in PREFIX_FALLBACK:
        city, lat, lng, temp = PREFIX_FALLBACK[prefix]
        return {
            "pin_code": pin,
            "city": f"{city} ({pin})",
            "state": city,
            "lat": lat,
            "lng": lng,
            "base_temp_c": temp,
            "known_pin": False,
        }
    return {
        "pin_code": pin,
        "city": f"Zone {pin[:2]} ({pin})",
        "state": "India",
        "lat": 26.85,
        "lng": 78.50,
        "base_temp_c": 11.0,
        "known_pin": False,
    }


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two lat/lng points in kilometers."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(r * c, 1)


def compute_feels_like_c(temp_c: float, wind_kmh: float) -> float:
    """Approximate winter wind-chill / apparent temp in Celsius."""
    if temp_c <= 15.0 and wind_kmh >= 4.8:
        w = wind_kmh ** 0.16
        wc = 13.12 + 0.6215 * temp_c - 11.37 * w + 0.3965 * temp_c * w
        return round(min(temp_c, wc), 1)
    return round(temp_c - max(0.0, wind_kmh - 8.0) * 0.08, 1)
