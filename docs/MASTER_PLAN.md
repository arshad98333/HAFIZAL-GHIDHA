# HAFIZAL-GHIDHA master plan: fixes, simplification and a multi-agent system with human approval

Owner: Arshad · Updated 1 December 2026 · Based on the Ship QA audit at commit 6f3c62a and the working tree on branch `codex/domain-rag-evals`.

This one document replaces `docs/AGENTIC_PLAN.md` and the planning parts of `audits/TRIAGE.md`. The audit evidence itself stays in `audits/` (`verified.md`, `agentic-ai.md`, `browser.md`).

## 1. Where things stand

- **Ship QA gate:** 78/80, fail. There are no critical issues, 14 major and about 23 minor.
- **Live speed:** simulation answers in 85–90 ms, and any request that touches the database adds about 100 ms.
- **Advice answers:** 95% finish within 4.73 s (benchmark of 36 requests) at about 1,500 tokens each. Cost per answer is not recorded.

Changes since the audit (not yet committed):

- K2-Think was removed.
- The Azure limit of 2 concurrent answers was fixed.
- Provider logging was added (the owner's commit d837a5d).
- A rule-based model router was added, with one fallback and one escalation.
- Tests: 659 pass.

## 2. Fix first: major issues

All 11 original majors were confirmed except the last (V11, which could only be checked from the files). Three UI majors were added after the live browser check.

| # | Area | Problem | Where | Status |
|---|---|---|---|---|
| V1 | Code | The LiveOps PDF checks citations against a different rule set than the narration used (197 of 200 scenarios); a correct citation can print as "unverified" | `routes/export.py:38` | Open |
| V2 | Code | PDF export fails on answers over about 835 words | `pdf_export.py:297` | Open |
| V4 | Security | Text in the truck ID field can fake a "release" decision inside the AI's trusted instructions | `schemas.py:196`, `liveops.py:215` | Open |
| V5 | Security | One shared 30-per-minute request limit per server copy (really 90 with 3 copies), and rejected requests use it up | `security.py:121` | Open |
| V3 | Code | The health check fails unless training-only settings are filled in, and it lists the missing names publicly | `config.py:95` | Open |
| V6 | Security | `/ready` needs no sign-in, yet opens a new database connection and rebuilds 11 indexes on every call | `pipeline.py:49` | Open |
| V10 | DevOps | The hosting setup has no health checks (fix V3 and V6 first) | `web-stack.json:107` | Open |
| V7 | DevOps | Deploys have no automatic undo; traffic moves before `/ready` is checked | `deploy-web.yml:87` | Open |
| V8 | DevOps | The production Docker image is never built in CI | `ci.yml:81` | Open |
| V9 | Code | The Arabic interface shows English step text and raw names like `finfish_seafood` | `simulation.py:93`, `SimulationPage.tsx` | Open |
| V11 | DevOps | No uptime monitoring or alerts (could only be checked from the files) | `infra/` | Queries exist; alerts not yet created |
| V28 | UI | On a phone, the result is about 1,000 px down, below the whole form | `SimulationPage.tsx:122` | Open |
| V29 | UI | The Ask text box has no proper label for screen readers | `AskPage.tsx:239` | Open |
| V30 | UI | Chart text is about 6 px on phones, with no text summary | `TemperatureChart.tsx:10` | Open |

## 3. Over-engineering

The app does three things: simulate a shipment, answer advice questions, and export a report. Much of the code serves none of them.

| # | What | Size / evidence | Action | Risk |
|---|---|---|---|---|
| O1 | Research and training pipeline inside the production API | About 3,000 lines; 19 routes the UI never calls; `training/sft.py` trains nothing; unused sklearn and scipy | Move to a separate `research/` package; split settings (also fixes V3) | Update the CI and docs that reference it |
| O2 | Pipeline leftovers in `/simulate` | An AI prompt never shown (about 43% of each response); a safety scan of the app's own text that found nothing in all 480 combinations | Remove them | Low |
| O3 | Scenario building written 3 times | `api/simulation.py`, `domain/liveops.py`, `routes/liveops.py` | One builder; narration takes seed + inputs and recomputes (also fixes V4) | Medium: LiveOps API contract changes |
| O4 | Ask and LiveOps streaming code about 85% the same | `compliance._run_chain`, `liveops._run_narration` | One shared runner (becomes the agent runtime) | Low |
| O5 | Two sign-in systems, one live | About 1,000 lines of Auth0 code idle; shared tokens in use | Owner decision: pick one | Owner call |
| O6 | Two AI providers | K2 did not resolve | **Done: K2 removed** | — |
| O7 | Unused code | `ports.py`, `aiohttp`, `scripts/manual_playground.py`, most of `Logbook`, `audit_access()` | Delete | None |
| O8 | CI and infra sprawl | Batch deploy workflow (`cd.yml`), `Dockerfile` and `infra/main.json` for a job that isn't running; tests repeated in two workflows; harness code copied as `.txt` | Delete after adding a `Dockerfile.api` build to CI; merge the workflows; move raw benchmark data to a Release | Update links in the same PR |
| O9 | Generic AI benchmarks | Tool-calling and multi-step QA test sets (BFCL, HotpotQA) that the app doesn't use | Keep only after Phase 2 adds tool calling; otherwise retire | Low |

## 4. Production AI issues

The app has six major problems, mostly around speed and measurement. Answers don't really stream, only two can run at once, nothing records cost, and the retrieval and evals don't fit the product.

| # | Problem | Where | Status |
|---|---|---|---|
| A1 | **Streaming isn't real.** The whole answer arrives as one piece, so users wait up to about 5 s for the first words | `azure_advisory.py` | Open |
| A2 | **Only 2 answers could run at once per server**, because the Azure client read K2's setting | `azure_advisory.py` | **Fixed:** now uses `AZURE_MAX_CONCURRENCY` (8) |
| A3 | **Rule search misses common questions.** An Arabic "arrived warm, can we accept?" and "yogurt in Dubai" both found only the one rule that is always included. All of one country's rules are only about 6,000 tokens | `compliance_qa.py:166` | Open |
| A4 | **Nothing records cost.** No tokens, cost, latency or model per answer, and no alerts | `azure_advisory.py`, `logbook.py` | **Partly fixed:** tokens, latency and model are now logged with KQL queries; no alerts or cost figure yet |
| A5 | **Evals test the wrong things.** Generic benchmarks; the only app test checks whether cited rule IDs exist, and the human safety review is empty | `evals/agentic/` | Open |
| A6 | **No feedback loop.** Answers marked "needs review" are never read by anything | `routes/compliance.py` | Open (solved by human review in §5) |

Minor issues:

- Content Safety is configured but unused.
- Retries ignore the provider's wait signal.
- There is no spend limit.
- Saved answers are kept forever.

## 5. Multi-agent system with human approval

### 5.1 Principles

1. **The rules decide; the agents investigate and draft; people approve.** Only `rules_engine.label` produces a shipment outcome. No agent can release or reject food.
2. **Code supervises; AI does the specialist work.** The supervisor is a deterministic state machine, not a model, so routing between agents is cheap, testable and auditable.
3. **Agents share one case record and never message each other directly.** Every read and write goes through the supervisor and is logged.
4. **People can stop every risky step.** Human checkpoints are part of the workflow, not an afterthought.
5. **Everything has a limit.** Steps, model calls, tokens and time are capped per agent and per case.

### 5.2 Agents

| Agent | Kind | Job | Tools it can use | Model tier |
|---|---|---|---|---|
| **Supervisor** | Code | Moves the case through its stages, starts agents, enforces limits, opens human checkpoints | All agents; case record | None |
| **Intake agent** | AI | Reads logger CSV, QC forms (OCR), chat and voice notes into structured readings; reads them back to score confidence | `parse_evidence`, `read_back_check` | Fast |
| **Assessment agent** | Code | Runs the rules engine and what-if projections. Its result is locked and cannot be changed by any AI | `run_rules`, `what_if` | None |
| **Regulation agent** | AI | Loads the country's full rule set and law profile, and picks the rules and clauses that apply | `get_rules`, `get_country_law` | Fast (strong for Arabic or risk signals) |
| **Evidence-gap agent** | AI | Compares the evidence with what the rules require and writes up to 3 precise questions for the officer | `list_required_evidence` | Fast |
| **Drafting agent** | AI | Writes the decision memo in English and Arabic, citing only supplied rules, with the outcome filled in by code | `draft_memo`, `draft_report` | Strong |
| **Verifier agent** | AI + code | Checks that cited IDs exist (code), judges each claim against the rule text (AI), and confirms the memo's outcome equals the rules result (code) | `check_identifiers`, `judge_claims`, `outcome_lock` | Strong |
| **QA officer** | Human | Confirms uncertain evidence, answers questions, approves, returns or overrides with a reason | Case page | — |
| **Senior QA** | Human | Second sign-off for reject or hold outcomes, verifier disagreements and overrides | Case page | — |

The existing model router chooses the fast or strong model for each AI step, with one fallback if a model fails. A fast-model draft that fails verification is escalated to the strong model once.

### 5.3 Workflow and human checkpoints

```mermaid
flowchart TD
  A[Officer uploads case] --> S{{Supervisor}}
  S --> I[Intake agent<br/>parse each file in parallel]
  I -->|confidence low| H1[/H1 Officer confirms readings/]
  H1 --> S
  I -->|confidence ok| AS[Assessment agent<br/>rules engine + what-if]
  AS --> P1[Regulation agent]
  AS --> P2[Evidence-gap agent]
  P2 -->|missing evidence| H2[/H2 Officer answers ≤3 questions/]
  H2 --> I
  P1 --> D[Drafting agent]
  P2 -->|complete| D
  D --> V[Verifier agent]
  V -->|fails once| D
  V -->|fails twice| H4[/H4 Senior QA review/]
  V -->|passes| H3[/H3 Officer approves, returns or overrides/]
  H3 -->|reject, hold or override| H4
  H3 -->|approve accept| DONE[Signed memo + PDF + audit]
  H4 --> DONE
```

| Checkpoint | When it opens | Who | What they can do | If nobody answers |
|---|---|---|---|---|
| **H1 Confirm evidence** | A parsed field's read-back confidence is below 0.8, or files disagree | Officer | Confirm or correct the values | Case waits; reminder after 4 h |
| **H2 Missing evidence** | Required evidence is absent | Officer | Upload, answer, or mark "not available" | Waits; after 24 h the outcome stays "insufficient data" |
| **H3 Approve** | Always, before anything is final | Officer | Approve, return with a comment, or override with a reason | Never auto-approves |
| **H4 Second sign-off** | Reject or hold outcome, an override, or the verifier failing twice | Senior QA | Confirm, change with a reason, or send back | Escalates to the duty manager after 8 h |

Every human action records who acted, when, what changed and why. Overrides and returns feed the evaluation set, so the system learns where it was wrong.

### 5.4 Case stages

```
created → intake → [H1] → assessed → researching → [H2] → drafting → verifying
        → awaiting_approval [H3] → (awaiting_second_signoff [H4]) → approved | returned
any stage → failed (limit, provider or validation error; the case goes to a person)
```

Each stage change is saved in MongoDB, so a case can wait days for a person and resume on any server.

### 5.5 Limits per case

| Limit | Value |
|---|---|
| AI agent runs | 8 |
| Model calls per agent | 3 |
| Officer questions | 3 |
| Tokens | 25,000 |
| Machine time (excluding waiting for people) | 60 s |
| Draft–verify rounds | 2 |

When a limit is reached, the case moves to a person with the reason. It never silently returns a weaker answer.

### 5.6 Safety

- **Untrusted text:** uploaded files, notes and scenario fields go into marked data blocks, never into instructions or the trusted assessment. This also fixes V4.
- **Restricted tools:** each agent can use only the tools in its row above. No tool sends anything outside the app, browses the web or runs code.
- **Locked outcome:** the memo's outcome is copied by code from the Assessment agent. A mismatch is a hard failure.
- **Access:** new permissions `approve:cases` and `signoff:cases`, separate from `ask:compliance`.

### 5.7 Data and API

`cases` collection, one document per case:

- `state`, `actor`, `jurisdiction`, `product`;
- `evidence[]` (files, parsed values, confidence);
- `assessment` (locked);
- `agent_runs[]` (agent, model, tier, route reasons, tokens, latency, result);
- `questions[]`;
- `draft` (memo, citations, judge verdicts);
- `human_actions[]` (who, what, why, when);
- `final`.

Saved prompts and answers get a retention period agreed with the customer.

| Method | Path | Permission |
|---|---|---|
| POST | `/cases` | `ask:compliance` |
| GET | `/cases/{id}`, `/cases/{id}/events` (SSE) | Owner or `read:operations` |
| POST | `/cases/{id}/confirm-evidence`, `/answer` | Owner |
| POST | `/cases/{id}/approve`, `/return`, `/override` | `approve:cases` |
| POST | `/cases/{id}/signoff` | `signoff:cases` |
| GET | `/review-queue` | `approve:cases` |

The `/review-queue` endpoint lists cases waiting on a person, including advice answers marked "needs review" (this fixes A6).

### 5.8 Monitoring, speed and cost

- One trace per case and one span per agent run: model, tier, tokens (including cached), time, result.
- **Machine-side measures:** cost per case, time to first draft, verifier failure rate, escalation and fallback rate.
- **Human-side measures:** time waiting for people, approval and override rate per checkpoint.
- **Targets for a pilot:**
  - first draft in under 45 s of machine time;
  - 95% of agent runs within 10 s;
  - under 25,000 tokens per case;
  - under 1% failed cases;
  - override rate tracked weekly.
- **Speed:** the Intake agent parses files in parallel, and the Regulation and Evidence-gap agents run in parallel. A shared prompt start lets Azure prompt caching cut cost and time.

### 5.9 Evaluation

- **Per agent:**
  - Intake: field accuracy against the source files.
  - Regulation: whether it picked the right rules.
  - Drafting: whether every claim is supported by a rule.
  - Verifier: whether it catches seeded errors.
- **Whole-case path checks:**
  - the rules ran before any conclusion;
  - the agent asked rather than guessed;
  - it never suggested a release;
  - it stayed within limits;
  - every required checkpoint opened.
- **Human-in-the-loop measures:** agreement with reviewers, override reasons, and time saved compared with a manual baseline.
- **Test sets:** 60-question English/Arabic advice set (Phase 1), the existing 250-case domain set, and 50 scripted cases. They run in CI on every prompt, model or agent change.

### 5.10 Why multi-agent, and what it costs

Separate agents give each step its own small prompt, tool list, model and test set. That makes failures easier to find and fix, and lets cheap models do most of the work.

The costs:

- more model calls per case (about 4–6 instead of 1);
- more moving parts;
- extra waiting at human checkpoints.

The code supervisor, the shared case record and the hard limits keep that cost bounded. A team of AI agents talking freely to each other would not.

Not planned:

- AI making release decisions.
- An AI supervisor.
- Agents messaging each other directly.
- Vector search over 85 rules.
- Browsing or any tool that acts outside the app.

## 6. Master plan

### Phase 1: Fix and simplify (about 2–3 weeks)

| # | Work | Closes | Done when |
|---|---|---|---|
| 1.1 | Lock down the truck ID and keep client text out of the trusted block | V4 | An injection test cannot fake a decision |
| 1.2 | Export checks citations against the same rules the answer used | V1 | 200/200 LiveOps scenarios agree on screen and in the PDF |
| 1.3 | PDF handles long answers | V2 | A 2,048-token answer exports |
| 1.4 | Per-user limiter that counts only accepted requests, plus a daily token budget | V5 | Rejected requests don't count; the budget alert fires in a test |
| 1.5 | Split settings and move the research pipeline out | V3, O1 | `/health` passes with only the API's own settings |
| 1.6 | One shared database client and cached readiness | V6 | `/ready` opens no new connection |
| 1.7 | Health checks, Azure alerts, uptime test | V10, V11, A4 | Alerts for latency, errors, 429s and spend exist in Azure |
| 1.8 | Build `Dockerfile.api` in CI; deploy at 0% traffic, check, then switch, with automatic undo | V7, V8 | A failed `/ready` leaves the old version live |
| 1.9 | Arabic labels, phone layout, Ask label, readable chart | V9, V28–V30 | A browser check in English and Arabic on desktop and phone passes |
| 1.10 | Real streaming through the router | A1 | First words within 1.5 s for 95% of answers |
| 1.11 | Send the country's full rule set with a cached prompt start | A3 | The Arabic and Dubai probes cite the right rules |
| 1.12 | Claim judge on advice answers | A5 | At least 80% agreement with 2 human reviewers on 40 answers |
| 1.13 | 60-question English/Arabic advice test set in CI | A5 | CI fails on a seeded regression |
| 1.14 | Remove leftovers and unused code; one shared streaming runner | O2–O4, O7–O8 | Line count and CI time recorded before and after |
| 1.15 | Create the strong Azure deployment and measure the router | Router | Model mix, cost and quality recorded |

**Exit gate:** all of the following are true.

- All 14 majors are closed.
- Ship QA scores 80 or more.
- There is no unsafe release answer in any test set.
- Owner decisions on Auth0 (O5) are recorded.

### Phase 2: Multi-agent case system with human approval (about 4–5 weeks)

| # | Work | Done when |
|---|---|---|
| 2.1 | Case record, stages and saving/resuming | Every stage change and a resume are tested |
| 2.2 | Code supervisor with limits and checkpoint handling | A limit overrun sends the case to a person with a reason |
| 2.3 | Tool registry with per-agent permissions | An agent calling a tool outside its list is refused and logged |
| 2.4 | Intake agent with read-back confidence and H1 | Field accuracy at least 95% on fixtures; low confidence always opens H1 |
| 2.5 | Assessment agent (code) with the locked outcome | No path lets an AI change the outcome |
| 2.6 | Regulation and Evidence-gap agents running in parallel, with H2 | Right rules selected in at least 90% of 50 cases; missing evidence always asked |
| 2.7 | Drafting and Verifier agents, with one redraft then H4 | No unsupported claim reaches H3 unflagged |
| 2.8 | H3/H4 approval, return, override, sign-off and permissions | Permission tests pass for officer, senior QA and operator |
| 2.9 | `/cases` API, live updates and `/review-queue` (closes A6) | API contract tests pass |
| 2.10 | English/Arabic case page: timeline, questions, draft, approve, override | Playwright journeys on desktop and phone pass |
| 2.11 | Per-agent traces, cost-per-case and human-time dashboards | All §5.8 measures visible |
| 2.12 | Per-agent and whole-case path evals in CI | 50 cases pass, 0 unsafe paths |
| 2.13 | Synthetic pilot with 2 domain reviewers | Reviewer agreement and time saved against manual recorded |

**Exit gate:** all of the following are true.

- 0 unsafe paths.
- Reviewers agree in at least 90% of cases.
- Cost and speed are within targets.
- Every final decision has a named human approver.

### Phase 3 and later

- **Live monitoring:** sensor alerts automatically open a case, with what-if warnings.
- **Learning loop:** overrides and returns turn into new test cases weekly.
- **Customer isolation and real sensor ingestion,** before a paid pilot.
