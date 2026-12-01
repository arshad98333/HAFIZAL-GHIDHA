"""The complete tool surface available to case agents."""

from dataclasses import asdict

from cold_chain.domain import guardrails, knowledge_base
from cold_chain.domain.cases import assess, missing_evidence
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)
ALLOWLIST = {
    "intake": {"parse_evidence", "read_back_check"},
    "assessment": {"run_rules", "what_if"},
    "regulation": {"get_rules", "get_country_law"},
    "evidence_gap": {"list_required_evidence"},
    "drafting": {"draft_memo", "draft_report"},
    "verifier": {"check_identifiers", "judge_claims", "outcome_lock"},
}


def tool(agent, name, *, case_id, evidence):
    allowed = name in ALLOWLIST.get(agent, set())
    log.info(
        "case_tool",
        extra={
            "extra_fields": {"event": "case_tool", "case_id": case_id, "agent": agent, "tool": name, "allowed": allowed}
        },
    )
    if not allowed:
        raise PermissionError("This agent cannot call that tool.")
    if name in {"run_rules", "what_if", "outcome_lock"}:
        return assess(evidence)
    if name == "get_rules":
        return guardrails.rules_for(evidence["jurisdiction"])
    if name == "get_country_law":
        return asdict(knowledge_base.citation(evidence["jurisdiction"]))
    if name == "list_required_evidence":
        return missing_evidence(evidence)
    raise ValueError("This tool is handled by the bounded agent runner.")
