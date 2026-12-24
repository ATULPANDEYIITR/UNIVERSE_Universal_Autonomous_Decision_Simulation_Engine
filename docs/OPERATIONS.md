# Operations guide

## Local Python operation

Install with python -m pip install -e ., then run:

    universe serve --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000. The server runs in the foreground and stops with Ctrl+C. The health endpoint is GET /api/health; simulations are submitted with POST /api/simulate.

## Container operation

- Build and start: docker compose up --build -d.
- Inspect: docker compose ps and docker compose logs --tail=100 universe.
- Stop: docker compose down.

Compose publishes only to 127.0.0.1. Set UNIVERSE_PORT in the shell or a local .env file to select the host port. Changing the bind address is a separate deployment decision and requires an authentication/TLS boundary for untrusted access.

## Resource controls

The scenario limit is 20 alternatives, 25 agents, 100,000 iterations, and 5,000,000 agent × alternative × iteration work units. HTTP request bodies are capped at 1 MiB. The browser provides presets up to 10,000 iterations.

## Troubleshooting

- Port already in use: choose another value with --port or UNIVERSE_PORT.
- Scenario rejected: verify required fields, unique IDs, strategy names, and number ranges.
- Simulation too large: reduce iterations or the number of agents/alternatives.
- Dashboard cannot reach the API: confirm the server is running and use the exact host/port printed at startup.
- Container unhealthy: inspect docker compose logs universe, confirm the image built, and check the host port.

## Operational caution

The example values are illustrative. They are not a calibrated domain model or forecast. Review assumptions, source data, and governance requirements before relying on output in a real decision.
