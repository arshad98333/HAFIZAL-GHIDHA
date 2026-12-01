# Production engineering review: HAFIZAL-GHIDHA

Reviewed 30 November 2026. This report records the source-code and offline behavior review before hardening, at commit 62c772c plus the working tree. See [Production hardening](PRODUCTION_HARDENING.md) for subsequent changes and validation. The review does not certify the deployed service or GCC food-law compliance. No production services, cloud accounts, paid model endpoints, or live databases were exercised.

**Assessment:** a useful deterministic cold-chain simulator and a synthetic-data research prototype, with a web demonstration layered on top. It is not yet an end-to-end trained compliance system. Complexity is concentrated in model orchestration, scoring, and operational wrappers while important correctness and execution contracts remain incomplete.

## 1. What the project actually does, step by step

### A. Shared decision engine

1. Load repository JSON containing GCC guardrails and six national food-law profiles.
2. Build specifications for four product groups: seafood, eggs, chilled dairy, and frozen goods.
3. Accept an internal WorldState containing temperatures, sampling interval, age, sensor status, and missing-data flags.
4. Count temperature excursions; check missing readings, sentinel values, expiry, thawing, sensor faults, and remaining shelf life in a fixed priority order.
5. Return accept, hold_for_qa, reject, or insufficient_data, plus an internal rule identifier and supporting measurements. expedite_sale remains in the type vocabulary but is not emitted.

Evidence: [rules_engine.py](../cold_chain/domain/rules_engine.py), especially lines 61, 114, and 141.

**Important limitation:** temperature-band data comes from the JSON pack, but excursion durations and shelf-life values are hard-coded defaults. The source explicitly says these still need expert sign-off (lines 25–29). WorldState has no jurisdiction field; the deterministic label is not a six-country legal evaluation. National profiles support citations/context elsewhere. Reproducible labels are not automatically legally validated labels.

### B. Browser simulation

1. User selects product, fault, country, artifact type, and seed.
2. React calls POST /simulate.
3. Python generates 96 synthetic temperature readings at 15-minute intervals.
4. The decision engine labels the generated scenario.
5. The API returns temperatures, decision, rule, and a preview document to the UI.

This path needs neither an LLM nor MongoDB. It is the clearest working vertical slice. It does not ingest a real logger file. See [simulation.py](../cold_chain/api/simulation.py:63).

### C. Synthetic training-data pipeline

1. **Plan:** allocate a wave across product/fault combinations, using accumulated coverage, previous F1, and staleness. Default target is 663 records per wave, over eight waves. Country and artifact shares are balanced separately. An optional Azure model call adds prose to the numerical plan.
2. **Generate physics:** simulate a shipment, including faults or deliberately missing information.
3. **Label:** compute the disposition with Python before rendering any text.
4. **Render:** ask Azure OpenAI to describe the observations as logger CSV, chat, QC-form text, or a voice-note transcript. These are synthetic text formats; actual OCR and speech recognition are not implemented here.
5. **Screen:** run optional content safety, an LLM consistency/leakage screen, and deterministic text checks.
6. **Extract:** ask an LLM to recover structured fields; validate JSON and compare temperature extrema with the source.
7. **Persist:** buffer attempted records and write their outcomes and provenance to MongoDB.
8. **Gate A:** compute dataset metrics, embedding similarity, a text classifier leakage probe, and model-reviewed qualitative scores. The intended behavior is to halt on failed gates.
9. **Export:** a separate script writes kept MongoDB records to JSONL.
10. **Train:** check local prerequisites and submit an Azure ML command job. The submitted Python entry point currently only reads the export, prints counts/configuration, and returns success. It does not train or save a model.
11. **Gate B:** query a separately configured student endpoint on selected generated records, score disposition predictions, ask the judge model about qualitative properties, and update the ledger. A human-results JSON path also exists.

The student endpoint is separately configured; the code does not establish an automatic train → completed checkpoint → deployed endpoint → evaluated checkpoint chain. The default automated holdout is sampled from generation_log, not an independently sealed human golden set.

Evidence: [runner.py](../cold_chain/cli/runner.py), [curriculum.py](../cold_chain/domain/curriculum.py), [training adapter](../cold_chain/adapters/training.py), [training entry point](../training/sft.py), [export script](../scripts/export_wave.py).

### D. Ask chat

1. Receive a question and optional country/product selections.
2. Retrieve rules using English keyword overlap and selected context; there is no vector database in this path.
3. Make four sequential K2 model calls: intent, constraints, counterfactuals, and final recommendation. Each later call includes earlier outputs.
4. Stream the prose through server-sent events.
5. Check whether recognized rule IDs and GSO standard numbers exist in the configured lookup sets.
6. Return the answer and citation-check result; attempt to save the exchange in MongoDB.

**This path never runs rules_engine.label on the user's scenario.** Its disposition-style recommendation is model-generated. Prompt instructions and citation identifier checks do not enforce the deterministic-decision claim.

Evidence: [compliance route](../cold_chain/api/routes/compliance.py:58), [prompt chain](../cold_chain/domain/compliance_qa.py:326).

### E. LiveOps

1. Generate a random synthetic truck scenario and compute its label.
2. Return the scenario to the browser.
3. The browser posts the full scenario back for narration.
4. Run three sequential K2 calls: what happened, the problem, and the solution.
5. Stream the answer, check citation identifiers, and attempt to log it.

There is no live fleet telemetry integration. AzureIoTHubScenarioSource explicitly raises NotImplementedError. More seriously, narration trusts the disposition and rule ID posted by the browser instead of recomputing them.

Evidence: [LiveOps source](../cold_chain/domain/liveops.py:194), [request reconstruction](../cold_chain/api/routes/liveops.py:49).

### F. Actual user interface

The registered pages are Landing, Simulation, Ask, and LiveOps. README references to Dashboard, Pipeline, Guide, and Jobs pages do not match the current router; unmatched URLs redirect to Landing. Backend wave/job routes still exist. The UI has English/Arabic localization, while the corpus is currently English-only and chat retrieval tokenizes only Latin letters.

Evidence: [App.tsx](../frontend/src/App.tsx), [tokenizer](../cold_chain/domain/compliance_qa.py:131). Arabic retrieval quality was not evaluated with a live model.

## 2. Where it is overengineered

These are simplification recommendations, distinct from the correctness defects below. No timing, token-cost, or quality superiority of a replacement was measured in this review.

| Priority | Complexity | Why its current value is unproven | Simpler approach |
|---|---|---|---|
| High | Four mandatory Ask calls and three mandatory LiveOps calls | Repeated context, accumulated generated prose, more latency and failure points. No benchmark shows these stages outperform a simpler baseline. They do not enforce the central decision invariant. | For structured scenarios: validate facts → run Python rules → one explanation call. For general legal questions: one grounded answer with explicit evidence/missing-information fields. Add extra stages only when an evaluation justifies them. |
| High | Five-vote model review board and automated gatekeeper | Same model family/deployment generates, screens, extracts, and judges; repeated sampling does not create independent regulatory evidence. The vote quorum and agreement semantics are also defective. | Exact checks for measurable fields; a small independently reviewed benchmark; one calibrated qualitative judge where useful; escalation for uncertain samples. |
| High | Eight-wave adaptive curriculum, top-up rounds, fairness deltas, ratchets, 12 KPI scores | Considerable machinery precedes a functioning training loop or a demonstrated model baseline. Scores can obscure failures in the underlying measurements. | Begin with one fixed, reproducible dataset, a shared train/eval split, a real trainer, and a compact evaluation report. Introduce adaptive scheduling when it improves an established baseline. |
| Medium | Ports/fakes architecture that production does not consume | Production functions type and call concrete adapters. Port methods differ from real adapter methods; fake tests can pass without exercising real integration contracts. | Either align a few real injected interfaces and test adapter conformance, or remove unused protocols. Keep the domain/adapter separation itself. |
| Medium | Separate API and CLI orchestration plus a custom background-job manager | API imports stage code out of the CLI and reimplements lifecycle logic. Existing cloud batch-job infrastructure is not used by the HTTP job manager. | Shared application functions called by a thin CLI and thin API. Keep pipeline execution CLI-only initially, or dispatch HTTP-triggered work to the existing durable job runtime. |
| Medium | Duplicated Ask/LiveOps streaming loops and future-source scaffolding | Similar retry events, accumulation, completion, citation checks, and audit behavior are maintained twice; the IoT implementation is a placeholder. | One small stream helper or a single explanation flow. Keep an interface only when a real second implementation needs it; document the future IoT mapping outside executable scaffolding. |
| Medium | Multiple run/update/deploy/sync wrappers | Starting the app can pull source and install dependencies; other scripts maintain a second desktop copy. These workflows create operational coupling unrelated to serving requests. | Separate setup, run, update, and deploy. One checkout and one documented command for each task. |
| Low | LLM-written rationale for an already deterministic allocation | Adds an external call for an explanation derivable from the same scores. Failure is already nonfatal, so impact is limited. | Generate a short template explaining the highest deficits and relevant scores. |

Sources: [Ask stages](../cold_chain/domain/compliance_qa.py:301), [LiveOps narration](../cold_chain/api/routes/liveops.py:114), [judge voting](../cold_chain/adapters/agentic_eval.py:83), [curriculum](../cold_chain/domain/curriculum.py:45), [KPI scoring](../cold_chain/domain/kpi.py), [ports](../cold_chain/ports.py), [API orchestration](../cold_chain/api/pipeline.py), [job manager](../cold_chain/api/jobs.py), [run-backend](../run-backend.ps1), [sync workflow](../scripts/sync-desktop-folder.ps1).

**Cost implication:** changing four Ask calls to one reduces call count by 75%; three narration calls to one reduces it by about 67%. These are call-count reductions, not measured token-cost or latency savings. Generation already makes up to three completion calls per successful attempt before qualitative judging and embeddings. Five votes add five calls per judged property. This warrants measurement, not an assumption that more calls mean more reliability.

## 3. Production blockers and concrete evidence

### P1: Full-wave generation fails before model execution

The default generation buffer increases an allocation to 130%, but language and artifact lists are expanded only to the original count. The loop then indexes beyond their lengths. Only the jurisdiction list is extended.

Offline reproduction: a ten-record allocation with attempt_buffer=1.3 raises **IndexError: list index out of range**. A limited smoke run uses another request-building path, which explains why it can miss this defect.

Sources: [allocation expansion](../cold_chain/cli/runner.py:96), [buffer default](../cold_chain/cli/runner.py:134).

Fix: rebalance every split to the attempted count, and exercise the actual unrestricted generation path. Top-up rounds also reuse seed positions for the same wave/cell; use stable unique attempt identifiers rather than replaying initial requests.

### P1: The training stage does not train

The entry point prints configuration and returns zero on the non-dry-run path. There is no optimizer, training API invocation, model save, or artifact validation in that entry point. Both Dockerfiles omit the training directory. Preflight checks strings/module/file presence rather than proving the configured cloud workspace, compute, environment, and model are usable; submission uses MLClient.from_config rather than the validated project endpoint.

Sources: [training entry](../training/sft.py:23), [successful no-op exit](../training/sft.py:53), [submitter](../cold_chain/adapters/training.py:76), [batch image](../Dockerfile), [API image](../Dockerfile.api).

Fix: fail explicitly until a real training implementation exists; package it, provide a valid training dataset artifact, and require a saved checkpoint. Bind subsequent evaluation to that checkpoint identity. An external environment might add capabilities, but none was demonstrated here.

### P1: Model recommendations bypass the claimed deterministic authority

Ask asks the final model to produce a disposition-style conclusion without executing label(). LiveOps accepts the client's disposition, rule ID, thresholds, and derived measurements and tells the model these are deterministic ground truth.

Sources: [Ask synthesis instruction](../cold_chain/domain/compliance_qa.py:379), [Ask handler](../cold_chain/api/routes/compliance.py:58), [LiveOps input trust](../cold_chain/api/routes/liveops.py:65).

Fix: compute decisions from validated server-side facts. Recompute LiveOps decisions on narration or resolve a server-owned scenario identifier. Keep general legal Q&A clearly separate from a computed shipment decision.

### P1: A perfect round-trip score can lose the information that determines the label

The check compares product and temperature minimum/maximum. It does not preserve excursion duration, sampling interval, shelf age, or sensor facts needed to decide disposition.

Offline reproduction with 15-minute seafood readings and age one day:

- 95 readings at 2°C and one at 6°C → accept.
- One reading at 2°C and 95 at 6°C → reject.
- An extraction containing only [2, 6] gets **passed=True, confidence=1.0** for both.

Source: [round-trip check](../cold_chain/cli/runner.py:229).

Fix: validate decision-relevant evidence and recompute the label from the extracted facts. If a narrative legitimately summarizes a series, require sufficient summary fields such as cumulative excursion duration rather than pretending extrema recover the series.

### P1: Evaluation isolation is inconsistent and insufficiently enforced

Gate B selects holdout using SHA-256 of state_id. The training entry counts holdout using the hexadecimal encoding of the first characters of state_id, a different function. It does not actually construct a filtered training dataset. Export includes all kept records.

Offline reproduction on 1,000 deterministic UUID-shaped identifiers: Gate B selected 46; the training counter selected zero. This demonstrates inconsistency on that sample, not an estimate of the mismatch rate for production UUIDs.

Sources: [evaluation split](../cold_chain/cli/runner.py:662), [training counter](../training/sft.py:38), [export](../scripts/export_wave.py).

Fix: assign and persist a split once, export training and evaluation separately, enforce disjoint identifiers, and maintain an independent reviewed benchmark. The full final-wave holdout/different-renderer claim is also not enforced by the generic generation/training paths.

### P1: Quality-gate calculations can mislead operators

1. **Duplicate scoring:** the runner precomputes all embeddings and passes a callback that ignores each artifact bucket. A four-vector example with duplicates only across artifact types produces **1.0** from the runner's callback and **0.0** with correctly aligned bucket embeddings. [Runner callback](../cold_chain/cli/runner.py:500), [stratification](../cold_chain/domain/gates.py:122).
2. **Fill deviation:** the survival-adjusted target depends on the observed kept count. A cell with target=100, attempted=100, kept=0 reports **0.0 deviation**. Other metrics may still halt the wave; this individual signal is invalid as a completeness measure. [Metric](../cold_chain/domain/gates.py:180).
3. **Vote quorum:** four failed judge calls followed by one valid vote produce **agreement=1.0, escalated=False**. Agreement is computed only over surviving votes. No current call site supplies the optional stricter escalation prompt. [Voting](../cold_chain/adapters/agentic_eval.py:98).
4. **Agreement naming:** annotator_kappa is a formula combining model-vote agreement and a leakage rating; it is not Cohen's kappa or independently annotated agreement. [Review output](../cold_chain/adapters/agentic_eval.py:185).
5. **Coverage/performance floors:** insufficient country slices return zero gap, and the first measured wave passes the ratchet without an absolute disposition-F1 floor. Relative consistency does not establish adequate accuracy. [Country gap](../cold_chain/cli/runner.py:727), [ratchet](../cold_chain/domain/gates.py:251).

Fix: repair measurements before adding more scores. Report unmeasured/insufficient-sample states explicitly, require a valid-vote quorum, and set independent absolute accuracy and slice-coverage requirements. A text classifier learning real temperature/expiry evidence is also not by itself proof of label leakage; validate the leakage probe against controlled examples.

### P1: "Citations verified" checks identifiers, not factual support

The following outputs both return all_verified=True in offline checks:

- "Accept this shipment." contains no citation.
- "GSO 150-2 allows all thawed food to be released." attaches a known standard number to an unsupported assertion.

The UI maps all_verified to its green citations-verified badge. The backend does not reject an answer when the citation check fails; overall_status remains succeeded if model calls completed. Streamed content has already been shown before this final check.

Sources: [citation evaluation](../cold_chain/domain/compliance_qa.py:426), [completion handling](../cold_chain/api/routes/compliance.py:122), [UI badge](../frontend/src/pages/AskPage.tsx:469).

Fix: name the current signal accurately ("recognized citation IDs"), require source evidence for material claims, and distinguish absent citations from supported conclusions. Model prose should not acquire a verified decision status from regex matches.

### P1: The repository exposes privileged API operations without application authorization

The app registers plan/generate/train and data-reading routes with no authentication/authorization dependency. CORS is configured broadly, but CORS is not an access-control mechanism. The infrastructure template enables external ingress; no authentication configuration was found in that template. An external deployment gateway could change exposure, but it was not inspected.

Sources: [app](../cold_chain/api/app.py:12), [pipeline routes](../cold_chain/api/routes/pipeline.py:12), [ingress](../infra/web-stack.json:75).

Fix: establish authenticated users and role-based access for training/data administration, request quotas, and bounded concurrency before exposing these operations. Keeping pipeline actions CLI-only is a smaller initial surface.

### P1: HTTP job execution is not reliable across completion, restarts, or replicas

- Jobs and tasks live in process memory; another replica cannot see them and restart loses state. The template permits three replicas.
- A gate returning halted=True is marked succeeded by JobManager.
- API cleanup awaits a cancelled logging task under except Exception, which does not catch asyncio.CancelledError. An offline successful-stage reproduction propagates cancellation instead of returning its result. JobManager also does not catch that cancellation, leaving status running.
- Synchronous route branches return stage payloads through a JobSubmitResponse response model. A mocked default POST /waves/1/preflight returns HTTP 500 due to response validation.

Sources: [job manager](../cold_chain/api/jobs.py:31), [cleanup](../cold_chain/api/pipeline.py:61), [routes](../cold_chain/api/routes/pipeline.py), [replica settings](../infra/web-stack.json:96).

Fix: correct cancellation and response contracts, distinguish halted/failed/cancelled/succeeded, then use durable execution with idempotent stage transitions if HTTP job submission remains a requirement.

### P2: Provenance is extensive but does not identify the full decision/data state

engine_sha hashes only rules_engine.py, excluding the JSON guardrails that influence labels. dataset_hash hashes Gate A metrics rather than training records. Different datasets can therefore receive the same dataset hash. The renderer name is hard-coded in the record envelope despite a configurable deployment. Kept text is truncated to 4,000 characters after validation, so persisted text can differ from the validated artifact.

Sources: [engine hash](../cold_chain/domain/rules_engine.py:206), [dataset hash](../cold_chain/api/pipeline.py:153), [generation envelope and persistence](../cold_chain/cli/runner.py:266).

Fix: hash the actual immutable dataset and relevant rules/configuration; record actual model/deployment identifiers; preserve the complete validated artifact. More metadata fields do not compensate for incomplete identity.

### P2: Dependency and test boundaries do not match the architecture claims

- LogbookPort declares get_wave_artifact/put_wave_artifact, whereas the real adapter uses read_json/write_json. ContentSafetyPort declares screen, whereas production calls is_safe. LLM and training return/signature contracts also differ. No production consumers import these protocols.
- A request-scoped Logbook opens a client, pings Mongo, and issues eleven index-creation calls on every entry. Existing indexes are not necessarily rebuilt, but the commands and connection lifecycle still repeat.
- Global Settings requires training/Azure fields even for K2/Mongo-backed features that do not use training.
- The large CLI runner remains the shared application layer despite the folder split.

Sources: [ports](../cold_chain/ports.py:14), [adapter](../cold_chain/adapters/logbook.py:125), [dependencies](../cold_chain/api/deps.py), [settings](../cold_chain/config.py), [runner](../cold_chain/cli/runner.py).

Fix: use a process-lifetime database client, initialize indexes once, split settings by capability, and move orchestration to shared application functions. Preserve existing import shims temporarily if compatibility requires them; deleting tiny shims is a low-value priority.

## 4. What is appropriately engineered

- A deterministic, independently testable rule engine is appropriate for safety-relevant decisions. Its policies still need validation.
- Sharing guardrail constants, explicit missing-data handling, and refusing autonomous expedite_sale are useful design choices.
- Schema validation, audit records, separate data/model quality checks, and model-independent checks deserve to remain, with the defects above repaired.
- Seeded simulation is useful for reproducible tests and controlled synthetic examples.
- FastAPI, React/Vite, a database, and separate batch execution are reasonable technologies for these requirements. A vector database, Kubernetes migration, or general multi-agent framework is not needed to simplify this project.
- Simple keyword retrieval is proportionate to a small static pack; its language and coverage limits should be tested before increasing infrastructure.
- Bilingual UI and downloadable reports are product features, not inherently overengineering.

## 5. Recommended implementation order

1. **Define the release scope.** Treat it as a simulator/advisory demonstration until the policies are approved and decision integrity is enforced. Correct documentation claims about training, national labeling, live telemetry, and obsolete pages.
2. **Repair the invariant.** Server-side validated facts must determine shipment decisions. Require source/versioned policy approval; recompute client-submitted scenario results. Separate legal Q&A from computed disposition.
3. **Remove mandatory extra model passes.** Establish a one-call explanation baseline and compare it against the current chains on an independently reviewed scenario set. Measure unsupported claims, decision consistency, abstention, country/language coverage, latency, and tokens.
4. **Fix execution correctness.** Repair full-wave allocation, response schemas, cancellation, and truthful job statuses. Either restrict training operations to CLI or use the existing durable batch runtime with persisted status and idempotency.
5. **Make training real before optimizing it.** One immutable dataset, one shared split definition, a functioning trainer, one checkpoint, and one independent evaluation. Add adaptive waves only after demonstrating incremental benefit.
6. **Make measurements trustworthy.** Fix evidence-preserving extraction, embedding alignment, completeness metrics, vote quorum, and minimum performance/coverage requirements. Show raw counts and denominators alongside scores.
7. **Consolidate maintenance paths.** Align or remove unused protocols, share orchestration/streaming helpers, reuse database clients, separate configuration by feature, and reduce developer wrappers.

Recommended initial architecture:

```text
React UI → FastAPI → input validation → approved Python rules
                               └→ one optional grounded explanation
                               └→ durable audit record

Offline research CLI → fixed dataset → real trainer → independent evaluation
```

This can remain a modular monolith in one repository. The research pipeline does not need to be on the critical path of answering a compliance question.

## 6. Verification performed

- Existing offline Python tests: **356 passed in 26.35 seconds**. Integration tests requiring MongoDB were excluded.
- Frontend production build: **passed**, Vite compiled 305 modules.
- Separate TypeScript check: **failed with three diagnostics**: missing ImportMeta.env typing at client.ts lines 1 and 396, and a string versus ltr/rtl union mismatch in i18n/context.tsx line 60. npm run lint is currently another Vite build, so it does not catch these type errors; CI runs that build twice.
- Targeted offline reproductions confirmed: full-wave IndexError; opposite decisions passing extrema recovery with confidence 1.0; inconsistent split predicates; unsupported/no-citation answers marked verified; misaligned duplicate metric; zero-kept cell reporting zero deviation; one-of-five votes treated as full agreement; halted job marked succeeded; cancellation escaping successful API cleanup; inline preflight response returning 500.
- Runtime used: existing local venv, Python **3.14.3**, rather than the documented CI Python 3.11/3.12 matrix. Results establish local behavior, not a rerun of the complete supported-version/deployment matrix.
- No live legal validation, GPU training, paid model calls, cloud deployment verification, Mongo integration run, or end-to-end browser test was performed.

The passing test count is useful evidence about covered behavior. It does not establish that generation, training, chat grounding, or the deployed system meet their stated contracts.
