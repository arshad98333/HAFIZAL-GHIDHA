# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Live public-data AI harness: HotpotQA bounded agents and injected tool failures, adapted BFCL argument/irrelevance evaluation, actual advisory prompts, and embedding retrieval. Includes pinned datasets, deterministic scoring, raw trajectories, confidence intervals, offline harness tests, and opt-in GitHub Actions publication. See `docs/AGENTIC_EVALUATION.md` for measured weaknesses and unavailable models.
- Public rule/artifact goldens, a 5,760-case simulation benchmark, bilingual retrieval probes, and desktop/mobile browser journeys with versioned evidence and GitHub Actions artifact publishing. See `docs/EVALUATION.md` for the failing Arabic retrieval release gate and unmeasured capabilities.

### Fixed

- Arabic retrieval normalizes spelling, diacritics and Arabic digits and maps domain terms to the reference-pack vocabulary. All six bilingual probes pass.
- Web deployment now validates the main branch, uses scoped OIDC and immutable ACR images, and verifies the new API revision before publishing the UI. Invalid workflow definitions and duplicate benchmark triggers are corrected.
- Advisory calls support the configured Azure model. Infrastructure now includes API credentials and explicit CORS origins; the API build excludes development artifacts.
- Invalid sampling intervals and negative production ages now abstain; non-finite temperatures count as missing sensor evidence (rules version 1.1.1).
- Ask PDF export now accepts unspecified product and jurisdiction selections.

### Added previously

- Production guidebook foundation: `docs/scope.md`, `docs/architecture.md`, Makefile, lockfile, ports/fakes, maker-checker phase gates.
- `docker-compose.yml` for local MongoDB integration tests.
- CLI `health` and `ready` commands for Container Apps Job probes.
- Package layout: `cold_chain/domain`, `adapters`, `cli`, `observability` with backward-compatible shims.
- `FoundryTrainingSubmitter` adapter; domain error types; `docs/operations.md`.
- CI runs `make check`, coverage floor (70%), pip-audit, Docker health; weekly schedule.
- Optional Key Vault secret URI for MongoDB in `infra/main.json`.

### Changed

- CI runs `make check` instead of pytest-only.
- README documents `make install`, `make test-fast`, and `health` CLI.
- CONTRIBUTING adds Definition of Done checklist.
