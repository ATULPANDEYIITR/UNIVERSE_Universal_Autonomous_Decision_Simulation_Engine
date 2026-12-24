"""Command-line interface for scenario validation, simulation, and serving."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .api import serve
from .engine import run_simulation
from .models import Scenario, ScenarioValidationError
from .sample import load_sample_scenario


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="universe",
        description="Reproducible Monte Carlo simulation for autonomous decision policies.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run a decision-policy simulation")
    run.add_argument("--scenario", type=Path, help="scenario JSON file; defaults to the bundled example")
    run.add_argument("--iterations", type=int, default=1_000, help="simulation iterations (default: 1000)")
    run.add_argument("--seed", type=int, default=42, help="signed 64-bit random seed (default: 42)")
    run.add_argument("--format", choices=("table", "json"), default="table")
    run.add_argument("--output", type=Path, help="write JSON results to this file")

    validate = commands.add_parser("validate", help="validate a scenario JSON file")
    validate.add_argument("scenario", type=Path)

    server = commands.add_parser("serve", help="start the local interactive dashboard")
    server.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    server.add_argument("--port", type=int, default=8000, help="TCP port (default: 8000)")
    return parser


def _load_scenario(path: Path | None) -> Scenario:
    if path is None:
        return load_sample_scenario()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"Unable to read scenario file '{path}': {error.strerror or error}.") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in '{path}' at line {error.lineno}, column {error.colno}.") from error
    return Scenario.from_dict(payload)


def _format_table(result: dict[str, object]) -> str:
    agents = result["agents"]
    assert isinstance(agents, list)
    lines = [
        f"Scenario: {result['scenario_name']}",
        f"Iterations: {result['iterations']:,}  |  Seed: {result['seed']}",
        f"Average oracle reward: {result['average_oracle_reward']:.3f}",
        "",
        f"{'Agent':<25} {'Strategy':<16} {'Mean':>10} {'CVaR 5%':>10} {'Loss':>8} {'Regret':>10}",
        "-" * 86,
    ]
    for agent in agents:
        lines.append(
            f"{agent['agent_name'][:24]:<25} {agent['strategy']:<16} "
            f"{agent['average_reward']:>10.3f} {agent['expected_shortfall_05']:>10.3f} "
            f"{agent['loss_probability'] * 100:>7.1f}% {agent['average_regret']:>10.3f}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "serve":
            if not 1 <= args.port <= 65_535:
                raise ValueError("'port' must be between 1 and 65535.")
            serve(args.host, args.port)
            return 0

        if args.command == "validate":
            scenario = _load_scenario(args.scenario)
            print(
                f"Valid scenario: {scenario.name} "
                f"({len(scenario.alternatives)} alternatives, {len(scenario.agents)} agents)."
            )
            return 0

        scenario = _load_scenario(args.scenario)
        result = run_simulation(scenario, iterations=args.iterations, seed=args.seed).to_dict()
        json_output = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(json_output, encoding="utf-8")
            message = f"Results written to {args.output}"
            print(message, file=sys.stderr if args.format == "json" else sys.stdout)
        if args.format == "json":
            sys.stdout.write(json_output)
        else:
            print(_format_table(result))
        return 0
    except (ScenarioValidationError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
