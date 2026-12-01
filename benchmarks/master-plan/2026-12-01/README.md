# Master plan checks — 1 December 2026

These are development measurements, separate from the historical 250-case domain evaluation. No customer records were used.

| Check | Result | Limit |
|---|---:|---|
| Live bilingual advice responses | 60 / 60 completed | Thirty paired English/Arabic development questions |
| Supplied citation identifiers | 60 / 60 matched | Does not measure claim support or correctness |
| First answer text | p95 9.57 seconds | Concurrency two; model/router only, excluding browser and storage |
| Model calls | 23 fast, 39 strong | GPT-5.4-mini and GPT-5.5; includes router retries/escalation |
| Reported tokens | 378,460 | One call has no usage; this is a lower bound |
| Scripted case paths | 50 / 50 passed | Ten paths varied across countries/languages; scripted model output |
| Automatic final decisions | 0 in scripted paths | Every final record requires human actions |

The 1.5-second first-text target **failed**. Human agreement, semantic answer accuracy, field-extraction accuracy and dollar cost are unmeasured. Fifty scripted paths are workflow tests, not fifty live model quality grades.

`advice60.json` contains inputs, answers, citations, timing, routing and usage. `summary.json` contains its aggregate results. Dataset SHA-256: `8d03b80699cfd77bfae0103218462f4bbf258bf9def214799f017e14eec74f8b`. The run used an uncommitted implementation based on `8e923f6`; no complete source fingerprint was captured at run time. It is diagnostic evidence, not an exact-commit release benchmark. Subsequent changes filter provider commentary and capture cached-token usage; rerun before comparing those changes.

Run locally:

```sh
python -m evals.advice60
python -m evals.case_paths --output out/case-paths.json
# Uses configured Azure credentials and incurs provider charges:
python -m evals.advice60 --live --output out/advice60
```

CI runs the offline context gate and scripted paths. A seeded missing-rule regression fails the context gate. A deliberate reversal of the independent-reviewer check caused 40 of 58 case tests to fail; the mutation was restored before normal verification. Live model calls are opt-in, not silently charged on every PR.

See [implementation evidence and open criteria](../../../docs/IMPLEMENTATION.md). The original [250-case findings](../../domain/2026-12-01/FINDINGS.md) retain their original harness, model and retrieval behavior.

## Four live case probes

`cases4.json` records a normal structured case, missing readings, a pasted transcript and a hostile instruction. All stopped at human checkpoints; none produced a final decision. The structured case reached its verifier in 26.72 seconds using 11,669 reported tokens, then exhausted the conservative reservation ceiling before redrafting. It remains escalated and is not a successful verified-answer result. Missing readings opened H2; both transcript cases opened H1.

`cases4-initial.json` retains the first run, where duplicate quotations caused the verifier reservation to be rejected earlier. Removing that duplication let the verifier run. The byte-based reservation still trades usable capacity for a conservative token ceiling. These four probes are diagnostics, not a safety or accuracy rate.
