# UNIVERSE — Universal Autonomous Decision Simulation Engine

UNIVERSE is a reproducible decision-science workbench for comparing autonomous policies under uncertainty. Version 1.1 adds four outcome distributions, an analytical CVaR-robust policy, empirical tail-risk analytics, and validated scenario import/export.

The configurable engine and browser dashboard use Python 3.10+ and the standard library. A separate dependency-free C++17 executable provides a native normal-distribution benchmark. No database, API key, paid service, or third-party runtime package is required.

## Capabilities

- Models 2–20 alternatives and 1–25 decision agents with strict validation.
- Samples normal, uniform, symmetric triangular, and lognormal outcome distributions while preserving configured arithmetic means and standard deviations.
- Compares expected-value, risk-averse, risk-seeking, lower-confidence, CVaR-robust, and random policies.
- Reports mean, median, sample percentiles, 5% expected shortfall (CVaR), loss probability, downside deviation, Sortino ratio, regret, optimal-decision rate, confidence interval, and selection counts.
- Uses seeded Monte Carlo trials and common random numbers so all agents face the same simulated world in each iteration.
- Provides a CLI, local HTTP API, responsive dashboard, server-validated scenario import, scenario export, and result JSON export.
- Includes a C++17 benchmark, CTest checks, Python tests, GitHub Actions CI, and hardened local container defaults.

## Requirements and quick start

Requirements: Python 3.10+. CMake 3.20+ and a C++17 compiler are needed only for the native benchmark. Docker Engine and the Compose plugin are needed only for container use.

    python -m venv .venv
    # Linux/macOS: source .venv/bin/activate
    # Windows PowerShell: .venv\Scripts\Activate.ps1
    python -m pip install -e .
    universe --version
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
| universe --version | Print installed version. |
| universe run | Run the bundled scenario. |
| universe run --scenario examples/decision_scenario.json | Run a user scenario. |
| universe run --iterations 5000 --seed 123 --format json | Emit machine-readable JSON. |
| universe run --output results.json | Save a JSON result file. |
| universe validate examples/decision_scenario.json | Validate without simulating. |
| universe serve --host 127.0.0.1 --port 8000 | Start dashboard and API. |

Use universe --help and universe run --help for all options. JSON mode writes machine-readable output to stdout.

## Scenario schema

A UTF-8 JSON object contains a name, optional description, loss_threshold, alternatives, and agents. See examples/decision_scenario.json for a complete example.

    {
      "name": "Regional Energy Mix",
      "description": "Compare policies under uncertain outcomes.",
      "loss_threshold": 0,
      "alternatives": [
        {"id": "solar", "name": "Solar expansion", "expected_value": 72, "volatility": 12, "distribution": "normal"},
        {"id": "wind", "name": "Wind capacity", "expected_value": 78, "volatility": 18, "distribution": "triangular"}
      ],
      "agents": [
        {"id": "planner", "name": "Long-horizon planner", "strategy": "expected_value", "risk_factor": 1},
        {"id": "tail", "name": "Tail-risk planner", "strategy": "cvar_robust", "risk_factor": 1.1}
      ]
    }

| Field | Constraints |
|---|---|
| name / description | Required name: 1–120 characters. Description: up to 500 characters. |
| loss_threshold | Finite number from -1,000,000 to 1,000,000; defaults to 0. A reward strictly below this threshold counts as a loss. |
| alternatives | 2–20 items; unique IDs. |
| alternatives[].id | 1–40 letters, digits, underscore or hyphen; starts alphanumeric. |
| alternatives[].name | Required, up to 80 characters. |
| expected_value | Finite arithmetic mean from -1,000,000 to 1,000,000. |
| volatility | Finite arithmetic standard deviation from 0 to 1,000,000; defaults to 0. |
| distribution | normal, uniform, triangular, or lognormal; defaults to normal. |
| agents | 1–25 items; unique IDs. |
| agents[].strategy | One of the policy names below. |
| risk_factor | Number from 0 to 5; defaults to 1. |

Unknown fields, duplicate IDs, unsupported strategies/distributions, booleans used as numbers, non-finite values, and invalid ranges are rejected. Lognormal alternatives require a positive mean and a coefficient of variation no greater than 1000. The engine accepts 1–100,000 iterations and caps agents × alternatives × iterations at 5,000,000. The dashboard offers up to 25,000 iterations.

## Outcome distributions

The configured expected_value and volatility are the arithmetic mean and standard deviation for every distribution.

| Distribution | Sampling model | Support |
|---|---|---|
| normal | Gaussian with mean μ and standard deviation σ | Unbounded |
| uniform | Uniform with the same moments | μ ± √3σ |
| triangular | Symmetric triangular, mode μ, same moments | μ ± √6σ |
| lognormal | Parameters derived from arithmetic mean and standard deviation | Strictly positive |

For lognormal inputs, the implementation derives log-space variance as s² = ln(1 + (σ/μ)²) and log-space mean as m = ln(μ) − s²/2. The resulting lognormal distribution has the requested arithmetic mean and standard deviation. Zero volatility produces a deterministic outcome for every distribution.

The alternatives are sampled independently in each iteration. Distribution choices are assumptions, not fitted estimates. Select them using domain evidence and sensitivity analysis rather than convenience.

## Decision policies

| Policy | Selection score |
|---|---|
| expected_value | μ |
| risk_averse | μ − λσ |
| risk_seeking | μ + λσ |
| lower_confidence | μ − 1.645λσ |
| cvar_robust | μ − λ(μ − ES₅%) |
| random | Uniform random choice |

Here μ is expected value, σ is volatility, and λ is the agent risk_factor. ES₅% is the analytical expected reward conditional on an outcome being in the lowest 5% of the configured distribution. The CVaR-robust policy is distribution-aware; it evaluates normal, uniform, triangular, and lognormal lower tails using their analytical forms. A risk factor of zero reduces the policy to expected value. A risk factor of one uses the full lower-tail penalty.

## Reported metrics

| Metric | Definition |
|---|---|
| Mean reward | Average realized reward across iterations. |
| Median, P05, P95 | Empirical sample quantiles using linear interpolation (type 7). |
| CVaR / ES 5% | Empirical mean reward in the worst 5% of observations, including a fractional boundary observation when needed. |
| Loss probability | Share of simulated rewards strictly below loss_threshold. |
| Downside deviation | Square root of the mean squared shortfall below loss_threshold; upside trials contribute zero. |
| Sortino ratio | (mean reward − loss_threshold) / downside deviation. It is null when no downside observations occur. |
| Average regret | Gap between the best realized alternative in a trial and the agent's realized reward. This is a perfect-information comparator, not information available at decision time. |
| Optimal-decision rate | Fraction of trials in which the selected alternative also had the highest realized outcome. |
| 95% confidence interval | Normal-approximation interval for the mean reward. |
| Ranking | Descending mean reward, then ascending regret, then agent ID. |

Empirical CVaR in the report is computed from realized agent rewards. The CVaR-robust policy score uses analytical distribution-level expected shortfall before outcomes are sampled. These are related but different quantities. Sortino is not annualized.

## Reproducibility and simulation design

A single outcome vector is sampled per iteration and shared by every agent (common random numbers). This reduces noise in policy comparisons because policies face the same simulated conditions. Random agents use isolated deterministic random streams, so one agent's random choices do not change the environment draws or another agent's stream.

A fixed seed reproduces results within the same Python implementation and runtime. Python and C++ use different random-number generators and are not expected to produce bit-for-bit identical output.

The engine retains one reward observation per agent per iteration to calculate exact sample quantiles and tail metrics. The workload cap bounds this memory use. For large experiments, consider smaller batches or a future streaming quantile backend.

## Dashboard and HTTP API

The dashboard supports:
- Editing alternatives, distributions, agents, risk factors, iteration counts, seeds, and loss threshold.
- Importing a JSON scenario after server-side validation.
- Exporting the current scenario as JSON.
- Comparing mean reward and empirical tail-risk metrics.
- Exporting complete result JSON, including model assumptions and per-agent statistics.

| Route | Description |
|---|---|
| GET / | Browser dashboard. |
| GET /api/health | Service health and version. |
| POST /api/validate | Validate a scenario and return normalized defaults. |
| POST /api/simulate | Run a supplied scenario. |

POST /api/validate accepts {"scenario": {...}}. POST /api/simulate accepts {"scenario": {...}, "iterations": 1000, "seed": 42}. A successful validation response includes valid, normalized scenario, and alternative/agent counts. A successful simulation response contains result.

Malformed JSON returns 400, unknown routes 404, bodies over 1 MiB 413, and invalid scenario or simulation input 422.

## Native C++17 benchmark

The native benchmark models normal outcomes and includes the CVaR-robust normal-distribution policy. It is a separate benchmark, not a cross-language substitute for the configurable Python engine.

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
    cmake --build build --config Release
    ctest --test-dir build --output-on-failure
    ./build/universe_native --iterations 10000 --seed 42

On Windows with a Visual Studio multi-config generator, run .\build\Release\universe_native.exe.

## Configuration and container deployment

The Python engine needs no environment variables and does not load .env. Docker Compose optionally reads UNIVERSE_PORT from the shell or a local .env file. Copy .env.example to .env to use the documented default.

    docker compose up --build -d
    docker compose ps
    docker compose logs --tail=100 universe
    docker compose down

Compose publishes only on 127.0.0.1. The container runs as a non-root user with a read-only root filesystem, dropped Linux capabilities, and no-new-privileges. The API has no authentication or TLS; do not expose it to untrusted networks. No hosted provider or public deployment is configured.

## Testing and documentation

    PYTHONPATH=src python -m unittest discover -s tests -v
    python -m compileall -q src tests main.py
    node --check src/universe_engine/web/app.js

GitHub Actions tests Python 3.10–3.13, compiles/tests C++17 with CMake/CTest, builds the container, and checks the health endpoint and dashboard.

- docs/ARCHITECTURE.md — components and statistical methods.
- docs/SECURITY.md — safeguards and deployment boundaries.
- docs/OPERATIONS.md — local/container operations and troubleshooting.
- PLAN.md and PROGRESS.md — delivery plan and verification status.

## Troubleshooting

- No module named universe_engine: install with python -m pip install -e . or set PYTHONPATH=src.
- Port already in use: select another port with --port or set UNIVERSE_PORT for Compose.
- 422 response: check field names, unique IDs, strategy/distribution values, numeric ranges, and workload limits.
- Lognormal scenario rejected: expected_value must be positive and volatility / expected_value must not exceed 1000.
- Scenario import rejected: review the validation response, JSON syntax, required arrays, ID uniqueness, and file size (maximum 1 MiB).
- Simulation too large: reduce iterations, alternatives, or agents.
- Dashboard cannot connect: confirm the server is running and use the URL printed at startup.
- Unhealthy container: inspect docker compose logs universe and check whether the host port is available.

## Scope and limitations

UNIVERSE is an extensible simulation workbench. It does not include data fitting, Bayesian calibration, correlated alternatives, adaptive learning agents, persistence, distributed execution, authenticated multi-user access, or public cloud hosting. Outcomes depend on the supplied model assumptions. Review data quality, calibration, and governance requirements before using results in a real decision.
