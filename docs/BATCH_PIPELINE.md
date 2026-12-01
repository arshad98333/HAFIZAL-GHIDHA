# Batch research tools

The CLI generates synthetic training records and evaluates them using the same domain rules as the web app. These research tools require MongoDB and the configured Azure services. Generation and model review incur provider charges.

## Stages

```sh
python -m cold_chain.runner health
python -m cold_chain.runner ready
python -m cold_chain.runner plan --wave 1
python -m cold_chain.runner generate --wave 1 --max-records 10
python -m cold_chain.runner gate-a --wave 1
python scripts/export_wave.py --wave 1
```

`health` validates configuration; `ready` checks MongoDB. A plan assigns product, fault, jurisdiction and artifact combinations. Generation simulates observations, labels them with rules, asks the model to render an artifact and applies screening checks. Gate A assesses the resulting dataset. Use a separate development database when experimenting.

[CURRICULUM.md](../CURRICULUM.md) defines allocation and holdout policy. [AUTORESEARCH.md](../AUTORESEARCH.md) defines the quality gates. `gate-b` needs holdout predictions and measured evaluation inputs. The `train` command reports an unsupported implementation; it cannot produce a model checkpoint.

For an existing wave, use `python scripts/local_run.py run --wave 1 --profile rescore`. Local runs append to ignored `pipeline_logs.json`. Keep exports and reports in ignored output paths.

## Optional Azure job

The web release uses [Deploy Web + API](../DEPLOYMENT-WEB.md). The separate manual **Deploy batch job** workflow builds `Dockerfile`, publishes a commit-tagged GHCR image and updates an existing Container Apps Job.

Provision that job with `infra/main.json` in a research resource group. Supply its required parameters through a private parameter file. Configure the job's MongoDB secret, Azure OpenAI access, registry pull access and GitHub OIDC identity. Set `CONTAINER_APP_JOB_NAME` and the Azure repository variables before dispatching the workflow.

Choose `none` to update the image without running a stage. A stage run also needs a positive wave number. For rollback, update the job to a previous commit-tagged image and rerun the affected stage. This optional job is separate from the deployed advisory API.
