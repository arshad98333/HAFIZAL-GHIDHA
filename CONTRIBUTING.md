# Contributing

## Branches and pull requests

Keep `main` releasable. Create a short-lived branch such as `fix/citation-parser`, `feat/report-export` or `docs/local-setup`; automated changes use `codex/`. Open a focused pull request, pass the required checks and squash merge. GitHub deletes merged branches. Create another branch for the next change.

Use the [local runbook](docs/LOCAL_RUNBOOK.md) to install dependencies. Before opening a PR:

```sh
python -m ruff check cold_chain tests scripts evals
python -m ruff format --check cold_chain tests scripts evals
python -m mypy cold_chain/config.py cold_chain/ports.py cold_chain/adapters/fakes.py --ignore-missing-imports --follow-imports=skip
python -m pytest --ignore=tests/integration -q
python -m evals.benchmark --output out/evaluation --release-gate
```

For frontend changes, run `npm run typecheck`, `npm run build` and `npm run test:e2e` from `frontend/`. CI also runs MongoDB integration tests, dependency audits and historical benchmark replay.

Describe the problem, the changed behavior and the checks you ran. Add regression tests for behavior changes. Preserve failure cases in benchmark reports; a missing provider is not a passing result.

## Rule changes

Changes to food-safety thresholds need a primary source, a `RULES_VERSION` update and boundary tests. Identify the jurisdiction and source revision in the PR. Qualified domain reviewers must validate thresholds before operational use.

## Repository hygiene

Keep source code, reference data, tests and reproducible benchmark evidence. Write local output to `out/`; keep credentials in ignored environment files or the deployment secret store. Update dependency locks together with their `.in` inputs. Use comments to explain constraints and tradeoffs that the code cannot express.

Report vulnerabilities through GitHub's private security advisory flow. Rotate exposed credentials at their issuer; deleting a file does not revoke a credential.

Contributions use the [MIT license](LICENSE). Discuss the code and evidence with respect for other contributors.
