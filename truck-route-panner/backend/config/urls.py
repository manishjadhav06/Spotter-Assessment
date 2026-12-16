from django.contrib import admin
from django.urls import include, path
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get(self, request):
        return Response({"status": "ok", "service": "routewise-api"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", HealthCheckView.as_view(), name="health"),
    path("api/health/", HealthCheckView.as_view(), name="api-health"),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/drivers/", include("accounts.driver_urls")),
    path("api/v1/locations/", include("route_engine.urls")),
    path("api/v1/trips/", include("trips.urls")),
    path("api/v1/logs/", include("logs.urls")),
    path("api/v1/reports/", include("reports.urls")),
    path("api/v1/admin/", include("reports.admin_urls")),
]
