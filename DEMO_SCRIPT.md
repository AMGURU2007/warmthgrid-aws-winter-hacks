# WarmthGrid — 2:30 YouTube Demo Script

Target length: **2 minutes 30 seconds** (comfortably under the 3-minute hard cap).
Before hitting record:
- Set YouTube visibility to **Public** or **Unlisted**, and test the link in an **Incognito / signed-out window** before submitting.
- Pre-open these browser tabs in order:
  1. Deployed **WarmthGrid Amplify App** (fresh/empty state OR ready to click Load Demo Data)
  2. **AWS DynamoDB Console** → `WarmthGridDonations` & `WarmthGridShelters` tables
  3. **AWS CloudWatch Logs** → `/aws/lambda/warmthgrid-api` (latest log stream)
  4. **AWS EventBridge Console** → Rule `warmthgrid-coldwave-schedule`
  5. **AWS SNS Console** → Topic `warmthgrid-dispatch-alerts`

*(Tip: use the exact console links printed by `deploy_aws.py` at the end of deployment!)*

---

## 0:00 – 0:20 · Hook & Problem *(20 sec)*

**On screen:** Open on the WarmthGrid app (light or dark mode — dark looks crisp on video).

**Say:**
> "Every winter across North India, people donate hundreds of blankets and jackets. Where relief actually breaks is coordination: whoever messages first on WhatsApp gets stock — even if another shelter drops to two degrees overnight — and two volunteers often claim the same bundle at the same time. I built **WarmthGrid** on AWS to fix both."

---

## 0:20 – 1:40 · Live App Walkthrough *(80 sec)*

**0:20–0:35 · Seed demo data & corridor map**
- Click **Load Demo Data** (top right). Point at the green `AWS live · ap-south-1` pill.
- **Say:** "Judges don't need to sign up. One click seeds six real winter-belt shelters and seven donor bundles straight into DynamoDB. You immediately see open deficits, donor stock, and the coldest feels-like temp on the corridor map."

**0:35–0:55 · Cold-wave check & urgency bump**
- Click **Simulate -4°C Drop** on the map card.
- **Say:** "WarmthGrid checks PIN-code temperatures through Open-Meteo with a timeout fallback. If I drop temps by four degrees, shelters cross the six-degree cold-wave threshold, automatically flip to critical, write alerts into DynamoDB, and publish to Amazon SNS."

**0:55–1:20 · Priority allocation solver**
- Click **Preview Match**, hover over a scored route chip, then click **Lock & Dispatch**.
- **Say:** "The Python solver scores every match using cold severity, urgency, unmet deficit ratio, and PIN-code distance — here you can see the exact breakdown. Notice partial fills happen automatically. When I hit Lock and Dispatch, it commits every route leg with conditional DynamoDB writes and sends an SNS dispatch alert."

**1:20–1:40 · Double-claim race condition proof**
- Click **Simulate Race Condition**. Highlight the green `200 · SUCCEEDED` box and red `409 · BLOCKED_BY_LOCK` box side by side.
- **Say:** "This is the hard part of blanket coordination: what happens when two volunteers click claim at the exact same moment? This button fires two concurrent requests against the same version. One succeeds and bumps the version lock; the second gets blocked with HTTP 409. Zero oversold bundles."

---

## 1:40 – 2:20 · Live AWS Console Proof *(40 sec)*

*Switch tabs cleanly — ~10 seconds each.*

**1:40–1:55 · DynamoDB**
- Show `WarmthGridDonations` → **Explore table items**. Refresh once and point at `quantity_available`, `version`, and the `claims` list. Show `WarmthGridAlerts` with the cold-wave + race-guard records.
- **Say:** "Here it is live in DynamoDB — updated stock, bumped lock versions, and full alert rows written by the click you just watched."

**1:55–2:08 · CloudWatch Logs (Lambda proof)**
- Switch to `/aws/lambda/warmthgrid-api` → newest log stream. Show the structured JSON lines (`allocation_committed`, `race_condition_tested`, `cold_wave_check_complete`).
- **Say:** "In CloudWatch, every Lambda run logs structured JSON — allocations, weather checks, and blocked conflicts — running behind API Gateway HTTP API v2."

**2:08–2:20 · EventBridge + SNS**
- Briefly show the enabled `warmthgrid-coldwave-schedule` (`rate(30 minutes)`) rule, then the `warmthgrid-dispatch-alerts` SNS topic.
- **Say:** "EventBridge triggers the monitor Lambda every 30 minutes automatically, and SNS pushes cold-wave and dispatch alerts out to coordinators."

---

## 2:20 – 2:30 · Close *(10 sec)*

**On screen:** Cut back to WarmthGrid dashboard (or the final slide of `presentation.html`).

**Say:**
> "WarmthGrid runs entirely on AWS Free Tier, passes seven automated unit and concurrency tests, and ships with a one-command CloudFormation deploy. The public repo and docs are linked below — thanks for watching."

**Video Description Links to Paste:**
- GitHub Repo: `https://github.com/AMGURU2007/warmthgrid-aws-winter-hacks`
- Live App (AWS Amplify): `https://<your-amplify-url>`
- Writeup PDF & Slide Deck: inside the repo (`submission_documentation.pdf`, `presentation.html`)
