app_name = "logs"

from django.urls import path

from logs.views import (
    DailyLogDetailView,
    DailyLogDownloadView,
    DailyLogSvgView,
    DutyEventLocationView,
)


urlpatterns = [
    path("<int:log_id>/", DailyLogDetailView.as_view(), name="detail"),
    path("<int:log_id>/svg/", DailyLogSvgView.as_view(), name="svg"),
    path(
        "<int:log_id>/events/<int:event_id>/",
        DutyEventLocationView.as_view(),
        name="event-location",
    ),
    path(
        "<int:log_id>/pdf/",
        DailyLogDownloadView.as_view(),
        {"file_format": "pdf"},
        name="pdf",
    ),
    path(
        "<int:log_id>/png/",
        DailyLogDownloadView.as_view(),
        {"file_format": "png"},
        name="png",
    ),
]
