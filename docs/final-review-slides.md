# Final Review: slide content

Slide content for `Final Review - Template.pptx` (U23CS652, SECE). Each section
matches one template slide, and the block labels are the template's own.
`[ ]` means the slide needs a real fact from the team (a name, a quote, a
sourced number). It is left blank on purpose so nothing is made up.

---

## Slide 1: Title

**Final Review**
**Startup Igniter: an AI co-founder that stress-tests your startup idea**

FACULTY MENTOR
- Name: [ ]
- Designation: [ ]
- Department: [ ]

TEAM
- Team Name / Batch No: [ ]
- Year & Dept / Section: [ ]
- Members: 1. [ Name · Roll No ] 2. [ ] 3. [ ] 4. [ ]

Department of Computer Science and Engineering
U23CS652: Innovative / Multidisciplinary Project

> **Notes:** "We are [team]. Startup Igniter takes a one-sentence startup idea and, in a few minutes, gives back an honest report that has been fact-checked. Everything we show today runs on the college DGX server."

---

## Slide 2: Problem & Solution Story

**BEFORE: A DAY WITHOUT OUR PRODUCT**
1. **Frame 1:** Priya, a final-year student, has an idea: Tamil voice ordering for kirana shops. She tells her friends, and they all say "great idea!"
2. **Frame 2:** She spends weekends googling competitors, market size and licences. The tabs pile up, nothing agrees, and nobody tells her what's wrong with the idea.
3. **Frame 3:** A consultant quotes ₹50,000+ for a feasibility study. She either pays or goes ahead blind, and finds out the truth months later.

*Problem:* first-time founders have no cheap, honest, fast way to check an idea. Friends are too kind, search results are scattered, and expert advice costs too much at this stage.

**AFTER: A DAY WITH OUR PRODUCT**
1. **Frame 1:** Priya types her idea in one sentence and clicks **Analyze**.
2. **Frame 2:** 13 AI specialists (market, competitors, legal, funding and more) work through it while she watches live progress. A skeptic argues against the idea.
3. **Frame 3:** Minutes later she has a readiness score shown as a range, a go / pivot / no-go verdict, costs in ₹, and every fact linked to the web page it came from. She knows what to test first.

*Change:* the first round of idea validation now takes minutes instead of months and costs ₹0 to ₹299 instead of ₹50,000. It is also honest, because unsupported claims are labelled as unsupported.

**STORY VIDEO:** 🔗 [ paste link ]

**CUSTOMER / BUYER (who pays for it):** the founder (₹299 per report or ₹999/month Pro); later, incubators and college E-cells buying for their cohorts.
**USER / CONSUMER (who actually uses it):** first-time founders, student entrepreneurs and small-business owners testing a new idea.

> **Notes:** Tell it as Priya's story, not as a feature list. Play the video after the after-panel.

---

## Slide 3: Technical Approach

**BLOCK DIAGRAM / SYSTEM FLOW**

```
[Browser: React SPA]  --JWT-->  [FastAPI backend]  --> [Background runner, 2 slots]
   (user's device)              (dev PC / server)              |
                                                               v
                         [13-crew pipeline: idea validation -> market -> patents ->
                          feasibility -> business -> product -> legal -> branding ->
                          funding -> growth -> community -> SKEPTIC -> report]
                                    |                         |
                    [Web + GitHub + HN sources]    [LLM: Qwen3-32B / 8B on vLLM]
                                    |                (SECE DGX B200, SSH tunnel)
                                    v
                  [Evidence ledger: claim -> source passage -> verbatim quote check]
                                    v
                  [Scoring: score range, confidence, verdict] -> [Supabase Postgres]
                                    v
              [Report: UI / PDF / Markdown / Slack / Notion / GitHub]
```

Where each part runs: the UI runs in the user's browser, the API and pipeline run on the server, the models run on the college DGX (GPU), and auth and the database run in the Supabase cloud.

**TECH STACK USED**

| | |
|---|---|
| Hardware / components | NVIDIA DGX with B200 GPUs (college AI centre) for model serving and LoRA training |
| Software / languages | Python 3.11, TypeScript |
| Frameworks & libraries | FastAPI, React 18 + Vite, SQLAlchemy + Alembic, Pydantic, vLLM, axolotl (LoRA), WeasyPrint/fpdf2 |
| Tools & platforms | Supabase (Auth + Postgres), Razorpay, GitHub Actions CI, Docker |
| Standards followed | OpenAI-compatible chat API, JWT verified against JWKS, Postgres Row-Level Security, NDJSON streaming |

**Why these choices**
- **Self-hosted Qwen3 on the DGX instead of a paid API:** ideas never leave the college server, every run costs no per-token fees, and we can fine-tune the model.
- **Two model sizes:** the 32B model handles reasoning-heavy crews and the 8B handles fast calls, so the shared GPUs are used more efficiently.
- **FastAPI:** async support for long background runs and streaming progress, and Pydantic schemas validate every LLM output.
- **Supabase:** managed auth with email confirmation, Postgres with RLS, and no auth server for us to run.
- **Razorpay:** INR-native payments, with UPI and subscriptions.

> **Notes:** One sentence per block. Point out the evidence ledger: it is what makes this more than a chatbot.

---

## Slide 4: Prototype Demo Video

▶ [ embed / link demo video ]

**VIDEO CHECKLIST (our flow, 2 to 3 min)**
- ✓ Sign in at `localhost:5173` and show the dashboard
- ✓ Type a real idea (the kirana voice-ordering idea) and click **Analyze**
- ✓ Live progress: "specialist 4 of 13…"
- ✓ Finished report: score range, verdict, skeptic tab
- ✓ Evidence tab: one **supported** claim with its exact quote and source, and one **unsupported** claim
- ✓ Co-founder chat answers a follow-up question
- ✓ Backup: video file plus a pre-run report in a second tab

> **Notes:** A full run takes several minutes, so cut the waiting in the video but say so out loud ("this part is sped up").

---

## Slide 5: Prototype Photographs (Hardware Teams)

Software team: not applicable, see the next slide.
*(Optional: a photo of the DGX rack or the `nvidia-smi` screen as "where our model runs".)*

---

## Slide 6: Prototype Photographs (Software Teams)

**WEB APPLICATION**
- ▪ Local demo: `http://localhost:5173` (backend `:47000`, models on the DGX)
- ▪ 3 key screens: login → new idea with live crew progress → report (score, verdict, evidence tab)
- ▪ Real data: a real idea, real web sources, real ₹ figures
- ▪ Repo: [ GitHub link ]

**MOBILE APPLICATION**
- ▪ Not built; the web app is used in a mobile browser. [ add a screenshot if tested ]

**AI / ML MODEL**
- ▪ **Base models:** Qwen3-32B (heavy) and Qwen3-8B (fast), served with vLLM
- ▪ **Dataset:** 60 seed ideas (10 hand-written + 50 generated) × 28 agent targets = **1,680 rows**. 2 were dropped by schema validation and none were near-duplicates. Self-distilled from the base 32B model, so it teaches output format rather than facts.
- ▪ **Split:** train / val / test **by seed idea** (not by row), so test ideas are never seen in training
- ▪ **Training:** LoRA (r=32, α=64) on Qwen3-32B, 3 epochs, one adapter per crew (**12 adapters**), ~35 min total on 2 B200 GPUs
- ▪ **Results:** schema validity was **100%** for both base and adapter on held-out seeds, with eval loss 0.20 to 0.22. The adapters are off by default until a quality judge is in place.
- ▪ **Grounding metric:** each report carries a grounding score = supported claims ÷ checked claims
- ▪ **Runs on:** SECE AI Centre DGX (B200)

> **Notes:** Say this plainly: the adapters match the base model on format, and they are not yet proven better. The panel will trust that more than a big claim.

---

## Slide 7: MVP Status & Technology Readiness Level

**WORKING NOW**
- 13-crew analysis pipeline with live progress streaming, cancellation and reconnect
- Evidence ledger: a claim counts as "supported" only when a verbatim quote from a fetched source backs it
- Score as a range (0 to 100), confidence, go / pivot / no-go verdict, and a skeptic report
- Accounts (Supabase), Free / Report ₹299 / Pro ₹999 plans, Razorpay checkout and webhook
- Co-founder chat, experiments, PDF/Markdown export, and push to Slack / Notion / GitHub

**STILL IN PROGRESS**
- Quality judge to prove the fine-tuned adapters beat the base model: [ target date ]
- Scaling past one API process (events in Redis, pipeline in a worker): [ ]
- Bigger and more varied training corpus (more ideas, Tamil inputs): [ ]
- Public deployment with a live Razorpay webhook URL: [ ]
- Wider user testing: [ ]

**TECHNOLOGY READINESS LEVEL**
**Our TRL: 5** *(raise it to 6 once user testing on slide 8 is done)*
Because the full system runs end to end on real infrastructure (college DGX, Supabase cloud, real web sources) with real ideas, but it has not yet been deployed publicly.

---

## Slide 8: User Testing & Validation

**WHO WE TESTED WITH**
[ number of users, who (students / E-cell founders / shop owners), whether they are the Review I users, where ]

**WHAT WE ASKED THEM TO DO**
Type your own idea in one sentence, run an analysis, then answer: (1) Did you understand the verdict? (2) Did you trust the evidence tab? (3) Would you pay ₹299 for this report?
Measured: time to first report [ ] min, task completed yes/no, and a trust rating out of 5 [ ].

**WHAT THEY SAID**
"[ real quote ]". They struggled with: [ ]. We changed: [ ].

> **Notes:** These must be real users and real quotes. Do not fill this slide from memory.

---

## Slide 9: Competitor Analysis

| Feature / criteria | Our solution | Alt 1: ChatGPT / general chatbot | Alt 2: Consultant / incubator review |
|---|---|---|---|
| Cost to the user | ₹0 (3 free), ₹299/report, ₹999/mo | Free tier; paid [ ₹___/mo, check ] | ₹50,000+ per study |
| Time taken / speed | A few minutes, in the background | Minutes, but you must ask each question | Weeks |
| Accuracy / quality | Every fact source-checked, grounding score shown | Unchecked, tends to agree with you | Expert, but not measured |
| Ease of use | One sentence, no training | Needs good prompting | Meetings, documents |
| Low power / no internet | Needs internet | Needs internet | In person |
| Maintenance | We update crews and models centrally | Vendor-controlled | Depends on one person |

**UNFAIR ADVANTAGE: WHY IT IS HARD TO COPY**
- **The evidence ledger:** claims are extracted, matched to source passages and checked by verbatim quote, so it does not get to bluff. A chatbot has no equivalent.
- **A built-in skeptic** whose only job is to argue against the idea (pre-mortem, worst case).
- **Self-hosted, fine-tuned models:** 12 crew-specific LoRA adapters on our own corpus, and ideas never go to a foreign API.
- **India-first:** ₹ pricing, Indian legal and funding context, UPI payments.

---

## Slide 10: Business Model Canvas

| Block | Content |
|---|---|
| **Key Partners** | SECE AI Centre (DGX compute), Supabase, Razorpay, college E-cell / incubator |
| **Key Activities** | Maintain the 13 crews and prompts, train and evaluate adapters, run the evidence pipeline, support users |
| **Key Resources** | GPU access, the training corpus and pipeline code, crew specifications |
| **Value Proposition** | An honest, source-checked first verdict on a startup idea in minutes, for ₹299 instead of ₹50,000 |
| **Customer Relations** | Free tier (3 analyses) to try it, then self-serve, re-scans, and a co-founder chat for ongoing help |
| **Channels** | Web app, college E-cells, hackathons, startup communities |
| **Customer Segments** | Student and first-time founders (Review I user); later, incubators that screen many ideas |
| **Cost Structure** | GPU time (currently college-provided), Supabase/hosting, payment fees, team time. [ add real prototype cost ] |
| **Revenue / Sustainability** | Report ₹299 one-time, Pro ₹999/month; later, cohort licences for incubators |

**WHICH BUSINESS MODEL ARE WE?** ☑ B2C (a person buys it). B2B (incubators / colleges) is the next step.

---

## Slide 11: Market Size (TAM, SAM, SOM)

| | Definition | Our number |
|---|---|---|
| **TAM** | Everyone in India starting or evaluating a startup | [ e.g. DPIIT-recognised startups + new founders per year = ___, source: DPIIT / Startup India ] |
| **SAM** | Student and early founders in Tamil Nadu we can reach online | [ e.g. TN startups / engineering-college E-cell members = ___, source: StartupTN / AICTE ] |
| **SOM** | What we can win in year 1 | [ e.g. ___ colleges × ___ active founders, a few hundred users ] |

> **Notes:** Each number needs a source on the slide. A small, sourced SOM is better than a big guess.

---

## Slide 12: Risks & Mitigation

| Risk | Why it matters | Our mitigation | How we will validate |
|---|---|---|---|
| **Technical:** the AI states false facts | User makes a bad decision based on a hallucination | Evidence ledger: "supported" requires a verbatim source quote; unsupported claims are labelled; the score is shown as a range | Grounding score per report; target [ ___% ] supported on test ideas |
| **Cost / supply:** shared DGX, GPU time not guaranteed | Runs stall, the product goes down | Max 2 concurrent runs and 6 per hour per user; smaller 8B model for fast calls; fallback provider path | Load test with [ ___ ] parallel users |
| **User adoption:** users don't trust or understand the report | They ignore it and fall back to friends | Plain verdict plus a skeptic, every fact links its source, free tier to try | Retest with the Review I users; trust rating ≥ [ 4/5 ] |
| **Data / safety:** idea privacy | Founders fear their idea leaking | Self-hosted models (ideas stay on the college server), JWT auth, Postgres RLS, outbound URL filter | Data-flow review; RLS tests in CI |

---

## Slide 13: Dissemination, Certifications & IP

- **HACKATHONS / CONTESTS:** [ event, result ]
- **FUNDING APPLIED:** [ scheme, e.g. college incubator / StartupTN seed grant, amount, status ]
- **PAPER / PUBLICATION:** [ e.g. "Verbatim-quote grounding for multi-agent startup analysis", venue, status ]
- **PATENT / IP:** [ status ]
- **CERTIFICATIONS COMPLETED:** [ course, member ] × 3
- **YUKTHI SUBMISSION ID:** [ ]

---

## Slide 14: Impact & SDG Mapping

**WHO BENEFITS**
- Direct: student and first-time founders who need a cheap, honest first check
- Indirect: incubators and mentors (fewer weak ideas to screen), and the families and savings that would otherwise go into an untested idea

**MEASURED IMPACT**
- Saves [ ___ ] hours of research per idea (from testing)
- Cuts the cost of a first validation from ₹50,000+ to ≤ ₹299
- [ ___% ] of report claims source-supported (grounding score)

**Our solution maps to SDG 8 (Decent Work & Economic Growth)** because it helps more people start viable businesses by lowering the cost of checking an idea. Secondary: SDG 9 (Industry, Innovation & Infrastructure).

---

## Slide 15: Team Contribution

| Member Name | Roll No. | Role in the Build | What they delivered |
|---|---|---|---|
| [ ] | [ ] | AI pipeline lead | 13-crew pipeline, skeptic, evidence ledger, scoring |
| [ ] | [ ] | Backend & billing | FastAPI, Supabase auth and DB, Razorpay, entitlements, export |
| [ ] | [ ] | Frontend | React app: dashboard, live progress, report, evidence and chat UI |
| [ ] | [ ] | Model training & infra | DGX vLLM serving, training corpus, 12 LoRA adapters, evaluation |

> **Notes:** Adjust the roles to who actually did what. Every member speaks about their own part.

---

## Slide 16: Thank You!

Questions, feedback & ideas are always welcome.
*Want to see it again? We can run your idea live.*
