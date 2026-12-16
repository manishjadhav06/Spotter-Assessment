app_name = "trips"

from django.urls import path

from hos_engine.views import TripHosAnalysisView
from logs.views import GenerateTripLogsView, TripDailyLogsView
from route_engine.views import TripRouteView
from trips.stop_views import TripStopsView
from trips.views import TripDetailView, TripListCreateView


urlpatterns = [
    path("", TripListCreateView.as_view(), name="list-create"),
    path("<uuid:trip_id>/", TripDetailView.as_view(), name="detail"),
    path(
        "<uuid:trip_id>/route/",
        TripRouteView.as_view(),
        name="route",
    ),
    path(
        "<uuid:trip_id>/calculate-route/",
        TripRouteView.as_view(),
        name="calculate-route",
    ),
    path(
        "<uuid:trip_id>/hos-analysis/",
        TripHosAnalysisView.as_view(),
        name="hos-analysis",
    ),
    path(
        "<uuid:trip_id>/stops/",
        TripStopsView.as_view(),
        name="stops",
    ),
    path(
        "<uuid:trip_id>/generate-logs/",
        GenerateTripLogsView.as_view(),
        name="generate-logs",
    ),
    path(
        "<uuid:trip_id>/logs/",
        TripDailyLogsView.as_view(),
        name="logs",
    ),
]
