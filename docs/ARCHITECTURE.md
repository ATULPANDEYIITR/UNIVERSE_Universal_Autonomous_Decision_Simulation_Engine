# Architecture

## Components

- src/universe_engine/models.py validates input and creates immutable scenario, alternative, and agent models.
- src/universe_engine/engine.py executes Monte Carlo experiments and aggregates policy metrics.
- src/universe_engine/cli.py exposes run, validate, and serve commands.
- src/universe_engine/api.py provides the standard-library HTTP server and JSON endpoint.
- src/universe_engine/web/ contains the browser interface with no external script, analytics, or font dependency.
- main.cpp is a C++17 native benchmark using the bundled reference alternatives and policy family.

## Simulation lifecycle

1. Parse JSON into domain models.
2. Reject unexpected fields, duplicate identifiers, unsupported strategies, invalid numeric ranges, and excessive workloads.
3. Sample one outcome per alternative for each iteration.
4. Have each configured agent choose an alternative using its policy score.
5. Evaluate every choice against the same sampled outcome vector. The highest realized outcome is the iteration's oracle comparator.
6. Aggregate mean reward, population standard deviation, reward range, average regret, optimal-decision rate, selection counts, and a normal-approximation 95% confidence interval for the mean.
7. Rank agents by mean reward, then lower regret, then identifier for stable tie handling.

## Policy equations

- expected_value: maximize expected value.
- risk_averse: maximize expected value minus risk factor × volatility.
- risk_seeking: maximize expected value plus risk factor × volatility.
- lower_confidence: maximize expected value minus 1.645 × risk factor × volatility.
- random: choose uniformly at random.

Each trial shares world outcomes across agents (common random numbers). Each random policy has an independent deterministic random stream. Python and C++ use different standard-library generators; seeds provide reproducibility within an implementation, not bitwise cross-language equality.

## Operational boundaries

The HTTP process binds to 127.0.0.1 by default, serves a fixed asset allowlist, accepts simulation JSON only at /api/simulate, and caps request bodies at 1 MiB. There is no authentication, persistence, or multi-user isolation. Do not expose the service directly to an untrusted network.
