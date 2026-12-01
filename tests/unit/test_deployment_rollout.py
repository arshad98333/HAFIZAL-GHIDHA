import pytest

from scripts import deploy_revision as rollout


@pytest.mark.parametrize("candidate_ready", [False, True])
@pytest.mark.parametrize("mode", ["Single", "Multiple"])
def test_failed_candidate_never_receives_traffic(monkeypatch, candidate_ready, mode):
    actions = []

    def az(*args):
        actions.append(args)
        if args[:2] == ("containerapp", "show"):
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
        assert ("api--old=75" if mode == "Multiple" else "api--old=100") in actions[-1]
        if mode == "Multiple":
            assert "api--previous=25" in actions[-1]
    assert not any("api--failed=100" in action for action in actions)
