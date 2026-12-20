# WarmthGrid — Master To-Do List

Hackathon: **WeMakeDevs AWS Winter Hacks** (Dec 17–20, 2026 · closes midnight IST, Sun Dec 20)
Project: **WarmthGrid** — Real-Time Winter Blanket & Shelter Relief Coordinator

## Step 0: Rules Verification & Setup
- [x] Fetch and verify `https://www.wemakedevs.org/aws/winter?utm_source=Scoutit16`
- [x] Fetch and verify `https://www.wemakedevs.org/aws/winter/rules`
- [x] Verify `https://www.wemakedevs.org/aws/winter/submit` reachability (sign-in gate confirmed)
- [x] Check local toolchain (`git 2.53`, `Python 3.13`, `Node 24`, Edge/Chrome for PDF & viewport QA)
- [x] Record compliance requirements in `docs/COMPLIANCE_CHECKLIST.md`
- [x] Use built-in `slides` and `design-system` skills; export PDF via headless Edge print-to-PDF and enforce zero-AI-cliché prose check (`0 hits`)
- [x] Create this `TODO.md`

## Phase 1: R&D & Architecture Lock
- [x] Cross-check WarmthGrid against official brief and "Blanket Run" hard-part note (race-free stock claims + mid-route updates)
- [x] Lock 6-service AWS serverless stack: Amplify, API Gateway (HTTP API v2), Lambda (Python 3.12), DynamoDB (3 tables + conditional writes), EventBridge (schedule), SNS (dispatch alerts) + CloudWatch Logs
- [x] Write full architecture spec and Mermaid + standalone SVG diagram (`docs/ARCHITECTURE.md`, `docs/architecture.svg`)
- [x] Design shared 3-layer semantic CSS token system (`frontend/tokens.css`)

## Phase 2: Full-Stack & AWS Implementation
- [x] Initialize fresh Git repository in `g:\Aws` with commits dated today (`2026-12-20`)
- [x] Build backend Python Lambda code (`backend/src/`):
  - [x] PIN-code geocoding & validation (`pin_data.py`), DynamoDB + SNS adapter & local atomic replica (`db.py`), Open-Meteo client with timeout fallback (`weather.py`)
  - [x] Priority allocation solver (`allocator.py`): temp drop + urgency + deficit ratio + haversine distance, partial fills
  - [x] Lambda handlers (`handlers.py`): health, dashboard, shelters CRUD/PATCH, donations CRUD, allocate, atomic claims, race simulator, cold-wave check, alerts, 1-click demo seed
- [x] Create AWS CloudFormation (`backend/cloudformation.yaml`), SAM (`backend/template.yaml`), and `amplify.yml`
- [x] Create single-command deploy scripts (`deploy.ps1`, `deploy.sh`, `deploy_aws.py`) — zip verified (`18,098 bytes`)
- [x] Build responsive single-page frontend (`frontend/`) with Light/Dark mode, zero login wall, 1-click **Load Demo Data**, corridor SVG map, allocation solver UI, and race-guard proof card
- [ ] **USER ACTION:** Supply AWS credentials via `.\deploy.ps1 -Region ap-south-1 -Seed` to deploy live backend & connect AWS Amplify

## Phase 3: Automated QA & Stress Testing
- [x] Write and run `pytest` suite (`backend/tests/test_warmthgrid.py`) — **7 / 7 passed in 0.45s**
- [x] Verify edge cases: empty inventory, 10-way concurrent claim (`1` winner, `9` HTTP `409`), invalid PINs, negative qty, bad JSON, mid-route stale `PATCH`, Open-Meteo timeout fallback, YAML parsing
- [x] Run live HTTP smoke test + desktop (`1440×900`) and mobile (`500×844`) visual checks; fixed Delhi map label overlap and responsive grid constraints
- [x] Log all QA test results and fixes in `docs/QA_REPORT.md`

## Phase 4: Humanized Submission Deliverables
- [x] Write `README.md` (problem, architecture diagram, AWS breakdown, setup, honest AI tools disclosure)
- [x] Build `presentation.html` (8 interactive slides, light/dark toggle, keyboard nav, Chart.js charts, design-system tokens)
- [x] Generate `submission_documentation.pdf` (3 clean print-styled pages with embedded SVG diagram & QA summary)
- [x] Write tight 2:30 `DEMO_SCRIPT.md` with exact timestamps and AWS Console tab list
- [x] Run automated AI-cliché audit across all prose files (`0 hits`)

## Phase 5: Final Compliance Audit & Submission Handoff
- [x] Re-verify all deliverables against `docs/COMPLIANCE_CHECKLIST.md`
- [x] Confirm Git commit dates are strictly inside Dec 17–20, 2026
- [ ] **USER ACTION:** Push to a brand-new public GitHub repository (share URL/auth if you want me to push)
- [ ] **USER ACTION:** Record & upload the 2:30 YouTube demo video (Public or Unlisted, verify in Incognito)
- [ ] **USER ACTION:** Verify SheerID student status on AWS Builder Center and submit at `https://www.wemakedevs.org/aws/winter/submit` before midnight IST
