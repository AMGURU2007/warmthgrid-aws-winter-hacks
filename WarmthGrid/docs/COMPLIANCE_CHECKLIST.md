# Compliance Checklist — WeMakeDevs AWS Winter Hacks

Verified on **Dec 20, 2026 (14:21 IST)** directly against:
- Landing page: `https://www.wemakedevs.org/aws/winter?utm_source=Scoutit16`
- Rules page: `https://www.wemakedevs.org/aws/winter/rules` (Last updated December 16, 2026)
- Submission page: `https://www.wemakedevs.org/aws/winter/submit` (HTTP 200, sign-in gate confirmed)

---

| # | Requirement (Official Source) | How WarmthGrid Meets It | Status |
|---|---|---|---|
| 1 | **Event window & deadline:** Dec 17–20, 2026. Started Thu Dec 17, 8:00 AM IST. Closes Sunday midnight IST (live countdown at 14:21 IST showed ~9h 36m left, confirming end of Sunday Dec 20). | Working inside the window; target freeze well before 11:59 PM IST on Dec 20. | ✅ On track |
| 2 | **Theme alignment:** "Winter and the festive season. Build something that helps people through winter or makes a seasonal celebration more fun." | WarmthGrid directly matches the winter relief theme and extends official suggested idea #5 (*Blanket Run*) with atomic DynamoDB claim locking, automated EventBridge/SNS cold-wave alerts, and priority allocation. | ✅ Met |
| 3 | **Build on AWS (mandatory to win):** Must use AWS cloud services or AWS open-source tools, and *the demo video must show it* — naming AWS in the writeup alone isn't enough. | Uses **6 live AWS services**: AWS Amplify (hosting), Amazon API Gateway (HTTP API v2), AWS Lambda (Python 3.12), Amazon DynamoDB (3 tables + conditional writes), Amazon EventBridge (scheduled rule), Amazon SNS (dispatch alerts), plus CloudWatch Logs. `DEMO_SCRIPT.md` reserves 1:40–2:20 for live AWS Console proof. | ✅ Built into plan |
| 4 | **AWS Free Tier friendly:** New accounts get up to $200 in credits + Always Free tier. "We judge what you built, not what you spent." | Every table uses `PAY_PER_REQUEST` (on-demand), Lambda stays tiny (128–256 MB, <3s), HTTP API v2, single EventBridge rule, single SNS topic. Costs ₹0 / $0 on Free Tier. | ✅ Met |
| 5 | **Three required submission items:** (1) Public repo, (2) Demo video on YouTube (under 3 minutes, public or unlisted, opens signed-out), (3) Short writeup covering problem, build, and where AWS fits. | `README.md` + `submission_documentation.pdf` + `presentation.html` + `DEMO_SCRIPT.md` (exactly 2:30). User records YouTube video and pushes to public GitHub repo. | ⏳ Ready to hand off |
| 6 | **Original work & Git dates:** Repo must be started inside Dec 17–20, 2026. Mismatched commit history disqualifies the team. | Brand-new `git init` inside `g:\Aws` on `2026-12-20`. Every commit authored cleanly on Dec 20, 2026. | ⏳ Phase 2 |
| 7 | **Third-party licenses & attribution:** Credit anything you didn't write (libraries, APIs, templates). | Open-Meteo (free weather API, CC BY 4.0) credited; Python stdlib, `boto3`, `pytest`, `Chart.js` (MIT) credited in `README.md` and writeup. | ✅ Planned |
| 8 | **AI coding tools disclosure:** "You can use AI coding tools. List the ones you used in your writeup." | Honest, plain-English disclosure section included in `README.md`, `submission_documentation.pdf`, and submission writeup. | ✅ Mandatory section included |
| 9 | **Team & eligibility:** University student in India, 18+, team of 1–4. One submission per team. | Solo or team of up to 4 — user verifies their own WeMakeDevs registration before submitting. | 👤 User confirms |
| 10 | **SheerID / AWS Builder Center verification:** Mandatory student verification on AWS Builder Center. Note: Rules Sec. 01 says "before or after you submit," while Sec. 06 (fast-track Amazon interviews) says verified before the hackathon. | Flagged prominently in final handoff checklist so the user verifies ASAP if targeting prizes or the 2027/2028 Amazon fast-track interview pool (max 10 put forward; separate decision from prizes). | 👤 User confirms |
| 11 | **No live demo round:** "Judges score what you submit and nothing else. If the video does not show it, it does not count." | `DEMO_SCRIPT.md` prioritizes real working features + live AWS proof inside 2:30, with zero vaporware. | ✅ Planned |

---

## Judging Criteria Mapping

| Criterion (from `/aws/winter`) | What WarmthGrid Demonstrates |
|---|---|
| **01 · Idea and impact** | Helps Indian winter relief groups route blankets, jackets, and heaters to the coldest, highest-need shelters first instead of guessing via WhatsApp threads. |
| **02 · Built on AWS** | Real 6-service serverless pipeline (Amplify, API Gateway, Lambda, DynamoDB, EventBridge, SNS) + CloudWatch logs shown live in the video. |
| **03 · Design and usability** | Zero login wall, 1-click **Load Demo Data**, light/dark mode, crisp civic-relief UI (no neon-purple AI boilerplate), works on phone and desktop. |
| **04 · The execution** | Working end-to-end allocator, real Open-Meteo weather lookup with fallback, and atomic DynamoDB conditional writes that actually block double-claims (testable live in 1 click). |
| **05 · The demo video** | Tight 2:30 YouTube walkthrough: problem → live app demo → DynamoDB/CloudWatch/EventBridge/SNS console proof → impact. |
