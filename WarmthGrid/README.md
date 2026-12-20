# WarmthGrid

**A serverless coordinator that gets winter blankets, jackets, heaters, and mats to the coldest night shelters first — without volunteers accidentally double-claiming the same bundle.**

Built for **WeMakeDevs AWS Winter Hacks** (Dec 17–20, 2026).

- **Public GitHub Repo:** https://github.com/AMGURU2007/warmthgrid-aws-winter-hacks
- **Live Web App (GitHub Pages):** https://amguru2007.github.io/warmthgrid-aws-winter-hacks/
- **Slide Deck (HTML):** https://amguru2007.github.io/warmthgrid-aws-winter-hacks/presentation.html
- **Slide Deck (PowerPoint `.pptx`):** [`WarmthGrid_Presentation.pptx`](WarmthGrid_Presentation.pptx)
- **Optional AWS API Endpoint:** `https://<your-api-id>.execute-api.ap-south-1.amazonaws.com` *(if deploying the SAM/CloudFormation backend)*
- **Demo Video (YouTube, 2:34):** https://www.youtube.com/watch?v=K5c1a8PweO8
- **Local Demo Video Copy:** [`WarmthGrid_Demo.mp4`](WarmthGrid_Demo.mp4)
- **Slide Deck:** [`presentation.html`](presentation.html)
- **Full Writeup (PDF):** [`submission_documentation.pdf`](submission_documentation.pdf)
- **Demo Video Script (2:30):** [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md)
- **QA Test Log:** [`docs/QA_REPORT.md`](docs/QA_REPORT.md)

---

## Why I Built This

During North India cold waves, small college clubs and neighborhood RWAs collect plenty of blankets and jackets. The breakdown happens in the WhatsApp coordination:

1. **Whoever messages loudest gets stock first**, even if another shelter 4 km away just dropped to 2°C with elderly residents and zero spare blankets.
2. **Two volunteers claim the same pile at the same time.** One drives across town to find it already picked up, and a shelter ends up short overnight.

WarmthGrid fixes both in a single page with zero login wall. A coordinator clicks **Load Demo Data** (or logs real shelter needs and donor bundles), checks PIN-code temperatures, previews a scored dispatch plan, and locks claims behind atomic DynamoDB version checks.

---

## Architecture

![WarmthGrid AWS Architecture](docs/architecture.svg)

Full technical breakdown and DynamoDB schema live in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

### AWS Services Used (6 Core Services + CloudWatch)

| AWS Service | What It Does Here |
|---|---|
| **AWS Amplify** | Serves the static frontend over HTTPS (`amplify.yml`). No bundler, no login wall. |
| **Amazon API Gateway (HTTP API v2)** | Exposes REST routes (`/dashboard`, `/shelters`, `/donations`, `/allocate`, `/claims`, `/weather/check`, `/demo/seed`) with CORS enabled. |
| **AWS Lambda (Python 3.12)** | Two small functions (`warmthgrid-api` and `warmthgrid-coldwave-monitor`) instrumented with **Powertools for AWS Lambda** (`Logger` + CloudWatch EMF `Metrics`). |
| **Amazon DynamoDB** | Three on-demand (`PAY_PER_REQUEST`) tables: `WarmthGridShelters`, `WarmthGridDonations`, and `WarmthGridAlerts`. Every claim uses a `ConditionExpression` (`quantity_available >= :qty AND #ver = :exp`) to prevent double-claims. |
| **Amazon EventBridge** | Scheduled rule (`warmthgrid-coldwave-schedule`, `rate(30 minutes)`) invokes the cold-wave monitor Lambda automatically. |
| **Amazon SNS** | Topic (`warmthgrid-dispatch-alerts`) pushes dispatch locks and cold-wave warnings when feels-like temp drops to `<= 6.0°C`. |
| **Amazon CloudWatch Logs** | Captures single-line JSON logs for every allocation, weather scan, and blocked `409 Conflict` race attempt. |

Everything fits cleanly inside the AWS Free Tier (`PAY_PER_REQUEST` tables, tiny 256 MB Lambdas, HTTP API v2).

---

## The Interesting Engineering Bits

### 1. Priority Allocation Solver (`backend/src/allocator.py`)
Pure Python, deterministic, fast (<10 ms on the demo dataset). Every `(shelter, donation, item)` match gets an explainable 0–100 score:

- **35% Cold severity** — wind-chill / feels-like temperature drop below 12°C
- **25% Urgency & vulnerability** — critical/high/medium tier blended with vulnerability score
- **25% Unmet deficit ratio** — favors shelters with the lowest existing coverage
- **15% Proximity** — haversine distance between Indian PIN-code centroids

It sorts shelter deficits by severity first, handles partial fills across multiple donors cleanly, and prints the exact score breakdown in the UI so coordinators can override it when needed.

### 2. Atomic Double-Claim Protection (`backend/src/db.py`)
Every claim runs with DynamoDB's conditional update:

```python
ConditionExpression="attribute_exists(donation_id) AND quantity_available >= :qty AND #ver = :exp"
```

If two volunteers try to claim the same bundle at the same time, **one succeeds (`200`)** and **the other gets `409 Conflict`** with the updated stock count. You can verify this right in the UI using the **Simulate Race Condition** button — and in the `pytest` suite where 10 concurrent threads compete for one bundle and strictly 1 wins.

### 3. Cold-Wave Detection With Graceful Fallback (`backend/src/weather.py`)
Checks live 2m temperature and 10m wind speed from [Open-Meteo](https://open-meteo.com/) (no API key needed) with a tight 3.5–4s timeout. If Open-Meteo ever times out, it falls back cleanly to regional baseline winter temperatures instead of breaking the dispatch screen.

---

## Run Locally (10 Seconds)

No AWS account required to test locally — `local_server.py` runs the exact same Lambda handler code against a thread-safe in-memory replica with identical version-lock checks:

```powershell
cd WarmthGrid
python backend/local_server.py 8080
```

Open `http://127.0.0.1:8080` and click **Load Demo Data**.

Run the automated QA suite:

```powershell
cd WarmthGrid
python -m pytest backend/tests/test_warmthgrid.py -v
```

---

## Deploy to AWS (1 Command)

You don't need to install AWS CLI or SAM CLI manually. `deploy.ps1` (Windows) or `deploy.sh` (macOS/Linux) installs `boto3`, zips `backend/src/` (18 KB), deploys `backend/cloudformation.yaml`, writes the live API Gateway URL into `frontend/config.js`, seeds demo data, and prints the exact AWS Console links for your demo video:

```powershell
cd WarmthGrid
.\deploy.ps1 -Region ap-south-1 -Seed
# Optional email subscription for real SNS alerts:
.\deploy.ps1 -Region ap-south-1 -AlertEmail you@example.com -Seed
```

If you prefer AWS SAM CLI, `backend/template.yaml` is also included (`sam build && sam deploy --guided`).

### Hosting on GitHub Pages (Included, Zero Cost)
The repo includes [`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml). On GitHub Pages, `frontend/demo_engine.js` automatically takes over with `localStorage` persistence, real browser calls to Open-Meteo, the exact same 0–100 priority allocation math, and atomic version-checked double-claim simulation — zero 404s and zero signup wall.

To turn it on (2 clicks):
1. Open your repo **Settings → Pages**.
2. Under **Build and deployment → Source**, pick **GitHub Actions**.
3. The live site deploys automatically to `https://amguru2007.github.io/warmthgrid-aws-winter-hacks/` (including `presentation.html` and `docs/architecture.svg`).

When you want to point the same frontend at live AWS Lambda + DynamoDB later, run `.\deploy.ps1 -Region ap-south-1 -Seed` to populate `frontend/config.js` with `window.WARMTHGRID_API_BASE`.

To host the frontend on **AWS Amplify** (optional):
1. Open the AWS Amplify Console → **Create new app** → choose **GitHub**.
2. Select **`AMGURU2007/warmthgrid-aws-winter-hacks`** (`main` branch).
3. Set the Amplify app root to `WarmthGrid` (or copy `amplify.yml` to root) so it publishes `frontend/` with zero build step — click **Save and deploy**.

---

## Project Layout

```
backend/
  src/
    allocator.py         # Priority scoring + partial-fill matcher
    db.py                # DynamoDB + SNS adapter & local atomic replica
    handlers.py          # API Gateway & EventBridge Lambda handlers
    pin_data.py          # Indian PIN lookup, haversine km, wind-chill
    seed_data.py         # 6 sample shelters, 7 donor bundles (zero PII)
    weather.py           # Open-Meteo client with timeout fallback
  tests/
    test_warmthgrid.py   # 7 automated unit, race, API, weather & YAML tests
  cloudformation.yaml    # Zero-transform CloudFormation stack
  template.yaml          # AWS SAM equivalent
  local_server.py        # Local runner using the exact Lambda handlers
frontend/
  index.html             # Single-page dispatch UI (no login wall)
  tokens.css             # 3-layer CSS token system (light & dark)
  styles.css             # Responsive layout styles
  app.js                 # Live API wiring, SVG corridor map, modals
  config.js              # Auto-updated by deploy_aws.py with live API URL
docs/
  ARCHITECTURE.md        # Schema, solver math, API contract
  architecture.svg       # Standalone diagram
  COMPLIANCE_CHECKLIST.md
  QA_REPORT.md
deploy_aws.py            # boto3 CloudFormation deployer & zip packager
deploy.ps1 / deploy.sh   # 1-command wrappers
amplify.yml              # AWS Amplify static deploy config
presentation.html        # 8-slide interactive deck
submission_documentation.pdf
DEMO_SCRIPT.md           # Tight 2:30 YouTube video script
```

---

## Third-Party Credits & Licenses

- **Weather data:** [Open-Meteo API](https://open-meteo.com/) (CC BY 4.0, free non-commercial API, no key required).
- **Slide chart rendering:** [Chart.js](https://www.chartjs.org/) (MIT) in `presentation.html` with an offline canvas/text fallback.
- **Python packages:** Python stdlib, `boto3` (Apache 2.0), `pytest` (MIT), `PyYAML` (MIT).
- All demo shelter names are civic landmarks / generic transit shelter examples with synthetic stock counts — no real personal data.

## AI Tools Disclosure

Per the WeMakeDevs AWS Winter Hacks rules, here are the AI tools used during this build:

- **Google Antigravity (Gemini)** — used as a coding, architecture, testing, and editing assistant for scaffolding the Python Lambda handlers, frontend CSS/JS, CloudFormation template, unit tests, and submission documentation. All logic, edge-case tests, UI screenshots, and compliance checks were reviewed and verified before submission.
