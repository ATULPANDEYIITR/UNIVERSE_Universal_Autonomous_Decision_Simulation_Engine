# Security notes

## Deployment boundary

The dashboard and API are designed for local or trusted-network use. The default HTTP bind address is 127.0.0.1; Compose publishes the container only on loopback. The service does not implement authentication, authorization, TLS termination, rate limiting, or tenant isolation. Do not expose it to the public internet without a trusted reverse proxy and appropriate access controls.

## Input and response safeguards

- Request bodies are capped at 1 MiB.
- Scenario identifiers, strings, numbers, distributions, strategies, list sizes, iterations, seeds, and total simulation work are validated.
- Unknown fields and duplicate IDs are rejected.
- The scenario import UI rejects files larger than 1 MiB and asks the server to validate the parsed JSON before replacing current editor state.
- Static files are selected from a fixed allowlist; request paths cannot access arbitrary filesystem locations.
- CORS is not enabled.
- Responses set X-Content-Type-Options, X-Frame-Options, a restrictive Content Security Policy, and a referrer policy.
- Unexpected exceptions are logged locally; tracebacks are not sent to clients.
- The container runs as a non-root UID with a read-only root filesystem, dropped Linux capabilities, and no-new-privileges.

## Numerical boundaries

- Non-finite numbers and booleans used as numbers are rejected.
- Lognormal inputs require positive arithmetic mean and a bounded coefficient of variation.
- Workloads are limited to 5,000,000 agent × alternative × iteration units.
- The engine retains reward observations to calculate exact empirical tail metrics; the workload cap limits the size of those arrays.

## Secrets and dependencies

No credentials, external APIs, database, or third-party runtime dependencies are required. Keep local .env files and generated configuration out of version control. Reassess dependencies and their provenance before adding any.
