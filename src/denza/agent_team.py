"""Provider-injected 5-agent + 2-judge DENZA workflow.

No model provider is bundled. Deployments must inject independently configured
callables. Both judges must approve before a result enters a human approval queue.
This module never publishes content.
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
    revision_rounds: int = 0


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
    max_revisions: int = 2,
) -> TeamResult:
    """Run five specialist stages and two independent judges with bounded retries.

    Judge 'revise' decisions feed evidence back into the next agent pass. Any
    'reject' or blocked agent fails closed. 'approve' from both judges only
    makes the work eligible for explicit human approval; it does not publish.
    """
    if not isinstance(brief, Mapping) or not brief:
        raise ValueError("A non-empty project brief is required")
    if isinstance(max_revisions, bool) or not isinstance(max_revisions, int) or not 0 <= max_revisions <= 5:
        raise ValueError("max_revisions must be an integer from 0 to 5")
    if set(agents) != set(AGENT_ROLES):
        raise ValueError("All five configured agent providers are required")
    if set(judges) != set(JUDGE_ROLES):
        raise ValueError("Both independent judge providers are required")
    if not all(callable(agents[r]) for r in AGENT_ROLES):
        raise TypeError("Every agent must be a configured callable")
    if not all(callable(judges[r]) for r in JUDGE_ROLES):
        raise TypeError("Both judges must be configured callables")

    revision_context: list[dict] = []
    last_outputs: dict[str, dict] = {}
    last_reviews: dict[str, dict] = {}

    for revision_round in range(max_revisions + 1):
        outputs: dict[str, dict] = {}
        for role in AGENT_ROLES:
            payload = {
                "brief": dict(brief),
                "prior_outputs": dict(outputs),
                "revision_feedback": list(revision_context),
                "role": role,
            }
            result = _validated_result(role, agents[role](payload))
            outputs[role] = result
            if result.get("status", "ok") != "ok":
                return TeamResult("blocked_by_agent", outputs, {}, True, False, revision_round)
        last_outputs = outputs

        judge_payload = {"brief": dict(brief), "agent_outputs": dict(outputs)}
        reviews: dict[str, dict] = {}
        for role in JUDGE_ROLES:
            review = _validated_result(role, judges[role](judge_payload))
            decision = review.get("decision")
            if decision not in ("approve", "revise", "reject"):
                raise ValueError(f"{role} must return approve, revise, or reject")
            reviews[role] = review
        last_reviews = reviews

        if any(reviews[r]["decision"] == "reject" for r in JUDGE_ROLES):
            return TeamResult("rejected_by_judge", outputs, reviews, True, False, revision_round)
        if all(reviews[r]["decision"] == "approve" for r in JUDGE_ROLES):
            return TeamResult("ready_for_human_approval", outputs, reviews, True, False, revision_round)

        if revision_round < max_revisions:
            revision_context = [
                {"judge": role, "decision": reviews[role]["decision"],
                 "evidence": str(reviews[role].get("evidence", ""))[:1000],
                 "required_changes": str(reviews[role].get("required_changes", ""))[:1000]}
                for role in JUDGE_ROLES if reviews[role]["decision"] == "revise"
            ]

    return TeamResult("revision_limit_reached", last_outputs, last_reviews, True, False, max_revisions)
