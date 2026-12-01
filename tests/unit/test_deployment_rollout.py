import pytest

from scripts import deploy_revision as rollout


@pytest.mark.parametrize("candidate_ready", [False, True])
def test_failed_candidate_never_receives_traffic(monkeypatch, candidate_ready):
    actions = []

    def az(*args):
        actions.append(args)
        if args[:2] == ("containerapp", "show"):
            return {
                "id": "/apps/api",
                "properties": {
                    "latestReadyRevisionName": "api--old",
                    "template": {"containers": [{"image": "old"}]},
                    "configuration": {"ingress": {"fqdn": "api.example", "targetPort": 8080}},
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
        assert "api--old=100" in actions[-1]
