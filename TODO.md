# WarmthGrid — Master To-Do List

Hackathon: **WeMakeDevs AWS Winter Hacks** (Dec 17–20, 2026 · closes midnight IST, Sun Dec 20)
Project: **WarmthGrid** — Real-Time Winter Blanket & Shelter Relief Coordinator

## Step 0: Rules Verification & Setup
- [x] Fetch and verify `https://www.wemakedevs.org/aws/winter?utm_source=Scoutit16`
- [x] Fetch and verify `https://www.wemakedevs.org/aws/winter/rules`
- [x] Verify `https://www.wemakedevs.org/aws/winter/submit` reachability (sign-in gate confirmed)
- [x] Check local toolchain (`git 2.53`, `Python 3.13`, `Node 24`, Edge/Chrome for PDF & viewport QA)
- [x] Record compliance requirements in `docs/COMPLIANCE_CHECKLIST.md`
- [x] Use built-in `slides` and `design-system` skills; use headless Edge/Chrome print-to-PDF for `submission_documentation.pdf` and strict human-prose editing checklist (zero AI clichés) across all docs/UI/scripts
- [x] Create this `TODO.md`

## Phase 1: R&D & Architecture Lock
- [x] Cross-check WarmthGrid against official brief and "Blanket Run" hard-part note (race-free stock claims + mid-route updates)
- [x] Lock 6-service AWS serverless stack: Amplify, API Gateway (HTTP API v2), Lambda (Python 3.12), DynamoDB (3 tables + conditional writes), EventBridge (schedule), SNS (dispatch alerts) + CloudWatch Logs
- [ ] Write full architecture spec and Mermaid + inline SVG diagram in `docs/ARCHITECTURE.md`
- [ ] Design shared semantic CSS token system (light & dark mode, warm civic-relief palette, non-generic aesthetic)

## Phase 2: Full-Stack & AWS Implementation
- [ ] Initialize fresh Git repository in `g:\Aws` with commits dated today (`2026-12-20`)
- [ ] Build backend Python Lambda code (`backend/src/`):
  - [ ] Shared models, PIN-code geocoding & validation (`pin_data.py`), DynamoDB helper (`db.py`), weather client (`weather.py` via Open-Meteo + cold-wave override)
  - [ ] Priority allocation solver (`allocator.py`): temp drop + urgency + deficit ratio + haversine distance, partial fills, atomic conditional claims
  - [ ] Lambda handlers (`handlers.py`): health, list/create/update shelters, list/create donations, allocate/claim with DynamoDB condition checks, cold-wave check trigger, alerts list, 1-click demo seeder
- [ ] Create AWS SAM template (`backend/template.yaml`) + `amplify.yml`
- [ ] Create single-command Windows & bash deploy scripts (`deploy.ps1`, `deploy.sh`) using `boto3` CloudFormation + S3/zip packaging (no manual AWS CLI setup needed)
- [ ] Build responsive single-page frontend (`frontend/`):
  - [ ] Light/Dark theme toggle with semantic CSS tokens, mobile + desktop layouts
  - [ ] Live API integration + zero-login-wall experience for judges + clear live/offline indicator
  - [ ] 1-click **Load Demo Data** button, **Run Cold-Wave Check** button, **Run Priority Match** solver panel, **Claim Bundle** atomic-lock UI, **Simulate Race Condition** button to prove double-claim protection visually
  - [ ] Interactive shelter/donor SVG map (India north-belt PIN codes) — zero heavy external map keys
- [ ] Pause for AWS credentials & deploy backend + configure frontend live endpoint

## Phase 3: Automated QA & Stress Testing
- [ ] Write and run `pytest` unit + integration test suite (`backend/tests/`):
  - [ ] Allocation math (temp drop, urgency weight, distance decay, partial fills, priority ordering)
  - [ ] Edge cases: empty inventory, simultaneous/competing claims (optimistic locking / `ConditionalCheckFailedException`), invalid PIN codes, negative/zero quantities, Open-Meteo timeout/API failure fallback, mid-route shelter update
  - [ ] API Gateway handler contract tests (CORS headers, status codes, JSON shapes, malformed payloads)
- [ ] Run local server + headless Chrome/Edge verification on desktop (`1440×900`) and mobile (`390×844`) viewports checking zero console errors & visual layout
- [ ] Log exact test results, timings, and fixes in `docs/QA_REPORT.md`

## Phase 4: Humanized Submission Deliverables
- [ ] Write crisp, human `README.md` (problem, live URL placeholder, architecture diagram, AWS breakdown, setup, honest AI tools disclosure)
- [ ] Build `presentation.html` (8 interactive slides, light/dark toggle, keyboard nav, Chart.js data visuals, design-system tokens)
- [ ] Generate `submission_documentation.pdf` via headless Edge/Chrome from print-styled HTML with embedded SVG architecture diagram & QA summary
- [ ] Write tight 2:30 `DEMO_SCRIPT.md` (0:00–0:20 hook, 0:20–1:40 live app walkthrough, 1:40–2:20 live AWS Console proof with exact tabs, 2:20–2:30 closing)
- [ ] Run AI-cliché & tone audit across all user-facing prose

## Phase 5: Final Compliance Audit & Submission Handoff
- [ ] Re-verify all files against `docs/COMPLIANCE_CHECKLIST.md`
- [ ] Verify Git log dates are strictly inside Dec 17–20, 2026
- [ ] Push to a brand-new public GitHub repository (prompt user for repo URL/auth)
- [ ] Output final 5-point handoff checklist (Amplify URL, public repo URL, PDF & slides paths, AWS Console URLs for video, SheerID + submit reminder)
