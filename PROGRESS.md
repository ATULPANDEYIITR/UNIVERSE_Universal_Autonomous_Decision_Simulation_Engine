# Engineering progress

## Current status

Advanced version 1.1 development is published to main in progress across several logical commits. The previous v1.0 final hosted CI run passed all Python, C++, and Docker jobs. The v1.1 changes add multi-distribution outcome models, CVaR-robust policy selection, lower-tail analytics, scenario import/export, and an advanced dashboard. A final hosted CI run for the completed v1.1 head remains to be verified.

## v1.1 completed

- Added normal, uniform, symmetric triangular, and lognormal outcome models parameterized by arithmetic mean and standard deviation.
- Added validation for supported distributions, positive lognormal means, bounded lognormal coefficient of variation, and configurable loss threshold.
- Added CVaR-robust selection using analytical lower 5% expected shortfall for each supported distribution.
- Added median, P05, P95, empirical ES/CVaR 5%, loss probability, downside deviation, and Sortino ratio.
- Added fractional-boundary weighting for empirical expected shortfall.
- Added result metadata describing loss threshold, tail probability, and selected distributions.
- Added POST /api/validate with normalized defaults, retaining the existing /api/simulate contract.
- Added dashboard distribution controls, loss-threshold editor, validated JSON scenario import, scenario export, and new risk comparison metrics.
- Added CLI version output and tail-risk columns.
- Added a normal-distribution CVaR-robust policy to the native C++ benchmark.
- Expanded validation, distribution moment, CVaR, tail-risk, serialization, and HTTP API tests.
- Updated version to 1.1.0 and rewrote README, changelog, plan, architecture, security, and operations documentation.
- Previous v1.0 CI run for commit 0b23a0f258bf50132a33fa13e846d43311abde51 completed successfully, including Python matrix, C++ and Docker jobs.

## v1.1 implementation commits

- 97341d00394f483fab001a4f3bff83097cddbfb2 — distribution models and CVaR risk analytics.
- 46828701ee5a015805d88b1095b49ddd6c72fb4b — scenario validation endpoint, advanced engine/API tests, CLI metrics, and native CVaR agent.
- e2d4dc266e501be78a55911d3d41e32bf1bd8dc3 — scenario import/export and advanced risk dashboard.
- 078fad7e5af96c5dcdd8bc596e455ed2139fefb4 — restore base dashboard styles and add advanced controls.
- 2059cb6de3288dc678aaa222f18724fba1cf010a — fractional-boundary weighting for empirical expected shortfall.

## Decisions and constraints

- Runtime dependencies remain empty; the implementation uses Python's standard library.
- The normal, uniform, and triangular samplers use moment-matched parameterization. Lognormal inputs are converted from arithmetic to log-space moments.
- Alternatives are independent in v1.1. Correlated scenarios, parameter fitting, adaptive agents, and distributed execution are not implemented.
- Empirical CVaR describes observed selected rewards. The CVaR-robust policy uses analytical expected shortfall from configured distribution assumptions.
- The Sortino ratio uses the scenario loss threshold and is not annualized. It is null when downside deviation is zero.
- The native C++ benchmark models normal outcomes; it is not a bitwise clone of the configurable Python engine.
- Hosting remains local/container-ready. No managed hosting target or deployment credentials are configured.

## Verification still required

- Check the full hosted CI result for the final v1.1 commit.
- Confirm the dashboard assets and all API endpoints pass in the hosted container job.
- Confirm Python 3.10–3.13 and C++17 jobs complete successfully.
- Reconcile any failures by fixing code or tests; never weaken assertions.
