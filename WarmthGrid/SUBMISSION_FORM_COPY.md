# WarmthGrid — Ready-to-Paste Submission Form Copy

Form URL: https://www.wemakedevs.org/aws/winter/submit
Deadline: **Midnight IST, Sunday, Dec 20, 2026**

---

## Project Title
WarmthGrid

## Short Tagline
Gets donated winter blankets and jackets to the coldest night shelters first — without volunteers double-claiming the same bundle.

## Links
- **Public GitHub Repository:** https://github.com/AMGURU2007/warmthgrid-aws-winter-hacks
- **Live Demo URL (GitHub Pages):** https://amguru2007.github.io/warmthgrid-aws-winter-hacks/
- **Slide Deck:** https://amguru2007.github.io/warmthgrid-aws-winter-hacks/presentation.html
- **Demo Video URL (YouTube, under 3 min, Public or Unlisted):** `https://<paste-your-youtube-url>`

---

## Project Writeup (Paste directly into the writeup field)

### Problem
During North India cold waves, college clubs and local RWAs collect plenty of blankets, jackets, heaters, and sleeping mats. Where relief actually breaks is the WhatsApp coordination: whoever messages loudest gets stock first even if another shelter nearby just dropped to 2°C with elderly residents, and two volunteers often leave to pick up the exact same bundle at the same time.

### What I Built
WarmthGrid is a single-page dispatch desk with no login wall so coordinators (and judges) can open it and run the whole workflow in 10 seconds using the **Load Demo Data** button. It plots 6 North India winter night shelters and 7 donor bundles, checks PIN-code temperatures through Open-Meteo (with a regional baseline fallback if the weather API times out), previews explainable dispatch routes, and handles mid-route shelter updates cleanly.

### The Hard Part (Allocation + Double-Claim Protection)
1. **Priority matching solver (`backend/src/allocator.py`):** Every `(shelter, donation, item)` pair gets a deterministic 0–100 score: 35% wind-chill cold severity (feels-like drop below 12°C), 25% urgency and vulnerability tier, 25% unmet deficit ratio, and 15% haversine distance between Indian PIN centroids. It sorts shelter deficits by severity first and splits scarce stock across donors with partial fills.
2. **Atomic version locks (`backend/src/db.py`):** Every stock claim executes a DynamoDB conditional update (`attribute_exists(donation_id) AND quantity_available >= :qty AND #ver = :expected_ver`). When two volunteers click claim at the exact same moment, one succeeds (`200 OK`, version bumps `v1 → v2`) and the other gets blocked cleanly with `409 Conflict`. You can test this live in the app with **Simulate Race Condition**, and `pytest` stress-tests it across 10 concurrent threads (strictly 1 winner, 9 blocked).

### Where AWS Fits (6 Services + CloudWatch, All Free Tier)
- **AWS Amplify:** hosts the static responsive frontend over HTTPS (`amplify.yml`, zero build step).
- **Amazon API Gateway (HTTP API v2):** routes REST JSON endpoints with CORS headers to Lambda.
- **AWS Lambda (Python 3.12):** two functions (`warmthgrid-api` and `warmthgrid-coldwave-monitor`) packaged in an 18 KB zip with zero extra pip bloat.
- **Amazon DynamoDB:** three on-demand (`PAY_PER_REQUEST`) tables — `WarmthGridShelters`, `WarmthGridDonations`, and `WarmthGridAlerts` — enforcing optimistic version checks.
- **Amazon EventBridge:** scheduled rule (`rate(30 minutes)`) that triggers automatic cold-wave checks.
- **Amazon SNS:** topic (`warmthgrid-dispatch-alerts`) pushing cold-wave (feels-like <= 6°C) and dispatch notifications.
- **Amazon CloudWatch Logs:** structured JSON audit logs for allocations, weather checks, and blocked `409` conflicts.

### Verification
- `pytest backend/tests/test_warmthgrid.py -v`: **7 / 7 passed in 0.45s** (PIN validation, priority allocation, empty inventory, 10-way concurrent claim race, API CRUD/CORS/409/400 edges, Open-Meteo timeout fallback, EventBridge handler, CloudFormation/SAM/Amplify YAML validation).
- Live HTTP smoke test confirmed `84.8%` demand coverage across 21 route legs on the seeded dataset, plus desktop and mobile visual checks (fixed Delhi map label clustering and narrow-screen layout guards).
- All commits sit cleanly in a new repo dated **Dec 20, 2026**.

### Third-Party Credits & AI Tools Disclosure
- **AI tools used:** Google Antigravity (Gemini) assisted with scaffolding the Python Lambda handlers, CloudFormation/SAM templates, frontend CSS/JS, pytest suite, and documentation drafts. Every algorithm, edge-case test, template check, and rendered screenshot was verified against the live codebase.
- **External data & libraries:** Weather readings from Open-Meteo (CC BY 4.0, no key required). Charts in `presentation.html` use Chart.js (MIT). Python dependencies: stdlib, `boto3` (Apache 2.0), `pytest` (MIT), `PyYAML` (MIT). Demo shelters use public civic landmarks with synthetic stock counts — no personal data.
