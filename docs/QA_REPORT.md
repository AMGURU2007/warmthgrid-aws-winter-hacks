# WarmthGrid — QA & Stress-Test Report

Run date: **Dec 20, 2026** (pre-deploy local verification against exact AWS Lambda handlers)
Environment: Windows · Python `3.13.12` · `pytest 9.2.0` · Chrome headless

---

## 1. Automated Backend Suite (`pytest backend/tests/test_warmthgrid.py -v`)

All **7 / 7 tests passed in 0.45s**:

| Test | What It Checked | Result |
|---|---|---|
| `test_pin_validation_and_geo` | Valid 6-digit Indian PINs, unknown-prefix fallback (`149999`), rejected malformed/out-of-range PINs (`""`, `000000`, `999999`, `1100`, `1100061`, `11A006`), haversine distances (Delhi↔Srinagar between 600–700 km), wind-chill drop math | PASS |
| `test_allocator_prioritizes_coldest_critical_shelter_and_handles_partial_fill` | Under scarce stock (25 blankets vs 70 total needed), allocator routes all 25 to critical Srinagar (`-2.0°C`) ahead of medium Jaipur (`9.5°C`) and reports exact `45` unmet units | PASS |
| `test_allocator_empty_inventory_and_full_coverage` | Empty donor inventory returns `0` allocations and `0.0%` coverage without crashing; already-fulfilled shelter returns `100.0%` and `0` open demand | PASS |
| `test_ten_way_concurrent_claim_allows_only_one_winner` | **10 concurrent worker threads** race to claim 10 blankets against the same `expected_version`. Strictly **1 succeeded** (`v1 → v2`), **9 threw `ConflictError` (`409`)**, final stock decremented exactly once | PASS |
| `test_api_lifecycle_cors_and_edge_cases` | `OPTIONS` CORS preflight, `/health`, `/demo/seed` (6 shelters, 7 bundles), `400` on invalid PIN / negative qty / bad JSON, `404` on unknown route, mid-route `PATCH` + stale version `409`, dry-run vs commit `/allocate`, SNS outbox emit, `/claims/simulate-race` | PASS |
| `test_weather_api_timeout_fallback_and_eventbridge_handler` | Simulated `TimeoutError` from Open-Meteo cleanly falls back to baseline regional temp without failing; EventBridge `coldwave_monitor_handler` updates shelters, writes alerts, and publishes to SNS | PASS |
| `test_cloudformation_and_sam_yaml_valid` | Parses `backend/cloudformation.yaml`, `backend/template.yaml`, and `amplify.yml` cleanly with CloudFormation intrinsic tag support | PASS |

Packaging check:
- `python deploy_aws.py --package-only` → `dist/warmthgrid-lambda.zip` (`18,098 bytes`, sha `e3e1301fb830`).

---

## 2. Live HTTP End-to-End Smoke Test

Executed against `backend/local_server.py` (which invokes `api_handler` verbatim):

- `GET /health` → `200 OK` (`mode=local-memory`, `region=ap-south-1`)
- `POST /demo/seed` → `200 OK` (`6` shelters, `554` available donor units)
- `POST /allocate {"commit": false}` → `200 OK` (`21` scored route legs, `84.8%` demand coverage)
- `POST /claims/simulate-race {"quantity": 5}` → `200 OK` (`winners=1`, `blocked=1`)
- `POST /weather/check {"simulated_drop_c": 3.0, "allow_live_network": false}` → `200 OK` (`6` checked, `6` alerts triggered)
- Static assets (`/`, `/tokens.css`, `/styles.css`, `/config.js`, `/app.js`, `/docs/architecture.svg`) → all `200 OK`.

---

## 3. UI & Viewport Verification (Issues Found & Fixed)

Rendered via headless Chrome against the running local server with demo data seeded:

| Issue Found | Fix Applied | Verified |
|---|---|---|
| **Map label overlap on Delhi shelters:** `110006` (Old Delhi) and `110013` (Sarai Kale Khan) plotted close together, overlapping their text labels. | Clustered co-located city labels in `frontend/app.js` into a single crisp pill (`Delhi (2) -1.5°C`) displaying shelter count and coldest feels-like temperature. | Verified on `desktop_1440x900.png` & `mobile_500x844.png` — clean spacing. |
| **Narrow-screen flex/grid overflow guards:** Added defensive `min-width: 0; max-width: 100%` on grid/flex children, wrapped `.topbar-actions` & `.controls-row`, tightened mobile padding and tab button sizing. | Updated `frontend/styles.css` (`@media (max-width: 560px)`). | Verified on `mobile_500x844.png` — zero horizontal overflow, clean 2×2 KPI layout. *(Note: headless Chrome on Windows enforces a 500px minimum window width when invoked with `--window-size=390,844`.)* |
| **Test script proxy hiccup:** Local `urllib` check initially hit the shell's proxy env var returning HTTP 400 on `127.0.0.1`. | Switched the QA smoke harness to `ProxyHandler({})` for loopback requests. App code unaffected. | Verified clean `200 OK` on all routes. |

Note: After deploying to AWS, re-run a quick live check against the deployed API Gateway URL and Amplify URL (`curl` or browser) before recording the 2:30 demo video.
