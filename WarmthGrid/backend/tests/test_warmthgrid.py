"""Automated QA & stress tests for WarmthGrid backend (unit, race, API, weather, YAML)."""

from __future__ import annotations

import concurrent.futures
import json
import sys
from pathlib import Path
from unittest import mock

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from src.allocator import compute_allocation_plan  # noqa: E402
from src.db import ConflictError, LocalMemoryStore, set_store_for_tests  # noqa: E402
from src.handlers import api_handler, coldwave_monitor_handler  # noqa: E402
from src.pin_data import compute_feels_like_c, haversine_km, resolve_pin, validate_pin_code  # noqa: E402
from src.weather import fetch_weather_for_pin  # noqa: E402


def call_api(method: str, path: str, body: dict | str | None = None) -> tuple[int, dict, dict]:
    event = {
        "requestContext": {"http": {"method": method, "path": path}, "stage": "$default"},
        "body": body if isinstance(body, str) else (json.dumps(body) if body is not None else None),
    }
    resp = api_handler(event, None)
    return int(resp["statusCode"]), json.loads(resp["body"]), resp["headers"]


@pytest.fixture(autouse=True)
def fresh_store() -> LocalMemoryStore:
    store = LocalMemoryStore()
    set_store_for_tests(store)
    return store


def test_pin_validation_and_geo() -> None:
    assert validate_pin_code(" 110006 ") == "110006"
    known = resolve_pin("110006")
    assert known["known_pin"] is True
    assert "Delhi" in str(known["city"])

    fallback = resolve_pin("149999")
    assert fallback["known_pin"] is False
    assert fallback["pin_code"] == "149999"

    for bad in ("", "000000", "999999", "1100", "1100061", "11A006"):
        with pytest.raises(ValueError):
            validate_pin_code(bad)

    d_delhi_srinagar = haversine_km(28.6619, 77.2274, 34.0837, 74.7973)
    assert 600 < d_delhi_srinagar < 700
    assert haversine_km(28.66, 77.22, 28.66, 77.22) == 0.0
    assert compute_feels_like_c(4.0, 18.0) < 4.0


def test_allocator_prioritizes_coldest_critical_shelter_and_handles_partial_fill() -> None:
    shelters = [
        {
            "shelter_id": "WARM",
            "name": "Warm Shelter",
            "pin_code": "302001",
            "city": "Jaipur",
            "lat": 26.91,
            "lng": 75.79,
            "feels_like_c": 9.5,
            "urgency": "medium",
            "vulnerability_score": 0.4,
            "needs": {"blankets": 30},
            "fulfilled": {"blankets": 0},
            "version": 1,
            "active": True,
        },
        {
            "shelter_id": "COLD",
            "name": "Srinagar Transit",
            "pin_code": "190001",
            "city": "Srinagar",
            "lat": 34.08,
            "lng": 74.80,
            "feels_like_c": -2.0,
            "urgency": "critical",
            "vulnerability_score": 0.95,
            "needs": {"blankets": 40},
            "fulfilled": {"blankets": 0},
            "version": 1,
            "active": True,
        },
    ]
    donations = [
        {
            "donation_id": "D1",
            "donor_name": "Club",
            "collection_point": "Gate",
            "pin_code": "110024",
            "lat": 28.57,
            "lng": 77.24,
            "item_type": "blankets",
            "quantity_available": 25,
            "version": 1,
        }
    ]
    plan = compute_allocation_plan(shelters, donations, item_filter="blankets")
    assert len(plan["allocations"]) == 1
    assert plan["allocations"][0]["shelter_id"] == "COLD"
    assert plan["allocations"][0]["quantity"] == 25
    assert plan["summary"]["total_units_allocated"] == 25
    assert plan["summary"]["total_units_unmet"] == 45


def test_allocator_empty_inventory_and_full_coverage() -> None:
    shelters = [
        {
            "shelter_id": "S1",
            "name": "Camp",
            "pin_code": "110006",
            "lat": 28.66,
            "lng": 77.23,
            "feels_like_c": 2.0,
            "urgency": "critical",
            "needs": {"blankets": 20},
            "fulfilled": {"blankets": 0},
            "active": True,
        }
    ]
    empty_plan = compute_allocation_plan(shelters, [])
    assert empty_plan["allocations"] == []
    assert empty_plan["summary"]["total_units_unmet"] == 20
    assert empty_plan["summary"]["coverage_pct"] == 0.0

    shelters[0]["fulfilled"]["blankets"] = 20
    done_plan = compute_allocation_plan(shelters, [])
    assert done_plan["summary"]["total_units_needed"] == 0
    assert done_plan["summary"]["coverage_pct"] == 100.0


def test_ten_way_concurrent_claim_allows_only_one_winner(fresh_store: LocalMemoryStore) -> None:
    call_api("POST", "/demo/seed", {})
    don = fresh_store.get_donation("DON-110024-01")
    assert don is not None
    expected_ver = int(don["version"])
    start_qty = int(don["quantity_available"])

    def worker(idx: int) -> str:
        try:
            fresh_store.atomic_claim_donation("DON-110024-01", "SHL-110006-01", 10, f"Vol-{idx}", expected_ver)
            return "WIN"
        except ConflictError:
            return "CONFLICT"

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(worker, range(10)))

    assert results.count("WIN") == 1
    assert results.count("CONFLICT") == 9
    after = fresh_store.get_donation("DON-110024-01")
    assert after is not None
    assert after["quantity_available"] == start_qty - 10
    assert after["version"] == expected_ver + 1


def test_api_lifecycle_cors_and_edge_cases(fresh_store: LocalMemoryStore) -> None:
    code, body, headers = call_api("OPTIONS", "/dashboard")
    assert code == 200
    assert headers["Access-Control-Allow-Origin"] == "*"

    code, health, _ = call_api("GET", "/health")
    assert code == 200
    assert health["status"] == "ok"

    # Seed & dashboard
    code, dash, _ = call_api("POST", "/demo/seed", {})
    assert code == 200
    assert dash["summary"]["active_shelters"] == 6
    assert len(dash["donations"]) == 7

    # Invalid PIN & negative quantity & malformed JSON
    assert call_api("POST", "/shelters", {"name": "Bad PIN", "pin_code": "001122", "needs": {"blankets": 5}})[0] == 400
    assert call_api("POST", "/donations", {"donor_name": "Test", "pin_code": "110006", "item_type": "blankets", "quantity_total": -5})[0] == 400
    assert call_api("POST", "/shelters", "{not valid json")[0] == 400
    assert call_api("GET", "/nonexistent")[0] == 404

    # Mid-route shelter update + optimistic lock conflict
    code, upd, _ = call_api("PATCH", "/shelters/SHL-110006-01", {"needs": {"blankets": 100}, "expected_version": 1})
    assert code == 200
    assert upd["shelter"]["version"] == 2
    assert call_api("PATCH", "/shelters/SHL-110006-01", {"needs": {"blankets": 120}, "expected_version": 1})[0] == 409

    # Allocation dry-run does not mutate stock
    stock_before = sum(d["quantity_available"] for d in fresh_store.list_donations())
    code, preview, _ = call_api("POST", "/allocate", {"commit": False})
    assert code == 200
    assert preview["committed"] is False
    assert sum(d["quantity_available"] for d in fresh_store.list_donations()) == stock_before

    # Allocation commit mutates stock & emits SNS notification with zero self-conflicts
    code, committed, _ = call_api("POST", "/allocate", {"commit": True, "volunteer": "QA Bot"})
    assert code == 200
    assert committed["committed"] is True
    assert len(committed["committed_legs"]) > 0
    assert committed["conflicts"] == []
    assert sum(d["quantity_available"] for d in fresh_store.list_donations()) < stock_before
    assert len(fresh_store.sns_outbox) >= 1

    # Re-seed so there is active stock available, then verify race-condition simulator
    assert call_api("POST", "/demo/seed", {})[0] == 200
    code, race, _ = call_api("POST", "/claims/simulate-race", {"quantity": 3})
    assert code == 200
    assert race["winners"] == 1
    assert race["blocked"] == 1


def test_weather_api_timeout_fallback_and_eventbridge_handler(fresh_store: LocalMemoryStore) -> None:
    call_api("POST", "/demo/seed", {})

    with mock.patch("urllib.request.urlopen", side_effect=TimeoutError("simulated timeout")):
        reading = fetch_weather_for_pin("110006", timeout_sec=0.5, allow_live_network=True, simulated_drop_c=3.0)
        assert reading["source"] == "simulated"
        assert reading["is_cold_wave"] is True

    # EventBridge handler runs offline cleanly & publishes SNS cold-wave alerts
    eb_resp = coldwave_monitor_handler({"simulated_drop_c": 4.0, "allow_live_network": False}, None)
    assert eb_resp["statusCode"] == 200
    assert eb_resp["body"]["alerts_triggered"] >= 4
    assert len(fresh_store.sns_outbox) >= 4


def test_cloudformation_and_sam_yaml_valid() -> None:
    class CfnLoader(yaml.SafeLoader):
        pass

    def _generic_ctor(loader: yaml.Loader, tag_suffix: str, node: yaml.Node) -> object:
        if isinstance(node, yaml.ScalarNode):
            return loader.construct_scalar(node)
        if isinstance(node, yaml.SequenceNode):
            return loader.construct_sequence(node)
        return loader.construct_mapping(node)

    CfnLoader.add_multi_constructor("!", _generic_ctor)

    for rel in ("backend/cloudformation.yaml", "backend/template.yaml", "amplify.yml"):
        raw = (ROOT / rel).read_text(encoding="utf-8")
        doc = yaml.load(raw, Loader=CfnLoader)
        assert isinstance(doc, dict) and len(doc) > 0
