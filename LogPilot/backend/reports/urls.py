app_name = "reports"

from django.urls import path

from reports.views import (
    ComplianceReportView,
    DashboardSummaryView,
    DriverReportView,
    TripReportView,
)


urlpatterns = [
    path(
        "dashboard/summary/",
        DashboardSummaryView.as_view(),
        name="dashboard-summary",
    ),
    path("trips/", TripReportView.as_view(), name="trips"),
    path("drivers/", DriverReportView.as_view(), name="drivers"),
    path("compliance/", ComplianceReportView.as_view(), name="compliance"),
]
