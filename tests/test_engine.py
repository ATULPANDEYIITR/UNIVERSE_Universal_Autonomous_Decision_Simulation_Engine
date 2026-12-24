import random
import statistics
import unittest

from universe_engine import Scenario, ScenarioValidationError, run_simulation
from universe_engine.engine import _lower_tail_expected_reward, _sample_outcome
from universe_engine.models import Alternative, validate_workload


def scenario_payload():
    return {
        "name": "Policy selection",
        "description": "A compact test scenario.",
        "loss_threshold": 0,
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
        self.assertEqual(scenario.alternatives[0].distribution, "normal")
        self.assertEqual(scenario.loss_threshold, 0)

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

    def test_unsupported_distribution_is_rejected(self):
        payload = scenario_payload()
        payload["alternatives"][0]["distribution"] = "exponential"
        with self.assertRaisesRegex(ScenarioValidationError, "distribution"):
            Scenario.from_dict(payload)

    def test_lognormal_requires_positive_mean(self):
        payload = scenario_payload()
        payload["alternatives"][0].update(expected_value=0, distribution="lognormal")
        with self.assertRaisesRegex(ScenarioValidationError, "greater than zero"):
            Scenario.from_dict(payload)

    def test_log_normal_coefficient_of_variation_is_bounded(self):
        payload = scenario_payload()
        payload["alternatives"][0].update(
            expected_value=0.001, volatility=100, distribution="lognormal"
        )
        with self.assertRaisesRegex(ScenarioValidationError, "must not exceed 1000"):
            Scenario.from_dict(payload)

    def test_loss_threshold_is_validated(self):
        payload = scenario_payload()
        payload["loss_threshold"] = float("inf")
        with self.assertRaisesRegex(ScenarioValidationError, "finite"):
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
        payload["alternatives"][0].update(expected_value=8, volatility=0)
        payload["alternatives"][1].update(expected_value=10, volatility=0)
        scenario = Scenario.from_dict(payload)
        result = run_simulation(scenario, iterations=20, seed=9)
        neutral = next(item for item in result.agents if item.agent_id == "neutral")
        self.assertEqual(neutral.average_reward, 10)
        self.assertEqual(neutral.reward_std_dev, 0)
        self.assertEqual(neutral.average_regret, 0)
        self.assertEqual(neutral.optimal_decision_rate, 1)
        self.assertIsNone(neutral.sortino_ratio)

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

    def test_all_four_distributions_preserve_mean_and_standard_deviation(self):
        for distribution in ("normal", "uniform", "triangular", "lognormal"):
            with self.subTest(distribution=distribution):
                payload = scenario_payload()
                payload["alternatives"][0].update(
                    expected_value=20, volatility=4, distribution=distribution
                )
                alternative = Alternative.from_dict(payload["alternatives"][0], 0)
                rng = random.Random(2026)
                values = [_sample_outcome(alternative, rng) for _ in range(20_000)]
                self.assertAlmostEqual(statistics.fmean(values), 20, delta=0.18)
                self.assertAlmostEqual(statistics.pstdev(values), 4, delta=0.22)
                if distribution == "lognormal":
                    self.assertGreater(min(values), 0)

    def test_cvar_robust_policy_prefers_lower_tail_protection(self):
        payload = scenario_payload()
        payload["alternatives"] = [
            {"id": "stable", "name": "Stable", "expected_value": 10, "volatility": 1},
            {"id": "volatile", "name": "Volatile", "expected_value": 10, "volatility": 5},
        ]
        payload["agents"] = [
            {"id": "cvar", "name": "CVaR planner", "strategy": "cvar_robust", "risk_factor": 1}
        ]
        result = run_simulation(Scenario.from_dict(payload), iterations=250, seed=19)
        self.assertEqual(result.agents[0].decisions, {"stable": 250, "volatile": 0})

    def test_cvar_score_for_normal_distribution_matches_closed_form(self):
        option = Alternative.from_dict(
            {"id": "normal", "name": "Normal", "expected_value": 10, "volatility": 2},
            0,
        )
        self.assertAlmostEqual(_lower_tail_expected_reward(option), 10 - 2 * 2.0627128, places=5)


    def test_cvar_score_for_triangular_distribution_uses_lower_tail_integral(self):
        option = Alternative.from_dict(
            {
                "id": "triangle",
                "name": "Triangle",
                "expected_value": 10,
                "volatility": 2,
                "distribution": "triangular",
            },
            0,
        )
        expected_penalty = 2 * (6 ** 0.5) * (1 - (2 / 3) * (0.1 ** 0.5))
        self.assertAlmostEqual(
            _lower_tail_expected_reward(option), 10 - expected_penalty, places=10
        )

    def test_tail_metrics_and_loss_threshold_are_consistent(self):
        payload = scenario_payload()
        payload["loss_threshold"] = 12.5
        payload["alternatives"] = [
            {"id": "chosen", "name": "Chosen", "expected_value": 12, "volatility": 0},
            {"id": "other", "name": "Other", "expected_value": 11, "volatility": 0},
        ]
        payload["agents"] = [{"id": "agent", "name": "Agent", "strategy": "expected_value"}]
        summary = run_simulation(Scenario.from_dict(payload), iterations=20, seed=3).agents[0]
        self.assertEqual(summary.loss_probability, 1)
        self.assertEqual(summary.downside_deviation, 0.5)
        self.assertEqual(summary.sortino_ratio, -1)
        self.assertEqual(summary.expected_shortfall_05, 12)
        self.assertEqual(summary.percentile_05, 12)
        self.assertEqual(summary.median_reward, 12)
        self.assertEqual(summary.percentile_95, 12)

    def test_tail_metrics_report_zero_loss_probability_and_no_sortino_when_no_downside(self):
        payload = scenario_payload()
        payload["alternatives"] = [
            {"id": "a", "name": "A", "expected_value": 10, "volatility": 0},
            {"id": "b", "name": "B", "expected_value": 20, "volatility": 0},
        ]
        payload["agents"] = [{"id": "agent", "name": "Agent", "strategy": "expected_value"}]
        summary = run_simulation(Scenario.from_dict(payload), iterations=25, seed=4).agents[0]
        self.assertEqual(summary.loss_probability, 0)
        self.assertIsNone(summary.sortino_ratio)

    def test_empirical_expected_shortfall_uses_worst_five_percent(self):
        payload = scenario_payload()
        payload["alternatives"] = [
            {"id": "good", "name": "Good", "expected_value": 10, "volatility": 0},
            {"id": "bad", "name": "Bad", "expected_value": 0, "volatility": 0},
        ]
        payload["agents"] = [{"id": "agent", "name": "Random", "strategy": "random"}]
        summary = run_simulation(Scenario.from_dict(payload), iterations=1_000, seed=5).agents[0]
        self.assertEqual(summary.expected_shortfall_05, 0)
        self.assertGreater(summary.loss_probability, 0.4)


    def test_empirical_shortfall_weights_partial_tail_sample(self):
        from universe_engine.engine import _empirical_expected_shortfall

        self.assertAlmostEqual(
            _empirical_expected_shortfall([1.0, 2.0, 3.0, 4.0], 0.375),
            (1.0 + 0.5 * 2.0) / 1.5,
        )
        self.assertEqual(_empirical_expected_shortfall([1.0, 2.0, 3.0], 0.05), 1.0)

    def test_result_serialization_exposes_assumptions_and_risk_metrics(self):
        result = run_simulation(self.scenario, iterations=15, seed=42).to_dict()
        self.assertEqual(result["assumptions"]["tail_probability"], 0.05)
        self.assertEqual(result["assumptions"]["alternative_distributions"]["safe"], "normal")
        self.assertIn("expected_shortfall_05", result["agents"][0])
        self.assertIn("sortino_ratio", result["agents"][0])


if __name__ == "__main__":
    unittest.main()
