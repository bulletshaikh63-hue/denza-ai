"""Provider-injected 5-agent + 2-judge DENZA workflow.

This is orchestration infrastructure, not bundled model access. Deployments must
supply real provider callables. Both judges must approve before a result is
eligible for a human approval queue; this module never publishes content.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

AGENT_ROLES = ("scout", "strategist", "creator", "editor", "publisher")
JUDGE_ROLES = ("sentinel", "oracle")

AgentCall = Callable[[Mapping[str, Any]], Mapping[str, Any]]
JudgeCall = Callable[[Mapping[str, Any]], Mapping[str, Any]]


@dataclass(frozen=True)
class TeamResult:
    status: str
    agent_outputs: Mapping[str, Mapping[str, Any]]
    judge_results: Mapping[str, Mapping[str, Any]]
    human_approval_required: bool = True
    published: bool = False


def _validated_result(role: str, value: Any) -> dict:
    if not isinstance(value, Mapping):
        raise ValueError(f"{role} returned a non-object result")
    result = dict(value)
    if result.get("status", "ok") not in ("ok", "needs_revision", "blocked"):
        raise ValueError(f"{role} returned an unsupported status")
    return result


def run_denza_team(
    brief: Mapping[str, Any],
    *,
    agents: Mapping[str, AgentCall],
    judges: Mapping[str, JudgeCall],
) -> TeamResult:
    """Run five specialist stages and two independent quality judges.

    Each stage receives the original brief and all prior stage outputs. A missing
    provider, malformed response, blocked stage, or non-approval from either judge
    fails closed. The Publisher stage may prepare a publish plan only; external
    publication remains outside this workflow and requires explicit user approval.
    """
    if not isinstance(brief, Mapping) or not brief:
        raise ValueError("A non-empty project brief is required")
    if set(agents) != set(AGENT_ROLES):
        raise ValueError("All five configured agent providers are required")
    if set(judges) != set(JUDGE_ROLES):
        raise ValueError("Both independent judge providers are required")
    if not all(callable(agents[r]) for r in AGENT_ROLES):
        raise TypeError("Every agent must be a configured callable")
    if not all(callable(judges[r]) for r in JUDGE_ROLES):
        raise TypeError("Both judges must be configured callables")

    outputs: dict[str, dict] = {}
    for role in AGENT_ROLES:
        payload = {"brief": dict(brief), "prior_outputs": dict(outputs), "role": role}
        result = _validated_result(role, agents[role](payload))
        outputs[role] = result
        if result.get("status", "ok") != "ok":
            return TeamResult("blocked_by_agent", outputs, {}, True, False)

    judge_payload = {"brief": dict(brief), "agent_outputs": dict(outputs)}
    reviews: dict[str, dict] = {}
    for role in JUDGE_ROLES:
        review = _validated_result(role, judges[role](judge_payload))
        decision = review.get("decision")
        if decision not in ("approve", "revise", "reject"):
            raise ValueError(f"{role} must return approve, revise, or reject")
        reviews[role] = review

    passed = all(reviews[r]["decision"] == "approve" for r in JUDGE_ROLES)
    return TeamResult(
        "ready_for_human_approval" if passed else "judge_review_required",
        outputs,
        reviews,
        True,
        False,
    )
