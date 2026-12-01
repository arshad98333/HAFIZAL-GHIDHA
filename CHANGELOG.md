# Changelog

## 2026-12-01

- Added Auth0 human and machine authentication, endpoint permissions and an engineering case study. Tenant activation remains a deployment step.
- Consolidated setup and architecture guides, removed obsolete diagrams and personal sync/deploy scripts, and shortened English/Arabic interface copy.
- Removed unused frontend API helpers and Python import shims. Import domain modules from `cold_chain.domain`, providers from `cold_chain.adapters` and telemetry from `cold_chain.observability`. The `cold_chain.runner` CLI remains supported.
- Standardized pull requests, required CI checks and squash merges on protected `main`.

## 2026-11-30

- Added public-data AI benchmarks with pinned HotpotQA/BFCL samples, recorded trajectories, scorer replay and unavailable-provider reporting.
- Added policy goldens, the 5,760-combination simulation matrix and desktop/mobile browser journeys.
- Fixed Arabic retrieval, invalid sampling intervals, non-finite temperature handling and unspecified-product PDF export.
- Added configured Azure advisory access, API credential separation, exact CORS origins and deployment readiness checks.

## Earlier foundation

- Introduced the Python domain/adapters/CLI packages, synthetic generation pipeline, corpus quality gates and MongoDB logbook.
- Added container builds, integration tests and optional Azure batch-job infrastructure.
