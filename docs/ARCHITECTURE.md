# Architecture and statistical methods

## Components

- src/universe_engine/models.py validates input and creates immutable scenario, alternative, and agent models.
- src/universe_engine/engine.py samples outcomes, selects policies, and aggregates reward, regret, and tail-risk metrics.
- src/universe_engine/cli.py exposes run, validate, and serve commands.
- src/universe_engine/api.py provides a standard-library HTTP server, health route, scenario validation route, and simulation route.
- src/universe_engine/web/ contains the browser dashboard with no external script, analytics, or font dependency.
- main.cpp is a C++17 normal-distribution benchmark including a normal-CVaR policy.

## Distribution parameterization

All inputs use arithmetic mean μ and standard deviation σ.

- Normal: X ~ N(μ, σ²).
- Uniform: X ~ U(μ − √3σ, μ + √3σ).
- Symmetric triangular: lower = μ − √6σ, mode = μ, upper = μ + √6σ.
- Lognormal: s² = ln(1 + (σ/μ)²), m = ln(μ) − s²/2; the log-space random variable is N(m, s²). μ must be positive, and σ/μ is bounded to 1000 for numerical stability.
- Zero volatility: deterministic value μ.

Alternatives are sampled independently. The user-provided distribution is not inferred from data.

## Policy scores

- expected_value: μ.
- risk_averse: μ − λσ.
- risk_seeking: μ + λσ.
- lower_confidence: μ − 1.645λσ.
- cvar_robust: μ − λ(μ − ES₅%), where ES₅% is analytical lower 5% expected shortfall.
- random: uniform random alternative.

For a normal distribution, lower 5% ES is μ − 2.0627128σ. For a uniform distribution with matched moments it is μ − √3σ(1 − 0.05). For the symmetric triangular distribution it is μ − √6σ(1 − (2/3)√(2 × 0.05)). For a lognormal distribution, ES₅% = μ × Φ(z₀.₀₅ − s) / 0.05, where s is log-space standard deviation and z₀.₀₅ is the standard-normal 5th percentile. The CVaR score discounts expected value by λ times the gap between the mean and this analytical lower-tail expectation. These scores are model assumptions, not universal risk preferences.

## Simulation lifecycle

1. Parse JSON into domain models.
2. Reject unexpected fields, duplicate identifiers, unsupported strategies/distributions, invalid numeric ranges, and excessive workloads.
3. Sample one outcome per alternative for each iteration.
4. Have each configured agent choose an alternative using its policy score. Random-policy streams are isolated.
5. Evaluate every choice against the same sampled outcome vector (common random numbers). The maximum realized outcome is the iteration's oracle comparator.
6. Aggregate metrics from each agent's realized rewards.
7. Rank agents by mean reward, then lower regret, then identifier for stable tie handling.

## Tail-risk statistics

- P05/P50/P95 use linearly interpolated sample quantiles (type 7).
- Empirical ES₅% averages the lowest 5% of observations and weights a fractional boundary observation when the iteration count does not produce an integer tail count. With fewer than 20 observations, the empirical tail contains the minimum observation.
- Loss probability is the empirical share of reward observations below scenario.loss_threshold.
- Downside deviation is sqrt(mean(min(0, reward − threshold)²)).
- Sortino is (mean reward − threshold) / downside deviation. It is null if downside deviation is zero.
- The 95% mean confidence interval uses a normal approximation (mean ± 1.96 × population standard deviation / sqrt(n)).

The report's empirical ES is calculated from realized policy rewards. The CVaR-robust selection policy uses analytical distribution-level ES. The two values answer different questions and should not be conflated.

## Reproducibility and resource boundaries

One outcome vector per iteration is shared across agents. Each random agent has an independent deterministic random stream. Python's random generator and C++'s mt19937_64 are different, so seeds do not promise cross-language output parity.

The validated work cap is iterations × agents × alternatives ≤ 5,000,000. The Python engine retains one reward observation per agent per iteration for exact sample quantiles and tail metrics. This bounds memory, but large runs can still use substantial RAM. Consider smaller batches for resource-constrained environments.

## HTTP and UI boundaries

- GET /api/health returns service/version metadata.
- POST /api/validate validates a scenario and returns normalized defaults.
- POST /api/simulate runs a bounded simulation.
- Static assets are served from a fixed allowlist.
- The dashboard imports only JSON files at or below the 1 MiB limit, sends them to /api/validate, and changes the editor only after successful validation.
- Scenario and result downloads are generated client-side.
- The HTTP server binds to loopback by default and is not an authenticated public service.
