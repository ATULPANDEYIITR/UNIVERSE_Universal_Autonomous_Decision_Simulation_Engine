"""UNIVERSE: a reproducible decision-policy simulation engine."""

from .engine import AgentSummary, SimulationResult, run_simulation
from .models import Agent, Alternative, Scenario, ScenarioValidationError

__all__ = [
    "Agent",
    "AgentSummary",
    "Alternative",
    "Scenario",
    "ScenarioValidationError",
    "SimulationResult",
    "run_simulation",
]

__version__ = "1.0.0"
