"""Validated domain models for advanced decision-simulation scenarios."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
STRATEGIES = frozenset(
    {
        "expected_value",
        "risk_averse",
        "risk_seeking",
        "lower_confidence",
        "cvar_robust",
        "random",
    }
)
DISTRIBUTIONS = frozenset({"normal", "uniform", "triangular", "lognormal"})
MAX_ALTERNATIVES = 20
MAX_AGENTS = 25
MAX_ITERATIONS = 100_000
MAX_WORK_UNITS = 5_000_000


class ScenarioValidationError(ValueError):
    """Raised when scenario input is malformed or outside supported limits."""


def _mapping(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ScenarioValidationError(f"'{field}' must be an object.")
    return value


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ScenarioValidationError(
            f"'{field}' must start with a letter or number and contain only "
            "letters, numbers, underscores, or hyphens (maximum 40 characters)."
        )
    return value


def _text(value: Any, field: str, maximum: int, *, optional: bool = False) -> str:
    if optional and (value is None or value == ""):
        return ""
    if not isinstance(value, str) or not value.strip():
        raise ScenarioValidationError(f"'{field}' must be a non-empty string.")
    cleaned = value.strip()
    if len(cleaned) > maximum:
        raise ScenarioValidationError(f"'{field}' must be at most {maximum} characters.")
    return cleaned


def _number(value: Any, field: str, *, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioValidationError(f"'{field}' must be a number.")
    number = float(value)
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise ScenarioValidationError(
            f"'{field}' must be finite and between {minimum:g} and {maximum:g}."
        )
    return number


def _only_keys(data: dict[str, Any], allowed: set[str], field: str) -> None:
    unexpected = sorted(set(data) - allowed)
    if unexpected:
        raise ScenarioValidationError(
            f"Unexpected field(s) in '{field}': {', '.join(unexpected)}."
        )


@dataclass(frozen=True, slots=True)
class Alternative:
    id: str
    name: str
    expected_value: float
    volatility: float = 0.0
    distribution: str = "normal"

    @classmethod
    def from_dict(cls, value: Any, index: int) -> "Alternative":
        field = f"alternatives[{index}]"
        data = _mapping(value, field)
        _only_keys(
            data,
            {"id", "name", "expected_value", "volatility", "distribution"},
            field,
        )
        if "expected_value" not in data:
            raise ScenarioValidationError(f"'{field}.expected_value' is required.")
        expected_value = _number(
            data["expected_value"],
            f"{field}.expected_value",
            minimum=-1_000_000,
            maximum=1_000_000,
        )
        volatility = _number(
            data.get("volatility", 0),
            f"{field}.volatility",
            minimum=0,
            maximum=1_000_000,
        )
        distribution = data.get("distribution", "normal")
        if not isinstance(distribution, str) or distribution not in DISTRIBUTIONS:
            choices = ", ".join(sorted(DISTRIBUTIONS))
            raise ScenarioValidationError(
                f"'{field}.distribution' must be one of: {choices}."
            )
        if distribution == "lognormal":
            if expected_value <= 0:
                raise ScenarioValidationError(
                    f"'{field}.expected_value' must be greater than zero for a lognormal distribution."
                )
            coefficient_of_variation = volatility / expected_value
            if not math.isfinite(coefficient_of_variation) or coefficient_of_variation > 1_000:
                raise ScenarioValidationError(
                    f"'{field}.volatility / expected_value' must not exceed 1000 for lognormal stability."
                )
        return cls(
            id=_identifier(data.get("id"), f"{field}.id"),
            name=_text(data.get("name"), f"{field}.name", 80),
            expected_value=expected_value,
            volatility=volatility,
            distribution=distribution,
        )


@dataclass(frozen=True, slots=True)
class Agent:
    id: str
    name: str
    strategy: str
    risk_factor: float = 1.0

    @classmethod
    def from_dict(cls, value: Any, index: int) -> "Agent":
        field = f"agents[{index}]"
        data = _mapping(value, field)
        _only_keys(data, {"id", "name", "strategy", "risk_factor"}, field)
        strategy = data.get("strategy")
        if not isinstance(strategy, str) or strategy not in STRATEGIES:
            choices = ", ".join(sorted(STRATEGIES))
            raise ScenarioValidationError(f"'{field}.strategy' must be one of: {choices}.")
        return cls(
            id=_identifier(data.get("id"), f"{field}.id"),
            name=_text(data.get("name"), f"{field}.name", 80),
            strategy=strategy,
            risk_factor=_number(
                data.get("risk_factor", 1),
                f"{field}.risk_factor",
                minimum=0,
                maximum=5,
            ),
        )


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    alternatives: tuple[Alternative, ...]
    agents: tuple[Agent, ...]
    description: str = ""
    loss_threshold: float = 0.0

    @classmethod
    def from_dict(cls, value: Any) -> "Scenario":
        data = _mapping(value, "scenario")
        _only_keys(
            data,
            {"name", "description", "alternatives", "agents", "loss_threshold"},
            "scenario",
        )
        name = _text(data.get("name"), "name", 120)
        description = _text(data.get("description", ""), "description", 500, optional=True)
        loss_threshold = _number(
            data.get("loss_threshold", 0),
            "loss_threshold",
            minimum=-1_000_000,
            maximum=1_000_000,
        )
        raw_alternatives = data.get("alternatives")
        raw_agents = data.get("agents")
        if not isinstance(raw_alternatives, list):
            raise ScenarioValidationError("'alternatives' must be an array.")
        if not 2 <= len(raw_alternatives) <= MAX_ALTERNATIVES:
            raise ScenarioValidationError(
                f"A scenario must contain between 2 and {MAX_ALTERNATIVES} alternatives."
            )
        if not isinstance(raw_agents, list):
            raise ScenarioValidationError("'agents' must be an array.")
        if not 1 <= len(raw_agents) <= MAX_AGENTS:
            raise ScenarioValidationError(
                f"A scenario must contain between 1 and {MAX_AGENTS} agents."
            )

        alternatives = tuple(
            Alternative.from_dict(item, index) for index, item in enumerate(raw_alternatives)
        )
        agents = tuple(Agent.from_dict(item, index) for index, item in enumerate(raw_agents))
        _unique_ids((item.id for item in alternatives), "alternative")
        _unique_ids((item.id for item in agents), "agent")
        return cls(
            name=name,
            description=description,
            alternatives=alternatives,
            agents=agents,
            loss_threshold=loss_threshold,
        )


def _unique_ids(values: Any, label: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise ScenarioValidationError(f"Duplicate {label} id: '{value}'.")
        seen.add(value)


def validate_workload(scenario: Scenario, iterations: int) -> None:
    if isinstance(iterations, bool) or not isinstance(iterations, int):
        raise ScenarioValidationError("'iterations' must be an integer.")
    if not 1 <= iterations <= MAX_ITERATIONS:
        raise ScenarioValidationError(f"'iterations' must be between 1 and {MAX_ITERATIONS}.")
    work = iterations * len(scenario.agents) * len(scenario.alternatives)
    if work > MAX_WORK_UNITS:
        raise ScenarioValidationError(
            "Requested simulation is too large. Reduce iterations, agents, or alternatives "
            f"so their product is at most {MAX_WORK_UNITS:,}."
        )
