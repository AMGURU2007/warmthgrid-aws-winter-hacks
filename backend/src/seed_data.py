"""Curated demo seed dataset for WarmthGrid (zero PII, realistic North India winter belt)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List

from .pin_data import resolve_pin


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_demo_shelters() -> List[Dict[str, object]]:
    now = utc_now_iso()
    raw = [
        {
            "shelter_id": "SHL-110006-01",
            "name": "Kashmiri Gate Night Shelter",
            "pin_code": "110006",
            "capacity": 140,
            "current_temp_c": 4.2,
            "feels_like_c": 2.1,
            "urgency": "critical",
            "vulnerability_score": 0.92,
            "needs": {"blankets": 85, "jackets": 45, "heaters": 6, "mats": 50},
            "fulfilled": {"blankets": 15, "jackets": 10, "heaters": 1, "mats": 10},
            "weather_source": "seed",
        },
        {
            "shelter_id": "SHL-190001-01",
            "name": "Lal Chowk Winter Transit Home",
            "pin_code": "190001",
            "capacity": 95,
            "current_temp_c": 0.4,
            "feels_like_c": -2.0,
            "urgency": "critical",
            "vulnerability_score": 0.95,
            "needs": {"blankets": 60, "jackets": 40, "heaters": 8, "mats": 30},
            "fulfilled": {"blankets": 10, "jackets": 5, "heaters": 2, "mats": 5},
            "weather_source": "seed",
        },
        {
            "shelter_id": "SHL-143001-01",
            "name": "Hall Bazaar Rain Basera",
            "pin_code": "143001",
            "capacity": 110,
            "current_temp_c": 3.5,
            "feels_like_c": 1.6,
            "urgency": "high",
            "vulnerability_score": 0.80,
            "needs": {"blankets": 70, "jackets": 35, "heaters": 5, "mats": 40},
            "fulfilled": {"blankets": 20, "jackets": 12, "heaters": 1, "mats": 15},
            "weather_source": "seed",
        },
        {
            "shelter_id": "SHL-110013-02",
            "name": "Sarai Kale Khan Relief Camp",
            "pin_code": "110013",
            "capacity": 160,
            "current_temp_c": 5.6,
            "feels_like_c": 3.8,
            "urgency": "high",
            "vulnerability_score": 0.78,
            "needs": {"blankets": 90, "jackets": 50, "heaters": 4, "mats": 60},
            "fulfilled": {"blankets": 25, "jackets": 15, "heaters": 1, "mats": 20},
            "weather_source": "seed",
        },
        {
            "shelter_id": "SHL-226001-01",
            "name": "Charbagh Station Shelter",
            "pin_code": "226001",
            "capacity": 120,
            "current_temp_c": 7.2,
            "feels_like_c": 5.9,
            "urgency": "medium",
            "vulnerability_score": 0.64,
            "needs": {"blankets": 55, "jackets": 30, "heaters": 3, "mats": 35},
            "fulfilled": {"blankets": 15, "jackets": 10, "heaters": 1, "mats": 10},
            "weather_source": "seed",
        },
        {
            "shelter_id": "SHL-302001-01",
            "name": "Sindhi Camp Night Shelter",
            "pin_code": "302001",
            "capacity": 85,
            "current_temp_c": 8.4,
            "feels_like_c": 7.1,
            "urgency": "medium",
            "vulnerability_score": 0.55,
            "needs": {"blankets": 40, "jackets": 25, "heaters": 2, "mats": 25},
            "fulfilled": {"blankets": 18, "jackets": 8, "heaters": 1, "mats": 10},
            "weather_source": "seed",
        },
    ]

    result: List[Dict[str, object]] = []
    for row in raw:
        geo = resolve_pin(str(row["pin_code"]))
        result.append({
            **row,
            "city": geo["city"],
            "lat": geo["lat"],
            "lng": geo["lng"],
            "version": 1,
            "active": True,
            "updated_at": now,
        })
    return result


def build_demo_donations() -> List[Dict[str, object]]:
    now = utc_now_iso()
    raw = [
        {
            "donation_id": "DON-110024-01",
            "donor_name": "Lajpat Nagar RWAs",
            "collection_point": "Central Market Community Hall",
            "pin_code": "110024",
            "item_type": "blankets",
            "quantity_total": 120,
            "quantity_available": 120,
        },
        {
            "donation_id": "DON-201301-01",
            "donor_name": "Noida Sec-18 Tech Club",
            "collection_point": "Sector 18 Metro Dropoff",
            "pin_code": "201301",
            "item_type": "blankets",
            "quantity_total": 75,
            "quantity_available": 75,
        },
        {
            "donation_id": "DON-141001-01",
            "donor_name": "Ludhiana Woollen Mill Co-op",
            "collection_point": "Industrial Area Gate 4",
            "pin_code": "141001",
            "item_type": "blankets",
            "quantity_total": 90,
            "quantity_available": 90,
        },
        {
            "donation_id": "DON-110085-01",
            "donor_name": "Rohini Campus Drive",
            "collection_point": "DTU Main Gate Collection Desk",
            "pin_code": "110085",
            "item_type": "jackets",
            "quantity_total": 85,
            "quantity_available": 85,
        },
        {
            "donation_id": "DON-160017-01",
            "donor_name": "Chandigarh Youth Circle",
            "collection_point": "Sector 17 Plaza Van",
            "pin_code": "160017",
            "item_type": "jackets",
            "quantity_total": 60,
            "quantity_available": 60,
        },
        {
            "donation_id": "DON-122001-01",
            "donor_name": "Gurugram Winter Aid",
            "collection_point": "Cyber Hub Dropoff Tent",
            "pin_code": "122001",
            "item_type": "heaters",
            "quantity_total": 14,
            "quantity_available": 14,
        },
        {
            "donation_id": "DON-226010-01",
            "donor_name": "Gomti Nagar Volunteers",
            "collection_point": "Patrakarpuram Store",
            "pin_code": "226010",
            "item_type": "mats",
            "quantity_total": 110,
            "quantity_available": 110,
        },
    ]

    result: List[Dict[str, object]] = []
    for row in raw:
        geo = resolve_pin(str(row["pin_code"]))
        result.append({
            **row,
            "city": geo["city"],
            "lat": geo["lat"],
            "lng": geo["lng"],
            "status": "available",
            "version": 1,
            "claims": [],
            "created_at": now,
            "updated_at": now,
        })
    return result


def build_demo_alerts() -> List[Dict[str, object]]:
    now = utc_now_iso()
    return [
        {
            "alert_id": "ALT-SEED-190001",
            "alert_type": "cold_wave",
            "severity": "critical",
            "pin_code": "190001",
            "shelter_id": "SHL-190001-01",
            "temp_c": 0.4,
            "feels_like_c": -2.0,
            "message": "Severe cold wave at Lal Chowk Winter Transit Home (feels like -2.0°C). 50 blankets still needed.",
            "sns_message_id": "demo-seed-local",
            "created_at": now,
        },
        {
            "alert_id": "ALT-SEED-110006",
            "alert_type": "cold_wave",
            "severity": "critical",
            "pin_code": "110006",
            "shelter_id": "SHL-110006-01",
            "temp_c": 4.2,
            "feels_like_c": 2.1,
            "message": "Cold wave alert at Kashmiri Gate Night Shelter (feels like 2.1°C). 70 blankets deficit open.",
            "sns_message_id": "demo-seed-local",
            "created_at": now,
        },
    ]
