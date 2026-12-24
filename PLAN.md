# UNIVERSE delivery plan

## Product definition

UNIVERSE is a reproducible decision-policy simulation engine. Users define uncertain alternatives and decision agents, run Monte Carlo trials, and compare reward, regret, outcome variability, optimal-decision rate, and confidence intervals. Python powers the configurable engine, CLI, and local dashboard. A standalone C++17 executable benchmarks the bundled reference policy family.

## Definition of done

- [x] Preserve the original repository state before changing the default branch.
- [x] Validate scenario structure, identifiers, numeric ranges, strategy names, and workload limits.
- [x] Implement seeded Monte Carlo simulation with shared trial outcomes and isolated policy random streams.
- [x] Report reward, regret, volatility, optimal-decision rate, confidence intervals, decision counts, and ranking.
- [x] Provide CLI commands to run, validate, and serve scenarios.
- [x] Provide an editable responsive dashboard and JSON export.
- [x] Provide a native C++17 benchmark with strict compiler warnings and reproducibility tests.
- [x] Add model, engine, CLI, HTTP API, and native test coverage.
- [x] Add CI for Python 3.10–3.13, native builds, and container health checks.
- [x] Add a non-root container image and restricted local Compose defaults.
- [x] Document setup, usage, scenario schema, policies, metrics, architecture, security, deployment, and troubleshooting.
- [x] Add changelog, environment example, ignore rules, and progress log.
- [x] Publish validated logical commits directly to the unprotected default branch.
- [ ] Confirm hosted CI completion for the final default-branch commit.
- [ ] Verify a fresh clone using native Git transport.
- [ ] Create backup and release tags.
- [ ] Deploy to a public host (no configured destination or credentials).

## Prioritized milestones

1. Core correctness: domain models, bounded inputs, reproducible simulation, and metrics.
2. Operator experience: CLI, browser dashboard, and exportable results.
3. Native benchmark: C++17 reference executable and CTest.
4. Assurance: adversarial input, API, CLI, and compiler tests; CI.
5. Operations: container image, safe local Compose defaults, documentation, changelog, and progress.
6. Remote completion: hosted CI, fresh-clone verification, tags, and optional hosting.

## Engineering decisions

- Use the Python standard library at runtime to limit dependency and supply-chain exposure.
- Python is the configurable reference implementation. The native executable is a separate benchmark; random-number generators differ, so fixed seeds do not imply bitwise cross-language parity.
- Share each sampled trial outcome vector across agents. Give random policies independent deterministic streams.
- Bind HTTP to loopback by default, omit CORS, bound request bodies, and serve a fixed asset allowlist.
- Do not claim live deployment without a configured host, valid credentials, and a verified health URL.
- Preserve the repository's existing license state; no license was declared or changed.
