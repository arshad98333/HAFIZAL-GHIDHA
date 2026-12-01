"""Deploy an API candidate at zero traffic, verify it, then promote or restore traffic."""

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

API_VERSION = "2025-01-01"


def az(*args):
    result = subprocess.run(["az", *args, "--output", "json"], check=True, capture_output=True, text=True)
    return json.loads(result.stdout) if result.stdout.strip() else None


def healthy(url, *, attempts=12):
    for _ in range(attempts):
        try:
            with httpx.Client(timeout=10) as client:
                health, ready = (client.get(url + path) for path in ("/health", "/ready"))
                if health.status_code == ready.status_code == 200 and ready.json().get("status") == "ready":
                    return True
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(5)
    return False


def deploy(group, name, image, suffix, public_demo="false"):
    app = az(
        "resource",
        "show",
        "-g",
        group,
        "-n",
        name,
        "--resource-type",
        "Microsoft.App/containerApps",
        "--api-version",
        API_VERSION,
    )
    old = app["properties"]["latestReadyRevisionName"]
    if not old:
        raise RuntimeError("An existing ready revision is required for a reversible rollout.")
    properties = app["properties"]
    ingress = properties["configuration"]["ingress"]
    traffic = (
        ingress.get("traffic") if properties["configuration"].get("activeRevisionsMode") == "Multiple" else None
    ) or [{"revisionName": old, "weight": 100}]
    weights = {
        (properties.get("latestRevisionName", old) if entry.get("latestRevision") else entry["revisionName"]): entry[
            "weight"
        ]
        for entry in traffic
        if entry.get("weight", 0) > 0
    }
    if sum(weights.values()) != 100:
        raise RuntimeError("Cannot establish the current traffic allocation.")
    rollback = [f"{revision}={weight}" for revision, weight in weights.items()]
    az("containerapp", "revision", "set-mode", "-g", group, "-n", name, "--mode", "multiple")
    az("containerapp", "ingress", "traffic", "set", "-g", group, "-n", name, "--revision-weight", *rollback)
    candidate = f"{name}--{suffix}"
    template = app["properties"]["template"]
    template["revisionSuffix"] = suffix
    template["containers"][0]["image"] = image
    environment = template["containers"][0].setdefault("env", [])
    environment[:] = [entry for entry in environment if entry["name"] != "AZURE_OPENAI_STRONG_DEPLOYMENT"]
    environment.append({"name": "AZURE_OPENAI_STRONG_DEPLOYMENT", "value": "gpt-5.5"})
    environment[:] = [entry for entry in environment if entry["name"] != "PUBLIC_DEMO_ENABLED"]
    environment.append({"name": "PUBLIC_DEMO_ENABLED", "value": public_demo})
    environment[:] = [entry for entry in environment if entry["name"] != "DEMO_TRUST_AZURE_INGRESS"]
    environment.append({"name": "DEMO_TRUST_AZURE_INGRESS", "value": "true"})
    template["containers"][0]["probes"] = [
        {
            "type": "Startup",
            "httpGet": {"path": "/health", "port": 8000},
            "periodSeconds": 15,
            "timeoutSeconds": 5,
            "failureThreshold": 10,
        },
        {"type": "Liveness", "httpGet": {"path": "/health", "port": 8000}, "periodSeconds": 20, "failureThreshold": 3},
        {
            "type": "Readiness",
            "httpGet": {"path": "/ready", "port": 8000},
            "periodSeconds": 15,
            "timeoutSeconds": 5,
            "failureThreshold": 3,
        },
    ]
    # Match the actual application ingress port; do not assume the Docker default.
    port = app["properties"]["configuration"]["ingress"]["targetPort"]
    for probe in template["containers"][0]["probes"]:
        probe["httpGet"]["port"] = port
    promoted = False
    created = False
    try:
        with tempfile.TemporaryDirectory() as directory:
            payload = Path(directory) / "revision.json"
            payload.write_text(json.dumps({"properties": {"template": template}}), encoding="utf-8")
            az(
                "rest",
                "--method",
                "patch",
                "--url",
                app["id"] + "?api-version=" + API_VERSION,
                "--body",
                "@" + str(payload),
            )
        created = True
        hostname = None
        for _ in range(24):
            try:
                revision = az("containerapp", "revision", "show", "-g", group, "-n", name, "--revision", candidate)
                hostname = revision["properties"].get("fqdn")
                if hostname:
                    break
            except subprocess.CalledProcessError:
                pass
            time.sleep(5)
        if not hostname or not healthy("https://" + hostname):
            raise RuntimeError("The candidate did not pass readiness. Existing traffic is preserved.")
        promoted = True
        az(
            "containerapp",
            "ingress",
            "traffic",
            "set",
            "-g",
            group,
            "-n",
            name,
            "--revision-weight",
            f"{candidate}=100",
            *(f"{revision}=0" for revision in weights),
        )
        public_url = "https://" + app["properties"]["configuration"]["ingress"]["fqdn"]
        if not healthy(public_url, attempts=3):
            raise RuntimeError("Public readiness failed after promotion.")
        print(json.dumps({"promoted": candidate, "previous_traffic": weights, "readiness": "passed"}))
    except BaseException:
        if promoted:
            az(
                "containerapp",
                "ingress",
                "traffic",
                "set",
                "-g",
                group,
                "-n",
                name,
                "--revision-weight",
                *rollback,
                f"{candidate}=0",
            )
        if created:
            try:
                az("containerapp", "revision", "deactivate", "-g", group, "-n", name, "--revision", candidate)
            except subprocess.CalledProcessError:
                print(
                    json.dumps({"cleanup_required": candidate, "reason": "Failed candidate could not be deactivated."})
                )
        raise

    # Cleanup runs after the rollback boundary: an error here must not route traffic to an inactive revision.
    retired = []
    revisions = az("containerapp", "revision", "list", "-g", group, "-n", name)
    for revision in revisions:
        if revision["name"] != candidate and revision["properties"]["active"]:
            if revision["properties"].get("trafficWeight") != 0:
                raise RuntimeError("Another revision still has traffic; refusing to retire it.")
            az("containerapp", "revision", "deactivate", "-g", group, "-n", name, "--revision", revision["name"])
            retired.append(revision["name"])
    print(
        json.dumps(
            {
                "retired": retired,
                "rollback": "Reactivate a retained revision and verify readiness before routing traffic.",
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("group", "name", "image", "suffix"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--public-demo", choices=("true", "false"), default="false")
    deploy(**vars(parser.parse_args()))
