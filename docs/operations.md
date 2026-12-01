# Operations

## Release and recovery

Follow [deployment and rollback](../DEPLOYMENT-WEB.md). Record the source commit, ACR image and ready Container App revision for each release. Confirm `/health`, `/ready`, public simulation, protected API rejection and frontend CORS after deployment.

`/health` checks service liveness. `/ready` checks MongoDB connectivity; it does not prove that a model provider can answer requests. Check provider failures and citation-review outcomes separately in application logs.

## Maintenance

Review dependency alerts and failed CI runs. Test the documented setup in a clean checkout after dependency changes. Restore MongoDB backups into a scratch environment and verify reads before relying on a recovery plan.

Rotate credentials at their issuer, update the Container App secret reference and restart the affected revision. Preserve authentication and exact CORS origins during recovery.

## Data

MongoDB holds advisory traces and batch generation records. `live_logs` has a 30-day TTL; other collections need an operator-owned retention policy. Advisory audit writes are best effort. Export individual research waves with `scripts/export_wave.py`; keep generated output outside git.
