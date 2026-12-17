# Process health and readiness

The health app exposes two anonymous endpoints:

- `/api/v1/health/`: application-process status only. It deliberately does not
  measure the database, cache, broker or any other dependency.
- `/api/v1/health/ready/`: dependency readiness (database and cache), used by the
  deploy smoke test before traffic moves to a new release.

Container liveness is a third, separate check: `GET /livez`, answered in
[config/wsgi.py](../../../config/wsgi.py) before Django runs.

## Quick reference

- **Stack**: Django, DRF, drf-spectacular, structlog; no persistent models.
- **Entrypoints**: [urls.py](../urls.py), [HealthApi and HealthReadyApi](../apis.py),
  mounted at `/api/v1/health/` and `/api/v1/health/ready/` by
  [project routes](../../../config/urls.py).
- **Patterns**: immutable service result, status-only serializer, selector-based
  dependency probes, structured outcome logs.

## Structure

- [services.py](../services.py): `HealthCheckResult`, evaluation, and both log events.
- [serializers.py](../serializers.py): process status, and the readiness report.
- [apis.py](../apis.py): explicit anonymous, unauthenticated, unthrottled GETs.
- [selectors.py](../selectors.py): `health_dependency_report()` (readiness probes).
- [models.py](../models.py): no models.
- [tests/](../tests/): service, API, readiness and schema contracts.

## Documentation

- [Backend architecture](../../../docs/architecture.md): routing and docs visibility.
- [Backend testing](../../../docs/testing.md): shared test settings and commands.
- [Container setup](../../../../infra/docs/setup.md): Docker health-check usage.
- [Existing endpoint inventory](../../../docs/api/endpoints.md).

## Key concepts

- Normal GET returns HTTP 200 with `{"status": "healthy"}`.
- Non-running/unavailable service results and evaluation exceptions return HTTP
  503 with `{"status": "unhealthy"}`; dependency diagnostics are never returned.
- `evaluate_application_health()` defaults to running/available. Lifecycle states
  are inputs to the service, not automatically detected startup/shutdown hooks.
- `dependencies_healthy` is intentionally ignored. Do not reinterpret this endpoint
  as dependency readiness or add external probes silently.
- A `health_check_evaluated` event records outcome, HTTP status, request context,
  and `application_process_only` scope.
- Readiness (`/api/v1/health/ready/`) runs `SELECT 1` on the database and a cache
  probe (`PING` on Valkey; a write/read round trip on other cache backends). It
  returns HTTP 200 when both pass and 503 otherwise:

  ```json
  {"status": "ok", "checks": {"database": {"ok": true}, "cache": {"ok": true}}}
  {"status": "unavailable", "checks": {"database": {"ok": false, "error": "OperationalError"}, "cache": {"ok": true}}}
  ```

  `error` is the exception class name only. Never add the message: it can hold a
  host, user or password. Each request logs `health_readiness_evaluated` with the
  outcome and the names of failed checks. Probes stay fast because production
  sets a database `connect_timeout` and 2-second Valkey socket timeouts.
- Do not point container healthchecks at readiness: a database outage would then
  restart healthy containers. They use `/livez`.
- Both endpoints appear in public and internal schemas. To check changes:

  ```bash
  poetry run pytest apps/health/tests
  ```
