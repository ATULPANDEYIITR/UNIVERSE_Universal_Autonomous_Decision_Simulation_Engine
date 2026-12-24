import unittest

from universe_engine import Scenario, ScenarioValidationError, run_simulation
from universe_engine.models import validate_workload


def scenario_payload():
    return {
        "name": "Policy selection",
        "description": "A compact test scenario.",
        "alternatives": [
            {"id": "safe", "name": "Safe option", "expected_value": 10, "volatility": 0},
            {"id": "risky", "name": "Risky option", "expected_value": 13, "volatility": 10},
        ],
        "agents": [
            {"id": "neutral", "name": "Neutral", "strategy": "expected_value"},
            {"id": "cautious", "name": "Cautious", "strategy": "risk_averse", "risk_factor": 1},
            {"id": "seeker", "name": "Seeker", "strategy": "risk_seeking", "risk_factor": 1},
            {"id": "robust", "name": "Robust", "strategy": "lower_confidence", "risk_factor": 1},
        ],
    }


class ScenarioModelTests(unittest.TestCase):
    def test_valid_scenario_is_parsed(self):
        scenario = Scenario.from_dict(scenario_payload())
        self.assertEqual(scenario.name, "Policy selection")
        self.assertEqual(len(scenario.alternatives), 2)
        self.assertEqual(len(scenario.agents), 4)

    def test_duplicate_ids_are_rejected(self):
        payload = scenario_payload()
        payload["agents"][1]["id"] = payload["agents"][0]["id"]
        with self.assertRaisesRegex(ScenarioValidationError, "Duplicate agent id"):
            Scenario.from_dict(payload)

    def test_unknown_fields_are_rejected(self):
        payload = scenario_payload()
        payload["unintended"] = True
        with self.assertRaisesRegex(ScenarioValidationError, "Unexpected field"):
            Scenario.from_dict(payload)

    def test_non_finite_values_are_rejected(self):
        payload = scenario_payload()
        payload["alternatives"][0]["expected_value"] = float("nan")
        with self.assertRaisesRegex(ScenarioValidationError, "finite"):
            Scenario.from_dict(payload)

    def test_booleans_are_not_numbers(self):
        payload = scenario_payload()
        payload["alternatives"][0]["expected_value"] = True
        with self.assertRaisesRegex(ScenarioValidationError, "must be a number"):
            Scenario.from_dict(payload)

    def test_unsupported_strategy_is_rejected(self):
        payload = scenario_payload()
        payload["agents"][0]["strategy"] = "magic"
        with self.assertRaisesRegex(ScenarioValidationError, "must be one of"):
            Scenario.from_dict(payload)

    def test_scenario_cardinality_is_enforced(self):
        payload = scenario_payload()
        payload["alternatives"] = payload["alternatives"][:1]
        with self.assertRaisesRegex(ScenarioValidationError, "between 2"):
            Scenario.from_dict(payload)


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.scenario = Scenario.from_dict(scenario_payload())

    def test_same_seed_produces_identical_results(self):
        first = run_simulation(self.scenario, iterations=250, seed=7).to_dict()
        second = run_simulation(self.scenario, iterations=250, seed=7).to_dict()
        self.assertEqual(first, second)

    def test_different_seed_changes_uncertain_outcomes(self):
        first = run_simulation(self.scenario, iterations=250, seed=7).to_dict()
        second = run_simulation(self.scenario, iterations=250, seed=8).to_dict()
        self.assertNotEqual(first["average_oracle_reward"], second["average_oracle_reward"])

    def test_policies_follow_their_risk_preferences(self):
        result = run_simulation(self.scenario, iterations=100, seed=11)
        summaries = {summary.agent_id: summary for summary in result.agents}
        self.assertEqual(summaries["neutral"].decisions, {"safe": 0, "risky": 100})
        self.assertEqual(summaries["cautious"].decisions, {"safe": 100, "risky": 0})
        self.assertEqual(summaries["seeker"].decisions, {"safe": 0, "risky": 100})
        self.assertEqual(summaries["robust"].decisions, {"safe": 100, "risky": 0})

    def test_zero_volatility_is_exact(self):
        payload = scenario_payload()
        payload["alternatives"][0]["expected_value"] = 8
        payload["alternatives"][0]["volatility"] = 0
        payload["alternatives"][1]["expected_value"] = 10
        payload["alternatives"][1]["volatility"] = 0
        scenario = Scenario.from_dict(payload)
        result = run_simulation(scenario, iterations=20, seed=9)
        neutral = next(item for item in result.agents if item.agent_id == "neutral")
        self.assertEqual(neutral.average_reward, 10)
        self.assertEqual(neutral.reward_std_dev, 0)
        self.assertEqual(neutral.average_regret, 0)
        self.assertEqual(neutral.optimal_decision_rate, 1)

    def test_equal_best_outcomes_are_all_counted_as_optimal(self):
        payload = scenario_payload()
        for option in payload["alternatives"]:
            option["expected_value"] = 5
            option["volatility"] = 0
        scenario = Scenario.from_dict(payload)
        result = run_simulation(scenario, iterations=10, seed=3)
        self.assertTrue(all(item.optimal_decision_rate == 1 for item in result.agents))
        self.assertTrue(all(item.average_regret == 0 for item in result.agents))

    def test_random_policy_distributes_decisions(self):
        payload = scenario_payload()
        payload["agents"] = [{"id": "random", "name": "Random", "strategy": "random"}]
        scenario = Scenario.from_dict(payload)
        summary = run_simulation(scenario, iterations=1_000, seed=123).agents[0]
        self.assertEqual(sum(summary.decisions.values()), 1_000)
        self.assertGreater(summary.decisions["safe"], 400)
        self.assertGreater(summary.decisions["risky"], 400)

    def test_invalid_iterations_are_rejected(self):
        for count in (0, -1, 100_001, True, 2.5):
            with self.subTest(count=count), self.assertRaises(ScenarioValidationError):
                run_simulation(self.scenario, iterations=count)

    def test_workload_guard_rejects_excessive_runs(self):
        payload = scenario_payload()
        payload["alternatives"] = [
            {"id": f"option-{index}", "name": f"Option {index}", "expected_value": index, "volatility": 1}
            for index in range(20)
        ]
        payload["agents"] = [
            {"id": f"agent-{index}", "name": f"Agent {index}", "strategy": "expected_value"}
            for index in range(25)
        ]
        large = Scenario.from_dict(payload)
        with self.assertRaisesRegex(ScenarioValidationError, "too large"):
            validate_workload(large, 10_001)

    def test_seed_must_fit_signed_64_bits(self):
        with self.assertRaisesRegex(ValueError, "64-bit"):
            run_simulation(self.scenario, iterations=2, seed=2**63)

    def test_results_are_ranked_by_reward(self):
        result = run_simulation(self.scenario, iterations=100, seed=15)
        rewards = [item.average_reward for item in result.agents]
        self.assertEqual(rewards, sorted(rewards, reverse=True))
        self.assertEqual(set(result.ranking), {"neutral", "cautious", "seeker", "robust"})


if __name__ == "__main__":
    unittest.main()
