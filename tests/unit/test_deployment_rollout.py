import json
import subprocess
from pathlib import Path

import pytest

from scripts import deploy_revision as rollout


@pytest.mark.parametrize("candidate_ready", [False, True])
@pytest.mark.parametrize("mode", ["Single", "Multiple"])
def test_failed_candidate_never_receives_traffic(monkeypatch, candidate_ready, mode):
    actions = []

    def az(*args):
        actions.append(args)
        if args[:2] == ("resource", "show"):
            return {
                "id": "/apps/api",
                "properties": {
                    "latestReadyRevisionName": "api--old",
                    "latestRevisionName": "api--failed",
                    "template": {"containers": [{"image": "old"}]},
                    "configuration": {
                        "activeRevisionsMode": mode,
                        "ingress": {
                            "fqdn": "api.example",
                            "targetPort": 8080,
                            "traffic": (
                                [
                                    {"revisionName": "api--old", "weight": 75},
                                    {"revisionName": "api--previous", "weight": 25},
                                ]
                                if mode == "Multiple"
                                else [{"latestRevision": True, "weight": 100}]
                            ),
                        },
                    },
                },
            }
        if args[:3] == ("containerapp", "revision", "show"):
            return {"properties": {"fqdn": "candidate.example"}}
        return {}

    monkeypatch.setattr(rollout, "az", az)
    monkeypatch.setattr(rollout, "healthy", lambda *a, **k: candidate_ready)
    if candidate_ready:
        rollout.deploy("group", "api", "image", "new")
        assert any("api--new=100" in action for action in actions)
    else:
        with pytest.raises(RuntimeError, match="readiness"):
            rollout.deploy("group", "api", "image", "new")
        assert not any("api--new=100" in action for action in actions)
        traffic_updates = [action for action in actions if action[:4] == ("containerapp", "ingress", "traffic", "set")]
        assert len(traffic_updates) == 1
        assert ("api--old=75" if mode == "Multiple" else "api--old=100") in traffic_updates[-1]
        if mode == "Multiple":
            assert "api--previous=25" in traffic_updates[-1]
    assert not any("api--failed=100" in action for action in actions)
    retired = [a[-1] for a in actions if a[:3] == ("containerapp", "revision", "deactivate")]
    assert retired == ([] if candidate_ready else ["api--new"])


@pytest.mark.parametrize("cleanup_error", [False, True])
def test_retire_only_zero_traffic_revisions_after_public_readiness(monkeypatch, cleanup_error):
    actions = []
    app = {
        "id": "/apps/api",
        "properties": {
            "latestReadyRevisionName": "api--old",
            "template": {"containers": [{"image": "old"}]},
            "configuration": {"ingress": {"fqdn": "public.example", "targetPort": 8080}},
        },
    }

    def az(*args):
        actions.append(args)
        if args[:2] == ("resource", "show"):
            return app
        if args[:3] == ("containerapp", "revision", "show"):
            return {"properties": {"fqdn": "candidate.example"}}
        if args[:3] == ("containerapp", "revision", "list"):
            assert ("ready", "https://public.example") in actions
            return [
                {"name": "api--old", "properties": {"active": True, "trafficWeight": 0}},
                {"name": "api--older", "properties": {"active": True, "trafficWeight": 0}},
                {"name": "api--inactive", "properties": {"active": False, "trafficWeight": 0}},
                {"name": "api--new", "properties": {"active": True, "trafficWeight": 100}},
            ]
        if args[:3] == ("containerapp", "revision", "deactivate") and cleanup_error:
            raise subprocess.CalledProcessError(1, ["az", "deactivate"])
        return {}

    def healthy(url, **kwargs):
        actions.append(("ready", url))
        return True

    monkeypatch.setattr(rollout, "az", az)
    monkeypatch.setattr(rollout, "healthy", healthy)
    if cleanup_error:
        with pytest.raises(subprocess.CalledProcessError):
            rollout.deploy("group", "api", "image", "new")
    else:
        rollout.deploy("group", "api", "image", "new")
        retired = [a[-1] for a in actions if a[:3] == ("containerapp", "revision", "deactivate")]
        assert retired == ["api--old", "api--older"]
    traffic = [a for a in actions if a[:4] == ("containerapp", "ingress", "traffic", "set")]
    assert "api--new=100" in traffic[-1]  # cleanup failure must never trigger rollback to inactive revisions


@pytest.mark.parametrize("failure", ["create", "public_readiness"])
def test_current_azure_schema_and_failure_boundaries(monkeypatch, failure):
    traffic = []
    creation_error = subprocess.CalledProcessError(1, ["az", "rest"])
    snapshot = {
        "id": "/apps/api",
        "properties": {
            "latestReadyRevisionName": "api--old",
            "latestRevisionName": "api--old",
            "configuration": {
                "activeRevisionsMode": "Multiple",
                "ingress": {
                    "fqdn": "api.example",
                    "targetPort": 8080,
                    "traffic": [{"revisionName": "api--old", "weight": 100}],
                },
            },
            "template": {"containers": [{"image": "old"}], "scale": {"cooldownPeriod": 300, "pollingInterval": 30}},
        },
    }

    def az(*args):
        if args[:2] == ("resource", "show"):
            assert args[args.index("--api-version") + 1] == "2025-01-01"
            return snapshot
        if args[:1] == ("rest",):
            assert args[args.index("--url") + 1].endswith("api-version=2025-01-01")
            payload = json.loads(Path(args[args.index("--body") + 1][1:]).read_text())
            template = payload["properties"]["template"]
            assert {"name": "PUBLIC_DEMO_ENABLED", "value": "true"} in template["containers"][0]["env"]
            assert template["scale"] == {"cooldownPeriod": 300, "pollingInterval": 30}
            assert all(
                probe["failureThreshold"] <= 10 and probe["httpGet"]["port"] == 8080
                for probe in template["containers"][0]["probes"]
            )
            if failure == "create":
                raise creation_error
        if args[:4] == ("containerapp", "ingress", "traffic", "set"):
            traffic.append(args[args.index("--revision-weight") + 1 :])
        if args[:3] == ("containerapp", "revision", "show"):
            return {"properties": {"fqdn": "candidate.example"}}
        return {}

    monkeypatch.setattr(rollout, "az", az)
    monkeypatch.setattr(rollout, "healthy", lambda url, **kwargs: url == "https://candidate.example")
    with pytest.raises(subprocess.CalledProcessError if failure == "create" else RuntimeError) as error:
        rollout.deploy("group", "api", "image", "new", public_demo="true")
    if failure == "create":
        assert error.value is creation_error
        assert traffic == [("api--old=100",)]
    else:
        assert traffic == [("api--old=100",), ("api--new=100", "api--old=0"), ("api--old=100", "api--new=0")]
