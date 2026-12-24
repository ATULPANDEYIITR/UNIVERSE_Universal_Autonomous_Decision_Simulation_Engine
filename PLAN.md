# UNIVERSE delivery plan

## Product definition

UNIVERSE is a reproducible decision-policy simulation workbench. Users define uncertain alternatives, choose probability distributions and decision agents, run seeded Monte Carlo trials, and compare expected performance with downside risk. Python is the configurable reference engine, CLI, API, and dashboard. C++17 is a separate normal-distribution benchmark.

## Definition of done

- [x] Preserve the original repository state before the first implementation.
- [x] Validate scenario structure, identifiers, numeric ranges, strategies, distributions, and workload limits.
- [x] Implement seeded Monte Carlo simulation with shared trial outcomes and independent policy RNG streams.
- [x] Add normal, uniform, triangular, and lognormal outcome models with matching arithmetic moments.
- [x] Add CVaR-robust selection using analytical lower 5% expected shortfall.
- [x] Report quantiles, empirical expected shortfall, loss probability, downside deviation, Sortino, reward, regret, and confidence intervals.
- [x] Add scenario validation API, dashboard JSON import/export, and results export.
- [x] Extend Python and C++ benchmark support.
- [x] Add automated tests and CI for Python 3.10–3.13, C++17, and Docker health checks.
- [x] Update version, sample scenarios, changelog, progress, architecture, security, and operations guides.
- [x] Preserve backward compatibility for v1.0 scenario files.

## Advanced roadmap

1. **Distribution modelling:** complete the four distribution parameterizations and moment tests.
2. **Tail-risk intelligence:** implement empirical ES and the analytical CVaR-robust policy with a configurable loss threshold.
3. **Scenario lifecycle:** validate imported files server-side and export normalized scenarios.
4. **Operator experience:** expose distributions, thresholds, and tail metrics in the dashboard and CLI.
5. **Verification:** test statistical moments, edge cases, APIs, UI syntax, native compilation, and container startup.
6. **Next research milestone:** consider correlated alternatives, parameter fitting, sensitivity sweeps, and adaptive policies only after defining data contracts and validation methodology.

## Engineering decisions

- Use the Python standard library at runtime to limit dependency and supply-chain exposure.
- Use arithmetic mean and standard deviation for all distribution inputs to keep scenarios comparable.
- Treat alternatives as independent in v1.1. Correlation is an explicit future extension, not silently assumed to exist.
- Use common random numbers across agents and independent deterministic random streams for random agents.
- Calculate empirical CVaR from realized agent rewards; use analytical distribution-level ES for the CVaR-robust policy score.
- Do not label normal-approximation confidence intervals as exact or Sortino ratios as annualized.
- Preserve the existing repository license state; no license was declared or changed.
- Keep the local API loopback-first and do not claim public hosting without a configured deployment destination.
