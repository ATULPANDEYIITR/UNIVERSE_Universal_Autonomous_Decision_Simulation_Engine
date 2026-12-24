"""Reproducible Monte Carlo engine with distribution-aware tail-risk analysis."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any

from .models import Agent, Alternative, Scenario, validate_workload

TAIL_PROBABILITY = 0.05
_NORMAL_Z_05 = -1.6448536269514722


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
    median_reward: float
    percentile_05: float
    percentile_95: float
    expected_shortfall_05: float
    loss_probability: float
    downside_deviation: float
    sortino_ratio: float | None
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
            "median_reward": round(self.median_reward, 6),
            "percentile_05": round(self.percentile_05, 6),
            "percentile_95": round(self.percentile_95, 6),
            "expected_shortfall_05": round(self.expected_shortfall_05, 6),
            "loss_probability": round(self.loss_probability, 6),
            "downside_deviation": round(self.downside_deviation, 6),
            "sortino_ratio": None if self.sortino_ratio is None else round(self.sortino_ratio, 6),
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
    loss_threshold: float
    alternative_distributions: dict[str, str]
    average_oracle_reward: float
    agents: tuple[AgentSummary, ...]
    ranking: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_name": self.scenario_name,
            "iterations": self.iterations,
            "seed": self.seed,
            "average_oracle_reward": round(self.average_oracle_reward, 6),
            "assumptions": {
                "loss_threshold": round(self.loss_threshold, 6),
                "tail_probability": TAIL_PROBABILITY,
                "alternative_distributions": self.alternative_distributions,
            },
            "ranking": list(self.ranking),
            "agents": [summary.to_dict() for summary in self.agents],
        }


def _normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def _lower_tail_expected_reward(alternative: Alternative) -> float:
    """Analytical lower 5% expected shortfall for the configured distribution."""
    mean = alternative.expected_value
    deviation = alternative.volatility
    if deviation == 0:
        return mean
    if alternative.distribution == "normal":
        density = math.exp(-0.5 * _NORMAL_Z_05**2) / math.sqrt(2.0 * math.pi)
        return mean - deviation * density / TAIL_PROBABILITY
    if alternative.distribution == "uniform":
        return mean - math.sqrt(3.0) * deviation * (1.0 - TAIL_PROBABILITY)
    if alternative.distribution == "triangular":
        penalty = math.sqrt(6.0) * (
            1.0 - (2.0 / 3.0) * math.sqrt(2.0 * TAIL_PROBABILITY)
        )
        return mean - penalty * deviation
    if alternative.distribution == "lognormal":
        sigma_squared = math.log1p((deviation / mean) ** 2)
        sigma = math.sqrt(sigma_squared)
        return mean * _normal_cdf(_NORMAL_Z_05 - sigma) / TAIL_PROBABILITY
    raise ValueError(f"Unsupported distribution: {alternative.distribution}")


def _score(agent: Agent, alternative: Alternative) -> float:
    mean = alternative.expected_value
    deviation = alternative.volatility
    risk = agent.risk_factor
    if agent.strategy == "expected_value":
        return mean
    if agent.strategy == "risk_averse":
        return mean - risk * deviation
    if agent.strategy == "risk_seeking":
        return mean + risk * deviation
    if agent.strategy == "lower_confidence":
        return mean - 1.645 * risk * deviation
    if agent.strategy == "cvar_robust":
        lower_tail = _lower_tail_expected_reward(alternative)
        return mean - risk * (mean - lower_tail)
    raise ValueError(f"Strategy '{agent.strategy}' does not have a deterministic score.")


def _sample_outcome(alternative: Alternative, rng: random.Random) -> float:
    """Sample one realization while preserving configured arithmetic moments."""
    mean = alternative.expected_value
    deviation = alternative.volatility
    if deviation == 0:
        return mean
    if alternative.distribution == "normal":
        return rng.gauss(mean, deviation)
    if alternative.distribution == "uniform":
        half_width = math.sqrt(3.0) * deviation
        return rng.uniform(mean - half_width, mean + half_width)
    if alternative.distribution == "triangular":
        half_width = math.sqrt(6.0) * deviation
        return rng.triangular(mean - half_width, mean + half_width, mean)
    if alternative.distribution == "lognormal":
        sigma_squared = math.log1p((deviation / mean) ** 2)
        sigma = math.sqrt(sigma_squared)
        mu = math.log(mean) - sigma_squared / 2.0
        return rng.lognormvariate(mu, sigma)
    raise ValueError(f"Unsupported distribution: {alternative.distribution}")


def _quantile(sorted_values: list[float], probability: float) -> float:
    """Return a linearly interpolated sample quantile (Hyndman-Fan type 7)."""
    if not sorted_values:
        raise ValueError("Quantiles require at least one observation.")
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    fraction = position - lower
    return sorted_values[lower] + fraction * (sorted_values[upper] - sorted_values[lower])

def _empirical_expected_shortfall(sorted_values: list[float], probability: float) -> float:
    """Average the lowest probability mass, weighting a fractional boundary sample."""
    if not sorted_values:
        raise ValueError("Expected shortfall requires at least one observation.")
    if not 0 < probability <= 1:
        raise ValueError("Tail probability must be in (0, 1].")
    tail_mass = max(1.0, len(sorted_values) * probability)
    full_count = math.floor(tail_mass)
    fractional_weight = tail_mass - full_count
    total = math.fsum(sorted_values[:full_count])
    if fractional_weight and full_count < len(sorted_values):
        total += fractional_weight * sorted_values[full_count]
    return total / tail_mass


def _choose(agent: Agent, alternatives: tuple[Alternative, ...], rng: random.Random) -> int:
    if agent.strategy == "random":
        return rng.randrange(len(alternatives))
    # max() preserves the first alternative on exact ties, making tie-breaking stable.
    return max(range(len(alternatives)), key=lambda i: _score(agent, alternatives[i]))


def run_simulation(scenario: Scenario, iterations: int = 1_000, seed: int = 42) -> SimulationResult:
    """Run a seeded policy comparison and return reward, regret, and tail-risk metrics.

    One outcome vector is sampled per iteration and shared across every agent
    (common random numbers). Random policies use isolated deterministic streams.
    Per-agent observations are retained only for exact sample quantiles and the
    empirical lower-tail expected shortfall; the validated workload cap bounds them.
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
    agent_count = len(scenario.agents)
    alternative_count = len(scenario.alternatives)
    means = [0.0] * agent_count
    m2 = [0.0] * agent_count
    regrets = [0.0] * agent_count
    downside_squares = [0.0] * agent_count
    loss_counts = [0] * agent_count
    minima = [math.inf] * agent_count
    maxima = [-math.inf] * agent_count
    optimal = [0] * agent_count
    observations: list[list[float]] = [[] for _ in scenario.agents]
    decisions = [[0] * alternative_count for _ in scenario.agents]
    oracle_total = 0.0

    for iteration in range(1, iterations + 1):
        outcomes = [_sample_outcome(item, rng) for item in scenario.alternatives]
        oracle_reward = max(outcomes)
        oracle_total += oracle_reward

        for index, agent in enumerate(scenario.agents):
            choice = _choose(agent, scenario.alternatives, policy_rngs[index])
            reward = outcomes[choice]
            observations[index].append(reward)
            delta = reward - means[index]
            means[index] += delta / iteration
            m2[index] += delta * (reward - means[index])
            regrets[index] += oracle_reward - reward
            minima[index] = min(minima[index], reward)
            maxima[index] = max(maxima[index], reward)
            if reward < scenario.loss_threshold:
                loss_counts[index] += 1
            downside = min(0.0, reward - scenario.loss_threshold)
            downside_squares[index] += downside * downside
            optimal[index] += reward == oracle_reward
            decisions[index][choice] += 1

    summaries: list[AgentSummary] = []
    for index, agent in enumerate(scenario.agents):
        deviation = math.sqrt(max(0.0, m2[index] / iterations))
        margin = 1.96 * deviation / math.sqrt(iterations)
        ordered = sorted(observations[index])
        downside_deviation = math.sqrt(downside_squares[index] / iterations)
        sortino = (
            (means[index] - scenario.loss_threshold) / downside_deviation
            if downside_deviation > 0
            else None
        )
        lower_tail_mean = _empirical_expected_shortfall(ordered, TAIL_PROBABILITY)
        summaries.append(
            AgentSummary(
                agent_id=agent.id,
                agent_name=agent.name,
                strategy=agent.strategy,
                risk_factor=agent.risk_factor,
                average_reward=means[index],
                reward_std_dev=deviation,
                reward_min=minima[index],
                reward_max=maxima[index],
                median_reward=_quantile(ordered, 0.5),
                percentile_05=_quantile(ordered, TAIL_PROBABILITY),
                percentile_95=_quantile(ordered, 1.0 - TAIL_PROBABILITY),
                expected_shortfall_05=lower_tail_mean,
                loss_probability=loss_counts[index] / iterations,
                downside_deviation=downside_deviation,
                sortino_ratio=sortino,
                average_regret=regrets[index] / iterations,
                optimal_decision_rate=optimal[index] / iterations,
                confidence_interval_95=(means[index] - margin, means[index] + margin),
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
        loss_threshold=scenario.loss_threshold,
        alternative_distributions={
            alternative.id: alternative.distribution for alternative in scenario.alternatives
        },
        average_oracle_reward=oracle_total / iterations,
        agents=tuple(summaries),
        ranking=tuple(item.agent_id for item in summaries),
    )
