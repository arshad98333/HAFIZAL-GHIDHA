"""Provisioning boundaries and the machine token wire contract."""

import json
from unittest.mock import Mock

import httpx
import pytest

from scripts.agent_client import machine_token
from scripts.configure_auth0 import API_URL, MACHINE_SCOPES, PROJECT, ROLES, USER_SCOPES, provision


def test_provisioning_separates_setup_spa_and_runtime_agent():
    api = Mock()
    api.items.side_effect = [[], [], [], [], [{"id": "db", "name": "users", "enabled_clients": ["unrelated"]}]]
    role_counter = 0

    def call(method, path, **kwargs):
        nonlocal role_counter
        if path == "resource-servers":
            return {"id": "api"}
        if path == "clients":
            return (
                {"client_id": "spa"}
                if kwargs["json"]["app_type"] == "spa"
                else {"client_id": "dedicated-agent", "client_secret": "private-test-secret"}
            )
        if path == "roles":
            role_counter += 1
            return {"id": str(role_counter)}
        return None

    api.call.side_effect = call
    public, secret = provision(api, "tenant.auth0.com", API_URL, ["https://ui.example"], "users")
    assert secret == "private-test-secret"
    assert secret not in json.dumps(public)
    assert public["AUTH0_SPA_CLIENT_ID"] == "spa"
    assert public["machine_client_id"] == "dedicated-agent"
    grants = [c.kwargs["json"] for c in api.call.call_args_list if c.args[1] == "client-grants"]
    assert grants == [
        {
            "client_id": "dedicated-agent",
            "audience": API_URL,
            "scope": MACHINE_SCOPES,
            "subject_type": "client",
            "allow_all_scopes": False,
        },
        {
            "client_id": "spa",
            "audience": API_URL,
            "scope": USER_SCOPES,
            "subject_type": "user",
            "allow_all_scopes": False,
        },
    ]
    assert all("read:operations" not in g["scope"] and "run:pipeline" not in g["scope"] for g in grants)
    api.call.assert_any_call("PATCH", "connections/db", json={"enabled_clients": ["unrelated", "spa"]})
    specs = [c.kwargs["json"] for c in api.call.call_args_list if c.args[1] == "clients"]
    assert specs[0]["token_endpoint_auth_method"] == "none"
    assert specs[0]["callbacks"] == ["https://ui.example/auth/callback"]
    assert specs[1]["grant_types"] == ["client_credentials"]
    assert ROLES["Training teams"] == ["workspace:training"]


def test_existing_project_resources_are_updated_without_duplicate_apps():
    api = Mock()
    clients = [
        {"client_id": "spa", "app_type": "spa", "client_metadata": {"project": PROJECT}},
        {"client_id": "agent", "app_type": "non_interactive", "client_metadata": {"project": PROJECT}},
    ]
    api.items.side_effect = [
        [{"id": "api", "identifier": API_URL, "name": PROJECT}],
        clients,
        [
            {"id": "m-grant", "client_id": "agent", "subject_type": "client"},
            {"id": "u-grant", "client_id": "spa", "subject_type": "user"},
        ],
        [{"id": str(i), "name": PROJECT + " / " + title} for i, title in enumerate(ROLES)],
        [{"id": "db", "name": "users", "enabled_clients": ["spa", "unrelated"]}],
    ]
    api.call.side_effect = lambda method, path, **kwargs: (
        {"client_id": "agent", "client_secret": "test"} if path == "clients/agent" else None
    )
    provision(api, "tenant.auth0.com", API_URL, ["https://ui.example"], "users")
    assert not any(
        c.args[0] == "POST" and c.args[1] in {"clients", "resource-servers", "roles", "client-grants"}
        for c in api.call.call_args_list
    )
    assert not any(c.args[1] == "connections/db" for c in api.call.call_args_list)


def test_existing_audience_owned_by_another_app_is_never_changed():
    api = Mock()
    api.items.return_value = [{"id": "other", "identifier": API_URL, "name": "Another project"}]
    with pytest.raises(RuntimeError, match="differently named API"):
        provision(api, "tenant.auth0.com", API_URL, [], "users")
    api.call.assert_not_called()


def test_machine_token_requests_only_the_application_audience(monkeypatch, capsys):
    post = Mock(return_value=httpx.Response(200, json={"access_token": "private-token"}))
    monkeypatch.setattr("scripts.agent_client.httpx.post", post)
    assert machine_token("tenant.auth0.com", "machine", "private-secret", API_URL, "ask:compliance") == "private-token"
    assert post.call_args.args == ("https://tenant.auth0.com/oauth/token",)
    assert post.call_args.kwargs["json"] == {
        "grant_type": "client_credentials",
        "client_id": "machine",
        "client_secret": "private-secret",
        "audience": API_URL,
        "scope": "ask:compliance",
    }
    assert capsys.readouterr().out == ""


def test_token_endpoint_errors_do_not_print_response_credentials(monkeypatch):
    monkeypatch.setattr(
        "scripts.agent_client.httpx.post",
        Mock(return_value=httpx.Response(403, json={"error_description": "private-secret"})),
    )
    with pytest.raises(RuntimeError) as error:
        machine_token("tenant.auth0.com", "machine", "private-secret", API_URL, "ask:compliance")
    assert "403" in str(error.value)
    assert "private-secret" not in str(error.value)
