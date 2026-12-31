import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.agent_team import AGENT_ROLES, JUDGE_ROLES, run_denza_team


class AgentTeamTests(unittest.TestCase):
    def providers(self):
        calls = []
        agents = {r: (lambda payload, role=r: calls.append(role) or {"status": "ok", "role": role})
                  for r in AGENT_ROLES}
        judges = {r: (lambda payload: {"decision": "approve", "evidence": "passed"})
                  for r in JUDGE_ROLES}
        return agents, judges, calls

    def test_five_agents_and_two_judges_require_human_approval(self):
        agents, judges, calls = self.providers()
        result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
        self.assertEqual(calls, list(AGENT_ROLES))
        self.assertEqual(tuple(result.judge_results), JUDGE_ROLES)
        self.assertEqual(result.status, "ready_for_human_approval")
        self.assertTrue(result.human_approval_required)
        self.assertFalse(result.published)

    def test_rejection_blocks_result(self):
        agents, judges, _ = self.providers()
        judges["oracle"] = lambda payload: {"decision": "reject"}
        result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
        self.assertEqual(result.status, "rejected_by_judge")
        self.assertFalse(result.published)

    def test_agent_block_stops_later_stages(self):
        agents, judges, calls = self.providers()
        agents["creator"] = lambda payload: {"status": "blocked"}
        result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
        self.assertEqual(result.status, "blocked_by_agent")
        self.assertEqual(calls, ["scout", "strategist"])

    def test_revision_is_bounded_and_feedback_is_returned(self):
        agents, judges, calls = self.providers()
        decisions = iter(["revise", "approve"])
        judges["sentinel"] = lambda payload: {"decision": next(decisions), "required_changes": "Add sources"}
        result = run_denza_team({"topic": "test"}, agents=agents, judges=judges, max_revisions=1)
        self.assertEqual(result.status, "ready_for_human_approval")
        self.assertEqual(len(calls), 10)

    def test_publisher_rejects_coercive_flag_values(self):
        for unsafe in (
            {"publish": "true"}, {"publish": 1}, {"published": "false"},
            {"autopost": "no"}, {"send": 0}, {"approval_required": "true"},
            {"approval_required": 1}, {"approval_required": None},
        ):
            with self.subTest(unsafe=unsafe):
                agents, judges, _ = self.providers()
                agents["publisher"] = lambda payload, value=unsafe: {"status": "ok", **value}
                result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
                self.assertEqual(result.status, "blocked_by_publishing_gate")
                self.assertTrue(result.human_approval_required)
                self.assertFalse(result.published)

    def test_missing_provider_fails_closed(self):
        agents, judges, _ = self.providers()
        del agents["editor"]
        with self.assertRaises(ValueError):
            run_denza_team({"topic": "test"}, agents=agents, judges=judges)

    def test_invalid_provider_container_fails_with_clear_error(self):
        with self.assertRaisesRegex(ValueError, "mappings"):
            run_denza_team({"topic": "test"}, agents=None, judges={})

    def test_publisher_cannot_bypass_human_approval(self):
        for unsafe in (
            {"publish": True}, {"published": True}, {"send": True},
            {"sent": True}, {"auto_publish": True}, {"autopost": True},
            {"approval_required": False},
        ):
            with self.subTest(unsafe=unsafe):
                agents, judges, _ = self.providers()
                agents["publisher"] = lambda payload, value=unsafe: {"status": "ok", **value}
                result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
                self.assertEqual(result.status, "blocked_by_publishing_gate")
                self.assertTrue(result.human_approval_required)
                self.assertFalse(result.published)
                self.assertEqual(result.judge_results, {})


if __name__ == "__main__":
    unittest.main()
