# WarmthGrid — System Architecture

WarmthGrid coordinates winter relief inventory (blankets, thermal jackets, room heaters, sleeping mats) between donors/collection points and night shelters across North India. It fixes two concrete coordination failures that happen during sudden December–January cold waves:

1. **Wrong-shelter dispatching:** volunteers send bundles to whoever messages first on WhatsApp rather than the shelter facing the sharpest temperature drop, highest vulnerability, or lowest coverage ratio.
2. **Double-claiming & stale stock:** two volunteers claim the same donated bundle or fill the same shelter request at the same time, leaving one shelter short on a 3°C night.

---

## 1. High-Level Serverless Architecture

```mermaid
flowchart LR
    User["Volunteer / Donor / Judge\n(Desktop or Mobile)"] -->|HTTPS| Amplify["AWS Amplify Hosting\n(Static SPA, Zero Auth Wall)"]
    Amplify -->|REST / JSON| APIGW["Amazon API Gateway\n(HTTP API v2 + CORS)"]

    APIGW -->|/shelters, /donations,\n/allocate, /demo/seed,\n/alerts, /weather/check| LambdaAPI["AWS Lambda (Python 3.12)\nwarmthgrid-api"]
    EB["Amazon EventBridge\nRule: rate(30 minutes)"] -->|Scheduled Trigger| LambdaWatch["AWS Lambda (Python 3.12)\nwarmthgrid-coldwave-monitor"]

    LambdaAPI -->|Read + Conditional\nUpdateItem| DDBShelters[("DynamoDB\nWarmthGridShelters")]
    LambdaAPI -->|Read + Conditional\nClaim/Decrement| DDBDonations[("DynamoDB\nWarmthGridDonations")]
    LambdaAPI -->|Query / Put Alert| DDBAlerts[("DynamoDB\nWarmthGridAlerts")]

    LambdaWatch -->|Scan Active PINs| DDBShelters
    LambdaWatch -->|HTTPS GET\n(fallback on timeout)| OpenMeteo["Open-Meteo API\nLive 2m Temp & Wind"]
    LambdaWatch -->|Write Cold-Wave Alert| DDBAlerts
    LambdaWatch -->|Publish Alert| SNS["Amazon SNS Topic\nwarmthgrid-dispatch-alerts"]
    LambdaAPI -->|Publish Dispatch\nNotification| SNS

    LambdaAPI --> CW["Amazon CloudWatch Logs\nStructured JSON Events"]
    LambdaWatch --> CW
    SNS -->|Email / JSON Sub| Ops["Volunteer Coordinator"]
```

---

## 2. AWS Services Used (6 Core Services + CloudWatch)

| Service | Resource Name | Role | Free Tier Profile |
|---|---|---|---|
| **AWS Amplify** | `warmthgrid-web` | Hosts the responsive static SPA (`frontend/`) with HTTPS and automatic builds from `amplify.yml`. | Free Tier build mins + 15 GB served/mo |
| **Amazon API Gateway** | `warmthgrid-http-api` | HTTP API v2 routing REST endpoints to Lambda with strict CORS headers and low latency. | 1M requests/month Free Tier (12 mo) |
| **AWS Lambda** | `warmthgrid-api`, `warmthgrid-coldwave-monitor` | Python 3.12 handlers running the priority allocation engine, Open-Meteo cold-wave check, atomic claim workflow, and demo seeder. | 1M requests + 400k GB-sec/mo Always Free |
| **Amazon DynamoDB** | `WarmthGridShelters`, `WarmthGridDonations`, `WarmthGridAlerts` | On-demand (`PAY_PER_REQUEST`) NoSQL tables with atomic `ConditionExpression` guards for concurrent claims. | 25 GB storage + 25 WCU/RCU Always Free equivalent |
| **Amazon EventBridge** | `warmthgrid-coldwave-schedule` | Scheduled rule (`rate(30 minutes)`) triggering cold-wave evaluation across all registered shelter PIN codes. | Scheduled rules free within standard limits |
| **Amazon SNS** | `warmthgrid-dispatch-alerts` | Publishes dispatch confirmations and cold-wave threshold warnings (e.g., feels-like ≤ 6°C). | 1M publishes + 1,000 email notifications/mo Always Free |
| **Amazon CloudWatch** | `/aws/lambda/warmthgrid-*` | Captures structured JSON audit logs for allocations, rejected double-claims, and weather checks. | 5 GB log ingestion/storage Always Free |

---

## 3. DynamoDB Schema & Concurrency Safety

### `WarmthGridShelters`
- **PK:** `shelter_id` (String, e.g., `SHL-110006-01`)
- **Attributes:** `name`, `city`, `pin_code`, `lat`, `lng`, `capacity`, `current_temp_c`, `feels_like_c`, `urgency` (`critical` | `high` | `medium`), `vulnerability_score` (0.0–1.0), `needs` (map: `blankets`, `jackets`, `heaters`, `mats`), `fulfilled` (map), `version` (Number, optimistic lock counter), `updated_at`, `weather_source` (`open-meteo` | `simulated` | `fallback`), `active` (Bool)

### `WarmthGridDonations`
- **PK:** `donation_id` (String, e.g., `DON-110024-01`)
- **Attributes:** `donor_name`, `collection_point`, `city`, `pin_code`, `lat`, `lng`, `item_type` (`blankets` | `jackets` | `heaters` | `mats`), `quantity_total`, `quantity_available`, `status` (`available` | `partial` | `claimed`), `version` (Number), `claims` (list of `{claim_id, shelter_id, qty, volunteer, claimed_at}`), `created_at`, `updated_at`

### `WarmthGridAlerts`
- **PK:** `alert_id` (String, e.g., `ALT-20261220T0900-110006`)
- **Attributes:** `alert_type` (`cold_wave` | `dispatch` | `race_blocked`), `severity` (`critical` | `warning` | `info`), `pin_code`, `shelter_id`, `temp_c`, `feels_like_c`, `message`, `sns_message_id`, `created_at`

### Atomic Double-Claim Guard (Why Concurrent Volunteers Can't Over-Commit Stock)
When a volunteer or the allocator claims `qty` units from a donation bundle, the write executes a DynamoDB conditional update:

```python
ConditionExpression = "quantity_available >= :qty AND #ver = :expected_ver"
UpdateExpression = (
    "SET quantity_available = quantity_available - :qty, "
    "#ver = #ver + :one, "
    "updated_at = :now, "
    "#st = :next_status"
)
```

- If two volunteers click **Claim** on the last 10 blankets simultaneously, **exactly one** write succeeds (`200 OK`).
- The second write fails atomically with `ConditionalCheckFailedException`, returns `409 Conflict` with the latest available stock count, logs a `race_blocked` event to CloudWatch & `WarmthGridAlerts`, and prompts the UI to refresh — **zero overselling, zero phantom bundles.**

---

## 4. Core Allocation Algorithm (`backend/src/allocator.py`)

This is pure, deterministic Python (zero external optimization binaries, fast cold starts under ~10 ms).

For every open `(shelter, item_type)` deficit paired with compatible `donation` bundles having `quantity_available > 0`, we compute a **Priority Dispatch Score** in `[0, 100]`:

$$\text{score} = 100 \times \bigl(0.35\,C + 0.25\,U + 0.25\,D + 0.15\,P\bigr)$$

Where:
- **Cold Severity ($C$):** $\text{clamp}\!\left(\frac{T_{\text{threshold}} - T_{\text{feels\_like}}}{12}, 0, 1\right)$ with $T_{\text{threshold}} = 10^\circ\text{C}$ (full 1.0 when feels-like drops to $\le -2^\circ\text{C}$; sharp jump below 6°C).
- **Urgency & Vulnerability ($U$):** base tier (`critical` = 1.0, `high` = 0.72, `medium` = 0.42) blended with shelter vulnerability (elderly/medical/infant proportion).
- **Unmet Deficit Ratio ($D$):** $\text{clamp}\!\left(\frac{\text{need} - \text{fulfilled}}{\max(\text{need}, 1)}, 0, 1\right)$ so an empty shelter with 0% coverage beats one already 80% covered.
- **Proximity Score ($P$):** $\frac{1}{1 + d_{\text{km}} / 18}$ computed via the haversine formula from donation PIN-code coordinates to shelter PIN-code coordinates.

**Execution Strategy:**
1. Sort candidate shelter deficits by base need severity `(0.45*C + 0.30*U + 0.25*D)` descending so the coldest, emptiest critical shelter always gets first pick of stock.
2. For each deficit, rank matching available donations by combined score (favoring nearby stock, breaking ties by smallest leftover fragmentation so we don't strand 1-blanket shards unless needed).
3. Perform greedy partial-fill matching with running remaining quantities, producing an explainable **Dispatch Plan** listing exact score breakdowns, km distance, units moved, and unmet gap.
4. When `commit=True`, execute each allocation leg against DynamoDB using the atomic conditional guard — if a leg hits a concurrent change, the handler records it cleanly as skipped/conflicted instead of corrupting totals.

---

## 5. API Surface (API Gateway HTTP API v2)

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Service status, AWS table names, mode (`aws` / `local-memory`), region |
| `GET` | `/dashboard` | Single-shot payload: shelters, donations, alerts, weather threshold, summary KPIs |
| `GET` | `/shelters` | List active shelters sorted by urgency & cold severity |
| `POST` | `/shelters` | Register or update a shelter need (validates 6-digit Indian PIN code) |
| `PATCH` | `/shelters/{id}` | Mid-route shelter update (e.g., sudden temp drop or revised blanket count) |
| `GET` | `/donations` | List donor bundles with remaining stock & claim history |
| `POST` | `/donations` | Log a new donated bundle (blankets, jackets, heaters, mats) |
| `POST` | `/allocate` | Run priority solver (`commit=false` preview or `commit=true` atomic commit + SNS) |
| `POST` | `/claims` | Direct volunteer atomic claim on a specific donation → shelter pair |
| `POST` | `/claims/simulate-race` | Fires two concurrent claims against the same bundle to prove `409 Conflict` lock protection |
| `POST` | `/weather/check` | Live Open-Meteo check (or simulated cold-wave drop) + DynamoDB alert + SNS publish |
| `GET` | `/alerts` | Recent cold-wave, dispatch, and race-guard alerts |
| `POST` | `/demo/seed` | 1-click idempotent loader with 6 realistic North India winter shelters & 7 donor bundles |

---

## 6. Frontend Design System (Zero-AI-Cliché Aesthetic)

- **Visual direction:** Practical civic dispatch desk — crisp warm-paper light mode (`#F7F5F0` surface, `#1B2430` ink) and calm night-watch dark mode (`#11161D` surface, `#EDEBE6` ink).
- **Accent palette:** Signal terracotta-amber (`#C85524` / `#E0713E`) for warmth & active dispatch, steel-frost blue (`#2B6CB0` / `#5A9CE6`) for cold-wave readings, pine green (`#1F7A5A`) for fulfilled stock, crimson (`#B83232`) for critical cold alerts. No neon purple gradients, no glassmorphism bloat.
- **Typography:** Clean geometric humanist sans (`Instrument Sans` / system UI stack) + crisp monospace (`JetBrains Mono` / `ui-monospace`) for temperatures, PIN codes, coordinates, and DynamoDB versions.
- **Layout:** Sticky compact top bar (brand + mode badge + theme toggle + **Load Demo Data** + **Cold-Wave Check**), 4-stat KPI strip, split workspace with interactive North-India SVG corridor map + Priority Allocation Drawer, tabbed Shelter Needs / Donor Bundles / Live Alert Feed tables, and an inline Atomic Lock Inspector showing exact version increments and `409 Conflict` proofs.

---

## 7. Security & Privacy Notes

- No hardcoded AWS keys anywhere in the repository; deploy scripts read from environment variables or prompt locally in memory only.
- Public demo uses synthetic shelter names and civic landmarks (e.g., Kashmiri Gate Night Shelter, Sarai Kale Khan Relief Camp) — zero real personal PII.
- Strict CORS allowlist configurable via SAM parameter (`AllowedOrigin`, default `*` for hackathon judging preview, lockable to the Amplify domain).
- Open-Meteo requests enforce a tight 4-second timeout with graceful fallback so external weather hiccups never break dispatch.
