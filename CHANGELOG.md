# Changelog

All notable project changes are documented here.

## [1.0.0] - 2026-12-24

### Added
- Validated scenario and agent models with explicit identifier, cardinality, numeric, and workload limits.
- Seeded Monte Carlo engine with expected-value, risk-averse, risk-seeking, lower-confidence, and random policies.
- Per-agent reward, variability, regret, optimal-decision rate, confidence interval, selection counts, and ranking metrics.
- Python CLI commands for simulation, validation, and serving the local dashboard.
- Responsive browser dashboard with editable scenarios, policy comparisons, and JSON export.
- Dependency-free HTTP API with request limits, route allowlisting, and security headers.
- C++17 native benchmark, strict warning flags, and CTest smoke checks.
- Python model/engine, CLI, and HTTP API tests with GitHub Actions CI.
- Non-root Docker runtime and restricted local Docker Compose configuration.
- Architecture, security, operations, setup, usage, and troubleshooting documentation.

### Security
- No credentials, third-party runtime dependencies, or external APIs are required.
- The local API binds to loopback by default, does not enable CORS, bounds request bodies, and does not return tracebacks to clients.
