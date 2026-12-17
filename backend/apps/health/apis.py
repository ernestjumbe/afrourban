"""Health API views."""

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.health.selectors import health_dependency_report
from apps.health.serializers import HealthReadySerializer, HealthStatusSerializer
from apps.health.services import (
    HealthCheckResult,
    evaluate_application_health,
    log_health_check_evaluated,
    log_readiness_evaluated,
)


class HealthApi(APIView):
    """Public API view for application-process health."""

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes: list = []
    serializer_class = HealthStatusSerializer

    @extend_schema(
        summary="Application health check",
        description=(
            "Anonymous health endpoint for monitoring systems and frontend startup "
            "checks. Reports only application-process availability and excludes "
            "external dependency verification."
        ),
        responses={
            200: HealthStatusSerializer,
            503: HealthStatusSerializer,
        },
    )
    def get(self, request: Request) -> Response:
        """Return a machine-readable application health result."""

        try:
            result = evaluate_application_health()
        except Exception:
            result = HealthCheckResult.unhealthy(phase="failing")

        log_health_check_evaluated(
            result=result,
            method=request.method,
            path=request.path,
            request_user_id=getattr(request.user, "pk", None),
        )
        serializer = HealthStatusSerializer({"status": result.status})
        return Response(serializer.data, status=result.http_status)


class HealthReadyApi(APIView):
    """Public API view for dependency readiness (database and cache).

    Used by the deploy smoke test before traffic is switched to a new release.
    Container liveness checks must not use it: a dependency outage should fail
    readiness, not get healthy containers restarted (see ``config/wsgi.py``).
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes: list = []
    serializer_class = HealthReadySerializer

    @extend_schema(
        summary="Dependency readiness check",
        description=(
            "Anonymous readiness endpoint for the deploy pipeline. Probes the "
            "database and cache and reports each as ok or not. Errors are "
            "reported by exception class name only."
        ),
        responses={
            200: HealthReadySerializer,
            503: HealthReadySerializer,
        },
    )
    def get(self, request: Request) -> Response:
        """Return 200 when every dependency answers, otherwise 503."""

        report = health_dependency_report()
        log_readiness_evaluated(
            status=report["status"],
            failed_checks=[
                name for name, check in report["checks"].items() if not check["ok"]
            ],
            method=request.method or "GET",
            path=request.path,
        )
        http_status = 200 if report["status"] == "ok" else 503
        return Response(HealthReadySerializer(report).data, status=http_status)
