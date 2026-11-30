# How This App Works

This document explains, in plain language and in order, what this codebase actually does — from a raw temperature reading to a trained AI model, and from a browser click to the answer that comes back. It's based on a direct read of the code, not the marketing copy.

## 1. The one-sentence version

This is a system that decides what to do with a cold-chain food shipment (accept it, hold it for QA, or reject it) using **hard-coded regulatory rules**, then uses that trustworthy decision-making as the training data to teach an AI model to do the same reasoning — and separately, exposes that same rules logic through a web dashboard and chatbot so a compliance officer can query it directly today, without waiting for a trained model.

There are two things living in one repository:

1. **A batch pipeline** that manufactures a labeled training dataset for fine-tuning an AI model on GCC (Gulf Cooperation Council) cold-chain food-safety compliance, and submits that fine-tuning job to Azure.
2. **A web product** (FastAPI backend + React dashboard) that lets a human use the same rules engine and law citations interactively right now — run a simulation, ask a free-text compliance question, or watch a live "truck scenario" get narrated.

Both share the exact same core: a deterministic Python function that reads temperature data and GCC food law, and returns a decision. Nothing upstream of that function is allowed to invent the decision — not a prompt, not a model, not this app.

## 2. The non-negotiable rule everything else follows

Read `cold_chain/domain/rules_engine.py` and one design decision explains most of the rest of the codebase: **the disposition label (accept / hold / reject) is computed by a plain Python function (`label()`), never by an LLM.**

```python
Disposition = Literal["accept", "hold_for_qa", "reject", "expedite_sale", "insufficient_data"]
```

`label()` takes a `WorldState` (a product, a series of temperature readings, how long since production, whether the sensor is known-faulty, etc.) and returns a `Label` — a disposition plus a rule ID (like `R030_excursion_over_reject`) that cites exactly which check fired. The thresholds it checks against (how many minutes above the safe temperature band before a shipment must be rejected, how many days of shelf life remain, etc.) are not hardcoded numbers picked by a developer — they're pulled from `guardrails.temperature_bands()`, which is itself compiled from GSO 150-1 / GSO 150-2 (the regional food-safety standards) and six country-specific food-law files in `gcc_food_law_json/`.

A few concrete rules baked into this function, because they show what "grounded" actually means here:
- `expedite_sale` exists as a word the system recognizes, but the rules engine **never emits it** — GCC-EDGE-015 says commercial pressure never converts a temperature excursion into a release, so every code path that might have reached "sell it off fast" is rerouted to `hold_for_qa` instead.
- A frozen product that rises above its refreeze-flag temperature is rejected outright (`R011_partial_thaw`), even if it drops back into range later — a partial thaw is treated as a stronger negative signal than the excursion itself.
- A sensor fault (`sensor_fault=True`) is never treated as a product problem — it routes to `hold_for_qa` for a human to check the equipment, not to `reject`.
- If more than 2% of a shipment's readings are physically-impossible sentinel values, that alone forces `hold_for_qa`, regardless of what the clean readings say.

Every one of the roughly a dozen decision branches in `label()` cites a rule ID and, ultimately, a real regulatory clause. That traceability is the entire point of the project.

## 3. Face #1 — the training-data pipeline (batch, CLI-driven)

This is a **wave-based batch job**, not a live server. One "wave" is one pass through a five-stage loop, run from the command line (`python -m cold_chain.runner <stage> --wave N`) or triggered as a background job over HTTP (`POST /waves/{n}/plan`, etc., polled via `/jobs/{id}`):

```
plan → generate → gate-a → train → gate-b
```

### Stage 1 — `plan`
`cold_chain/domain/curriculum.py` decides, for the wave about to run, how many records of each product/fault-mode/artifact-type/jurisdiction combination to generate. It's described as "loop engineering": the plan is a pure function of `CURRICULUM.md` plus the logs from every prior wave — same inputs always produce the same plan. A deterministic scorer weights three things (record count so far, F1 score from Gate B, and data staleness) to decide what the corpus needs more of; the only place an LLM (the Azure judge model) gets involved in planning is to *write the human-readable rationale* explaining the numbers — it cannot change them. The result is `plan.json`.

### Stage 2 — `generate`
For every cell in the plan, `cold_chain/domain/simulate.py` does the actual manufacturing, per record:
1. **Synthesize physics.** `synthesize()` builds a `WorldState`: a seeded-random 24-hour series of 96 temperature readings (15-minute intervals) shaped like one of five fault modes — `in_spec`, `door_open` (a warm spike then recovery), `compressor_fail` (a one-directional drift), `setpoint_drift` (slow creeping bias), or `sensor_artifact` (a stuck, spiking, or disconnected sensor). This is the ground truth.
2. **Label it.** That `WorldState` is handed straight to `rules_engine.label()` — the disposition exists *before* any text does.
3. **Render an artifact.** Only now does an LLM (Azure OpenAI, `gpt-5.4-mini`) get involved, and only to write a realistic field document — a raw datalogger CSV dump, an informal chat message, OCR'd text from a handwritten QC form, or a voice-note transcript — describing the observed data. The render prompt explicitly **strips the disposition field out** and instructs the model never to use words like accept/reject/hold: the artifact reports what was observed, never what should be done about it. This is what stops the training corpus from teaching a model to parrot decisions instead of reasoning about evidence.
4. **Screen it.** A second, cheap LLM call (`simulate.screener_prompt`) checks the rendered text for two things: is it internally consistent, and did it accidentally leak a decision anyway. A regex-based check in `guardrails.check_artifact_text` runs as an independent second line of defense against the same leakage.
5. **Round-trip extract.** A third LLM call tries to extract the structured fields back out of the rendered artifact (e.g., pull the temperature series back out of the chat message) — if extraction doesn't recover something close to the original `WorldState`, that's a data-quality defect, not a model problem, since the ground truth is known.
6. Every record is written to the `generation_log` Mongo collection with a full provenance envelope: which wave, which rules-engine version (`RULES_VERSION`, a hash of the rules engine's own source code), which prompt template hash, which model.

### Stage 3 — `gate-a`
`cold_chain/domain/gates.py` defines ten hard thresholds a wave's data must clear before it's allowed anywhere near training — schema validity ≥99.5%, round-trip recovery ≥95%, near-duplicate rate ≤3%, a leakage probe (a classifier trained to detect if disposition words snuck into text) accuracy ≤70%, and so on. **If Gate A fails, the runner halts (exit code 2) and writes a human-readable decision note to Mongo.** No wave's data reaches training without passing this gate; there is no override.

### Stage 4 — `train`
`cold_chain/adapters/training.py`'s `FoundryTrainingSubmitter` submits a managed supervised fine-tuning (SFT) job to Azure ML / Foundry, tagging the job with the rules-engine SHA and dataset hash so every trained checkpoint can be traced back to the exact rules version and data that produced it. A `preflight_check()` verifies the Foundry project, compute cluster, base model, training region, and export file all exist before submitting anything.

### Stage 5 — `gate-b`
After training, the new student model is evaluated on a sealed holdout set. By default this runs **agentically** (`cold_chain/adapters/agentic_eval.py`'s `AutoGateB`) — the Azure judge model scores the student's predictions with self-consistency voting, no human file required — against thresholds like abstention precision ≥85%, cross-jurisdiction F1 delta ≤5% (making sure the model isn't quietly worse for one of the six GCC countries), and an adversarial-gap check. A `--results` flag exists to fall back to a human-sealed-eval path instead, for teams that want a periodic human sign-off.

The KPI scoring in `cold_chain/domain/kpi.py` turns all of these raw Gate A/B metrics into a 0–10 scorecard per metric plus an overall summary, which is what the dashboard's KPI view actually renders.

## 4. Face #2 — the web product (FastAPI + React, live today)

`cold_chain/api/app.py` wires up a FastAPI app with these route groups, all backed by the exact same domain logic described above — nothing here re-implements the rules:

| Route prefix | What it's for |
|---|---|
| `/health`, `/ready` | Liveness and Mongo-readiness probes |
| `/simulate` | Deterministic single-shot demo: pick a product/fault/jurisdiction, get back the synthesized readings, the rules-engine disposition, and a preview artifact — no LLM, no Mongo |
| `/waves/{n}/...` | Trigger and read the batch pipeline stages described above, as background jobs |
| `/jobs/{id}` | Poll a background job's status |
| `/ledger`, `/coverage` | Read the training ledger / corpus coverage matrix |
| `/compliance/ask` | The Ask chat (below) |
| `/liveops/scenario`, `/liveops/narrate` | LiveOps (below) |
| `/export/decision-trace.pdf` | Branded PDF export, shared by Ask and LiveOps |

The React frontend (`frontend/`) turns these into pages: Landing, **Simulation**, **Ask**, Dashboard, Pipeline, Guide, and Jobs, bilingual English/Arabic.

### The Simulation page (`/simulate`)
The most direct demonstration of the whole system: you pick a product and a fault mode, `cold_chain/api/simulation.py` calls the exact same `simulate.synthesize()` → `rules_engine.label()` pair the batch pipeline uses, and you see the disposition and its rule ID immediately, deterministically, with no network call to any AI model at all.

### The Ask page (`/compliance/ask`) — free-text compliance Q&A
This is the feature built to answer "can I ask this system a question in plain English." It is deliberately **not** a general chatbot. `cold_chain/domain/compliance_qa.py` explains why in its own docstring: a free-form "ask anything" chat breaks the no-LLM-decides discipline unless it's re-imposed here. So the flow is:
1. **Retrieve.** Your question is scored against the guardrail pack and the relevant country's law citations by keyword/jurisdiction/product overlap (not embeddings — there's no vector index in this repo) to find the actually-relevant rules and citations. If nothing relevant is retrieved, that's recorded and surfaced.
2. **4-step reasoning chain, streamed live over Server-Sent Events:** Intent Extraction & Law Anchoring → Constraint & Variable Mapping → Strategic Counterfactual Analysis → Final Recommendation Synthesis. Each step is a real, independent call to K2-Think-v2 (an external LLM, `K2_API_KEY`), grounded only in what was actually retrieved in step 1 — the model is explicitly instructed to say a clause isn't in the loaded pack rather than invent a plausible-sounding one.
3. **Citation check.** After the model answers, `evaluate_citations()` cross-checks every rule ID the model claims to have cited against what was actually retrieved, and flags anything it invented.
4. Every exchange (question, retrieved context, all four steps, the final answer, the citation check) is written to the `qa_log` Mongo collection as an audit trail.
5. You can export the whole reasoning trace as a branded PDF (`/export/decision-trace.pdf`).

If `K2_API_KEY` isn't configured, this endpoint returns a clean 503 rather than crashing — the rest of the API is unaffected.

### LiveOps (`/liveops/scenario`, `/liveops/narrate`)
Answers a different question than Ask: not "is this documented reading a violation" but "here's a random live-feeling truck situation right now — narrate what happened, what the problem is, and the GSO-aligned action." `cold_chain/domain/liveops.py` reuses the *identical* `simulate.synthesize()` → `rules_engine.label()` pipeline to build the scenario's ground truth before any model call happens — the physics and disposition are deterministic here too, only the narration prose comes from K2. Scenario generation sits behind a small interface (`ScenarioSource`) so a future real Azure IoT Hub device-telemetry feed could be swapped in for the synthetic one without touching the narration code — that integration doesn't exist yet, and the code says so explicitly rather than faking it.

## 5. Data and where it lives

MongoDB Atlas (`MONGODB_URI`) holds: `ledger` (training data provenance), `coverage_state`, `generation_log`, `wave_artifacts`, `decisions` (gate halt reasons), `live_logs` (30-day TTL), and `qa_log` (every Ask/LiveOps exchange, tagged by `kind`). A separate golden-set database exists with no grant given to the pipeline's own credentials, so an automated process can never read the sealed evaluation set it's being judged against.

`gcc_food_law_json/` and `guardrails/` are static, version-controlled reference data shipped in the repo — six country food-law profiles plus an 85-rule guardrail pack (25 base rules + 10 per country × 6 countries), mined from a real failure sample and the law profiles. `knowledge_base.py` and `guardrails.py` are the only two modules that ever read those files directly.

## 6. Deployment topology

- **API**: Azure Container Apps, built from `Dockerfile.api`, no server-side rendering — pure FastAPI.
- **UI**: Azure Static Web Apps, built from `frontend/` with Vite, talking to the API's public URL via CORS.
- **Batch pipeline**: a separate Azure Container Apps *Job* (not the HTTP container), built from the plain `Dockerfile`, for the wave-by-wave corpus generation described in section 3.
- **MongoDB Atlas**: the single source of truth for everything generated at runtime.
- **Azure OpenAI**: `gpt-5.4-mini`, used for rendering, screening, extraction, and judging in the batch pipeline (AAD-authenticated, no API key).
- **K2-Think-v2**: a separate external LLM used only by Ask and LiveOps narration, API-key authenticated, entirely optional — its absence degrades those two features to a clean 503, nothing else.

## 7. The idea to hold onto

If you remember one thing about this codebase: **the AI never decides.** A plain, versioned, hashed Python function decides, citing a real regulatory clause every time. Every LLM in the system — whether it's rendering a fake chat message for training data, narrating a live scenario, or answering a free-text question — is handed that decision (or the law it would be based on) as a fact to work from, and is explicitly told what it's not allowed to invent. The web app and the training pipeline are two different ways of putting that same decision engine in front of a human or a model; neither one is allowed to route around it.
