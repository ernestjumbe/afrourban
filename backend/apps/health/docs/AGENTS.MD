# Process health

The health app exposes a minimal anonymous application-process status endpoint.
It deliberately does not measure database, cache, broker, or other dependencies.

## Quick reference

- **Stack**: Django, DRF, drf-spectacular, structlog; no persistent models.
- **Entrypoints**: [urls.py](../urls.py) and [HealthApi](../apis.py),
  mounted at `/api/v1/health/` by [project routes](../../../config/urls.py).
- **Patterns**: immutable service result, status-only serializer, structured outcome log.

## Structure

- [services.py](../services.py): `HealthCheckResult`, evaluation, and logging.
- [serializers.py](../serializers.py): read-only healthy/unhealthy status.
- [apis.py](../apis.py): explicit anonymous, unauthenticated, unthrottled GET.
- [models.py](../models.py) and [selectors.py](../selectors.py): no database work.
- [tests/](../tests/): service, API, and schema contracts.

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
- The endpoint appears in public and internal schemas. To check changes:

  ```bash
  poetry run pytest apps/health/tests
  ```
