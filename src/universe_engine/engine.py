"""Deterministic, reproducible Monte Carlo decision-policy simulation."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any

from .models import Agent, Alternative, Scenario, validate_workload


@dataclass(frozen=True, slots=True)
class AgentSummary:
    agent_id: str
    agent_name: str
    strategy: str
    risk_factor: float
    average_reward: float
    reward_std_dev: float
    reward_min: float
    reward_max: float
    average_regret: float
    optimal_decision_rate: float
    confidence_interval_95: tuple[float, float]
    decisions: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "strategy": self.strategy,
            "risk_factor": round(self.risk_factor, 6),
            "average_reward": round(self.average_reward, 6),
            "reward_std_dev": round(self.reward_std_dev, 6),
            "reward_min": round(self.reward_min, 6),
            "reward_max": round(self.reward_max, 6),
            "average_regret": round(self.average_regret, 6),
            "optimal_decision_rate": round(self.optimal_decision_rate, 6),
            "confidence_interval_95": [
                round(self.confidence_interval_95[0], 6),
                round(self.confidence_interval_95[1], 6),
            ],
            "decisions": self.decisions,
        }


@dataclass(frozen=True, slots=True)
class SimulationResult:
    scenario_name: str
    iterations: int
    seed: int
    average_oracle_reward: float
    agents: tuple[AgentSummary, ...]
    ranking: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_name": self.scenario_name,
            "iterations": self.iterations,
            "seed": self.seed,
            "average_oracle_reward": round(self.average_oracle_reward, 6),
            "ranking": list(self.ranking),
            "agents": [summary.to_dict() for summary in self.agents],
        }


def _score(agent: Agent, alternative: Alternative) -> float:
    if agent.strategy == "expected_value":
        return alternative.expected_value
    if agent.strategy == "risk_averse":
        return alternative.expected_value - agent.risk_factor * alternative.volatility
    if agent.strategy == "risk_seeking":
        return alternative.expected_value + agent.risk_factor * alternative.volatility
    if agent.strategy == "lower_confidence":
        return alternative.expected_value - 1.645 * agent.risk_factor * alternative.volatility
    raise ValueError(f"Strategy '{agent.strategy}' does not have a deterministic score.")


def _choose(agent: Agent, alternatives: tuple[Alternative, ...], rng: random.Random) -> int:
    if agent.strategy == "random":
        return rng.randrange(len(alternatives))
    # max() preserves the first alternative on exact ties, making tie-breaking stable.
    return max(range(len(alternatives)), key=lambda i: _score(agent, alternatives[i]))


def run_simulation(scenario: Scenario, iterations: int = 1_000, seed: int = 42) -> SimulationResult:
    """Run a Monte Carlo comparison and return per-agent performance metrics.

    A single outcome vector is sampled per iteration and shared by every agent.
    This common-random-numbers design makes policy comparisons fairer: agents
    face the same simulated world in each iteration.
    """
    validate_workload(scenario, iterations)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("'seed' must be an integer.")
    if not -(2**63) <= seed < 2**63:
        raise ValueError("'seed' must fit in a signed 64-bit integer.")

    rng = random.Random(seed)
    policy_rngs = [
        random.Random(seed + (index + 1) * 0x9E3779B97F4A7C15)
        for index in range(len(scenario.agents))
    ]
    totals = [0.0] * len(scenario.agents)
    squared_totals = [0.0] * len(scenario.agents)
    regrets = [0.0] * len(scenario.agents)
    minima = [math.inf] * len(scenario.agents)
    maxima = [-math.inf] * len(scenario.agents)
    optimal = [0] * len(scenario.agents)
    decisions = [[0] * len(scenario.alternatives) for _ in scenario.agents]
    oracle_total = 0.0

    for _ in range(iterations):
        outcomes = [
            rng.gauss(item.expected_value, item.volatility) if item.volatility else item.expected_value
            for item in scenario.alternatives
        ]
        oracle_index = max(range(len(outcomes)), key=outcomes.__getitem__)
        oracle_reward = outcomes[oracle_index]
        oracle_total += oracle_reward

        for index, agent in enumerate(scenario.agents):
            choice = _choose(agent, scenario.alternatives, policy_rngs[index])
            reward = outcomes[choice]
            totals[index] += reward
            squared_totals[index] += reward * reward
            regrets[index] += oracle_reward - reward
            minima[index] = min(minima[index], reward)
            maxima[index] = max(maxima[index], reward)
            optimal[index] += reward == oracle_reward
            decisions[index][choice] += 1

    summaries: list[AgentSummary] = []
    for index, agent in enumerate(scenario.agents):
        mean = totals[index] / iterations
        variance = max(0.0, squared_totals[index] / iterations - mean * mean)
        deviation = math.sqrt(variance)
        margin = 1.96 * deviation / math.sqrt(iterations)
        summaries.append(
            AgentSummary(
                agent_id=agent.id,
                agent_name=agent.name,
                strategy=agent.strategy,
                risk_factor=agent.risk_factor,
                average_reward=mean,
                reward_std_dev=deviation,
                reward_min=minima[index],
                reward_max=maxima[index],
                average_regret=regrets[index] / iterations,
                optimal_decision_rate=optimal[index] / iterations,
                confidence_interval_95=(mean - margin, mean + margin),
                decisions={
                    alternative.id: decisions[index][alt_index]
                    for alt_index, alternative in enumerate(scenario.alternatives)
                },
            )
        )

    summaries.sort(key=lambda item: (-item.average_reward, item.average_regret, item.agent_id))
    return SimulationResult(
        scenario_name=scenario.name,
        iterations=iterations,
        seed=seed,
        average_oracle_reward=oracle_total / iterations,
        agents=tuple(summaries),
        ranking=tuple(item.agent_id for item in summaries),
    )
