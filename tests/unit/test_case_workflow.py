from copy import deepcopy

import pytest
from fastapi import HTTPException

from cold_chain.adapters.case_store import CaseConflict
from cold_chain.api.auth0 import Principal
from cold_chain.api.routes.cases import owned_case, permission
from cold_chain.domain.case_tools import tool
from cold_chain.domain.cases import CaseAction, CaseInput, human_action, new_case
from evals.case_paths import MemoryCaseStore, evaluate_path


@pytest.mark.parametrize("index", range(50))
async def test_scripted_case_checkpoint_path(index):
    assert (await evaluate_path(index))["passed"]


@pytest.mark.parametrize("actor", ["agent", "legacy"])
def test_non_humans_cannot_approve_even_with_permission(actor):
    with pytest.raises(HTTPException) as err:
        permission(Principal("shared", actor, frozenset({"approve:cases", "*"})), "approve:cases", human=True)
    assert err.value.status_code == 403


@pytest.mark.parametrize("permissions,allowed", [(set(), False), ({"approve:cases"}, False), ({"signoff:cases"}, True)])
def test_senior_permission_is_separate(permissions, allowed):
    person = Principal("auth0|person", "user", frozenset(permissions))
    if allowed:
        permission(person, "signoff:cases", human=True)
    else:
        with pytest.raises(HTTPException):
            permission(person, "signoff:cases", human=True)


def test_unlisted_tool_is_refused_and_logged(caplog):
    with pytest.raises(PermissionError), caplog.at_level("INFO"):
        tool("drafting", "run_shell", case_id="test-case", evidence={})
    assert any(r.extra_fields["allowed"] is False for r in caplog.records)


async def test_case_ownership_and_optimistic_write():
    store = MemoryCaseStore()
    case = new_case(CaseInput(product="chilled_dairy", jurisdiction="AE"), "owner")
    await store.create(case)
    with pytest.raises(HTTPException) as err:
        await owned_case(store, case["id"], Principal("stranger", "user", frozenset({"ask:compliance"})))
    assert err.value.status_code == 404
    stale = deepcopy(case)
    await store.save(case)
    with pytest.raises(CaseConflict):
        await store.save(stale)


def test_approval_cannot_skip_assessment_or_human_checkpoint():
    case = new_case(CaseInput(product="frozen_goods", jurisdiction="AE"), "owner")
    with pytest.raises(ValueError):
        human_action(case, "approve", "auth0|person", CaseAction(version=case["version"]))
    assert case["final"] is None
