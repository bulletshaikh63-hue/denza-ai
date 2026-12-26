import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.agent_team import AGENT_ROLES, JUDGE_ROLES, run_denza_team


class DenzaAgentTeamTests(unittest.TestCase):
    def providers(self, judge_decision="approve"):
        calls = []
        agents = {
            role: (lambda payload, name=role: calls.append(name) or {"status": "ok", "role": name})
            for role in AGENT_ROLES
        }
        judges = {
            role: (lambda payload, name=role: {"decision": judge_decision, "evidence": name})
            for role in JUDGE_ROLES
        }
        return agents, judges, calls

    def test_runs_five_stages_then_two_independent_judges(self):
        agents, judges, calls = self.providers()
        result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
        self.assertEqual(calls, list(AGENT_ROLES))
        self.assertEqual(tuple(result.judge_results), JUDGE_ROLES)
        self.assertEqual(result.status, "ready_for_human_approval")
        self.assertTrue(result.human_approval_required)
        self.assertFalse(result.published)

    def test_either_judge_can_block_human_approval_queue(self):
        agents, judges, _ = self.providers()
        judges["oracle"] = lambda payload: {"decision": "revise"}
        result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
        self.assertEqual(result.status, "judge_review_required")
        self.assertFalse(result.published)

    def test_agent_block_stops_later_stages_and_judges(self):
        agents, judges, calls = self.providers()
        agents["creator"] = lambda payload: {"status": "blocked"}
        result = run_denza_team({"topic": "test"}, agents=agents, judges=judges)
        self.assertEqual(result.status, "blocked_by_agent")
        self.assertEqual(calls, ["scout", "strategist"])
        self.assertEqual(result.judge_results, {})

    def test_missing_provider_fails_closed(self):
        agents, judges, _ = self.providers()
        del agents["editor"]
        with self.assertRaises(ValueError):
            run_denza_team({"topic": "test"}, agents=agents, judges=judges)

    def test_invalid_judge_decision_is_rejected(self):
        agents, judges, _ = self.providers()
        judges["sentinel"] = lambda payload: {"decision": "looks-good"}
        with self.assertRaises(ValueError):
            run_denza_team({"topic": "test"}, agents=agents, judges=judges)


if __name__ == "__main__":
    unittest.main()
