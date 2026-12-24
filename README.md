# UNIVERSE — Universal Autonomous Decision Simulation Engine

UNIVERSE is a reproducible decision-science workbench for comparing autonomous policies under uncertainty. Define alternatives, configure agents, run Monte Carlo trials, and compare reward, risk, regret, and decision quality.

The configurable engine and browser dashboard use Python 3.10+ and the standard library. A separate dependency-free C++17 executable provides a native benchmark. No database, API key, paid service, or third-party runtime package is required.

## Capabilities

- Models 2–20 alternatives and 1–25 decision agents with strict validation.
- Compares expected-value, risk-averse, risk-seeking, lower-confidence, and random policies.
- Uses seeded Monte Carlo trials and common random numbers so each agent faces the same simulated world.
- Reports mean reward, standard deviation, range, average regret, optimal-decision rate, selection counts, 95% mean confidence interval, and ranking.
- Includes a CLI, local HTTP API, editable responsive dashboard, chart/table comparison, and JSON export.
- Includes a C++17 benchmark, CTest checks, Python tests, GitHub Actions CI, and hardened local container defaults.

## Requirements and quick start

Requirements: Python 3.10+. CMake 3.20+ and a C++17 compiler are needed only for the native benchmark. Docker Engine and the Compose plugin are needed only for container use.

    python -m venv .venv
    # Linux/macOS: source .venv/bin/activate
    # Windows PowerShell: .venv\Scripts\Activate.ps1
    python -m pip install -e .
    universe run --iterations 1000 --seed 42
    universe validate examples/decision_scenario.json
    universe serve --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000. Stop the server with Ctrl+C.

The root main.py remains a compatibility entry point:

    python main.py run --iterations 1000 --seed 42

Without installation, set PYTHONPATH=src (PowerShell: $env:PYTHONPATH = "src") and run python -m universe_engine.

## CLI reference

| Command | Purpose |
|---|---|
| universe run | Run the bundled sample. |
| universe run --scenario examples/decision_scenario.json | Run a user scenario. |
| universe run --iterations 5000 --seed 123 --format json | Emit machine-readable JSON. |
| universe run --output results.json | Save a JSON result file. |
| universe validate examples/decision_scenario.json | Validate without simulating. |
| universe serve --host 127.0.0.1 --port 8000 | Start dashboard and API. |

Use universe --help and universe run --help for all options. JSON mode writes machine-readable output to stdout.

## Scenario schema

A UTF-8 JSON object contains a name, optional description, alternatives, and agents. See examples/decision_scenario.json for a complete example.

    {
      "name": "Regional Energy Mix",
      "description": "Compare policies under uncertain outcomes.",
      "alternatives": [
        {"id": "solar", "name": "Solar expansion", "expected_value": 72, "volatility": 12},
        {"id": "wind", "name": "Wind capacity", "expected_value": 78, "volatility": 18}
      ],
      "agents": [
        {"id": "planner", "name": "Long-horizon planner", "strategy": "expected_value", "risk_factor": 1},
        {"id": "resilience", "name": "Resilience-first planner", "strategy": "risk_averse", "risk_factor": 1.2}
      ]
    }

| Field | Constraints |
|---|---|
| name / description | Required name: 1–120 characters. Description: up to 500 characters. |
| alternatives | 2–20 items; unique IDs. |
| alternatives[].id | 1–40 letters, digits, underscore or hyphen; starts alphanumeric. |
| alternatives[].name | Required, up to 80 characters. |
| expected_value | Finite number from -1,000,000 to 1,000,000. |
| volatility | Finite standard deviation from 0 to 1,000,000; defaults to 0. |
| agents | 1–25 items; unique IDs. |
| agents[].strategy | One of the policy names below. |
| risk_factor | Number from 0 to 5; defaults to 1. |

Unknown fields, duplicate IDs, unsupported strategies, booleans used as numbers, non-finite values, and invalid ranges are rejected. The engine accepts 1–100,000 iterations and caps the product of agents, alternatives, and iterations at 5,000,000. The dashboard offers up to 10,000 iterations.

## Policies and metrics

| Policy | Selection rule |
|---|---|
| expected_value | Highest expected value. |
| risk_averse | Highest expected value minus risk factor × volatility. |
| risk_seeking | Highest expected value plus risk factor × volatility. |
| lower_confidence | Highest expected value minus 1.645 × risk factor × volatility. |
| random | Uniform random selection. |

Each iteration samples one normally distributed outcome per alternative. All agents face the same outcome vector. Random policies use independent deterministic random streams.

- Mean reward: average realized value of the selected alternative.
- Reward standard deviation and range: variability observed during the run.
- Average regret: gap between the best realized outcome in a trial and the agent's realized reward. This is a perfect-information comparator, not information available at decision time.
- Optimal-decision rate: fraction of trials in which the selected alternative also had the highest realized outcome.
- 95% confidence interval: normal-approximation interval for mean reward.
- Ranking: descending mean reward, then ascending regret, then agent ID.

The sample model assumes independent normal distributions with user-supplied means and standard deviations. Calibrate inputs to domain evidence before interpreting output. This is a conditional experiment, not a forecast or guarantee.

## Dashboard and HTTP API

The dashboard supports scenario editing, iteration presets, reproducible seeds, policy comparison, a metrics table, and JSON export.

| Route | Description |
|---|---|
| GET / | Browser dashboard. |
| GET /api/health | Service health response. |
| POST /api/simulate | Run a supplied scenario. |

POST accepts a JSON object with scenario, iterations, and seed. A successful response contains a result object. Malformed JSON returns 400, unknown routes 404, bodies over 1 MiB 413, and invalid scenarios or simulation inputs 422.

## Native C++17 benchmark

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
    cmake --build build --config Release
    ctest --test-dir build --output-on-failure
    ./build/universe_native --iterations 10000 --seed 42

On Windows with a Visual Studio multi-config generator, run .\build\Release\universe_native.exe. C++ and Python are independently reproducible within their own runtimes. Their standard-library random generators differ, so cross-language bit-for-bit parity is not promised.

## Configuration and container deployment

The Python engine needs no environment variables and does not load .env. Docker Compose optionally reads UNIVERSE_PORT from the shell or a local .env file. Copy .env.example to .env to use the documented default.

    docker compose up --build -d
    docker compose ps
    docker compose logs --tail=100 universe
    docker compose down

Compose publishes only on 127.0.0.1. The container runs as a non-root user with a read-only root filesystem, dropped Linux capabilities, and no-new-privileges. The API has no authentication or TLS; do not expose it to untrusted networks. No hosted provider or public deployment is configured.

## Testing and documentation

Run Python tests and compile checks:

    PYTHONPATH=src python -m unittest discover -s tests -v
    python -m compileall -q src tests main.py

GitHub Actions tests Python 3.10–3.13, builds/tests C++17 with CMake/CTest, and builds and health-checks the container.

- docs/ARCHITECTURE.md — components and simulation lifecycle.
- docs/SECURITY.md — safeguards and deployment boundaries.
- docs/OPERATIONS.md — local/container operations and troubleshooting.
- PLAN.md and PROGRESS.md — delivery plan and verification status.

## Troubleshooting

- No module named universe_engine: install with python -m pip install -e . or set PYTHONPATH=src.
- Port already in use: select another port with --port or set UNIVERSE_PORT for Compose.
- 422 response: check field names, unique IDs, strategies, numeric ranges, and workload limits.
- Simulation too large: reduce iterations, alternatives, or agents.
- Dashboard cannot connect: confirm the server is running and use the URL printed at startup.
- Unhealthy container: inspect docker compose logs universe and check whether the host port is available.

## Scope

UNIVERSE is an extensible simulation workbench. It does not include a calibrated domain model, persistence, distributed execution, authenticated multi-user access, or public cloud hosting. Review assumptions, source data, and governance requirements before using results in a real decision.
