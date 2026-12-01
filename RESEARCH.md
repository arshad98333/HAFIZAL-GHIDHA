# Optional research pipeline

The CLI plans and generates synthetic training records, applies quality gates and exports datasets. It shares rules with the web app. **Model training is not implemented**; the app uses hosted models. The planned 5,304-record corpus is a target, not a claim of completed generation.

## Run a small wave

Use a separate development database and the [development setup](CONTRIBUTING.md). Generation and model review require MongoDB and configured Azure services and incur provider charges.

```sh
python -m cold_chain.runner health
python -m cold_chain.runner ready
python -m cold_chain.runner plan --wave 1
python -m cold_chain.runner generate --wave 1 --max-records 10
python -m cold_chain.runner gate-a --wave 1
python scripts/export_wave.py --wave 1
```

`health` validates configuration; `ready` checks MongoDB. Generation simulates observations, calculates a label with Python rules, asks a model to render the record and screens the output. Gate A checks the resulting dataset. `gate-b` needs holdout predictions and measured evaluation inputs. `train` fails as unsupported before submitting a cloud job.

For an existing wave, `python scripts/local_run.py run --wave 1 --profile rescore` reruns the checks. Local runs append to ignored `pipeline_logs.json`; keep exports outside git. Review coverage, the wave ledger, Gate B confusion pairs and the previous rationale before planning again.

## Corpus and allocation

The default plan targets **8 waves of 663**, across 20 product × fault cells with a nominal target of 265 each. Deficit allocation distributes the remaining four records. Override `WAVE_SIZE` and `CELL_TARGET` for small experiments.

| Axis | Values and treatment |
|---|---|
| Product | `finfish_seafood`, `table_eggs`, `chilled_dairy`, `frozen_goods` |
| Fault | `in_spec`, `door_open`, `compressor_fail`, `setpoint_drift`, `sensor_artifact` |
| Record format | `logger_csv`, `chat_message`, `qc_form_ocr`, `voice_note`; balance within each cell |
| Country | `AE`, `SA`, `QA`, `KW`, `OM`, `BH`; balance within each cell |
| Language | English for this research corpus; the web advice interface also supports Arabic |
| Overlays | Default 15% adversarial and 8% insufficient-data requests; wave-specific overrides below |

Temperature bands come from `guardrails/00_gcc_base_guardrails.json`: chilled seafood 0–4°C, eggs/dairy 0–5°C, frozen goods ≤−18°C with a −12°C refreeze flag. Country provides reference context; it does not change the regional rule engine's temperature calculation. Experts must validate the configured thresholds before operational use.

The allocator scores eligible cells:

```text
deficit = 0.45 × normalised count shortfall
        + 0.40 × (1 − latest cell F1)
        + 0.15 × staleness
```

Unmeasured F1 defaults to 0.5. Staleness is elapsed waves, capped at four and divided by four. Allocation uses proportional rounding and spare distribution, with a per-cell cap of `floor(wave_size × 0.20)` (132 at the default size). The allocator excludes cells already at 105% of their nominal target; it does not clip a new allocation to that remaining headroom. Inspect the emitted total and resulting coverage rather than assuming an exact corpus size.

| Wave | Focus |
|---|---|
| 1 | In-spec and door-open cases across products |
| 2 | The remaining three faults |
| 3 | Voice notes and OCR-style forms |
| 4 | Repair coverage and accuracy deficits |
| 5 | Adversarial emphasis: 60% overlay |
| 6 | Insufficient-data emphasis: 55% overlay |
| 7 | A second deficit-repair wave |
| 8 | Holdout, rendered with a different model and excluded from training |

The emitted `plan.json` includes the wave, total, holdout flag, allocations, rationale, escalations and guide hash. Each allocation contains counts, language/format/country splits, overlays and a reason. The optional model call may annotate the rationale; it cannot change allocation. Plans record the hash of this guide.

Flag low screening survival before requesting more of the same records. The current planner escalates survival below 75%. Keep difficult cells visible. Labels and thresholds belong to the rule engine; preserve holdout separation and review aggregate scores without exposing sealed cases.

## Quality gates and future training

The evaluation metric is the **lowest disposition F1 across the 20 cells** on the development split. Report mean F1, but do not use it to hide a weak cell. Break ties using the number of cells at F1 ≥0.80. The current ratchet requires measured cells to meet the absolute 0.80 floor and rejects a lower minimum or a previously passing cell dropping below the threshold. Missing measurements fail the release contract.

A future training implementation must preserve the configured instruct chat template, completion-only loss masking, constrained JSON inference, fixed hash-based split, data pipeline and configured region. Hyperparameter experiments may vary learning rate, schedules, LoRA/full tuning, batches, accumulation, epochs, packing, slice weights and regularisation.

Reject an experiment if its lowest-cell F1 falls, a passing cell falls below 0.80, malformed JSON exceeds 0.5%, training crashes or the time budget expires. Proposed budgets: 20 minutes per experiment, eight hours and at most 40 experiments per session. Stop after five consecutive experiments without an accepted improvement and review the data hypothesis. These are future experiment rules, not an operating training service.

Record accepted and rejected experiments with the hypothesis, change, before/after scores, decision and duration. Pin GPU, driver, framework, seed, dataset hash and model revision. Keep one commit per accepted change and retain failed evidence. Independent reviewers control the sealed set; public regression goldens are not a sealed holdout.

## Optional Azure job

The manual **Deploy batch job** workflow builds `Dockerfile`, publishes a commit-tagged GHCR image and updates an existing Container Apps Job. This is separate from the [web release](docs/operations.md#release).

Provision the job with `infra/main.json` in a research resource group using a private parameter file. Configure MongoDB, Azure OpenAI, registry pull access and GitHub OIDC. Set `CONTAINER_APP_JOB_NAME` and Azure repository variables before dispatching. Keep private registry credentials in the job's secret store.

Choose `none` to update the image without running a stage; execution also needs a positive wave number. Roll back by selecting the previous commit-tagged image and rerunning the affected stage.
