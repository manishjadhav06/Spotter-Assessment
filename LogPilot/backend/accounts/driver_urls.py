app_name = "drivers"

from django.urls import path

from accounts.views import DriverProfileView


urlpatterns = [
    path("me/", DriverProfileView.as_view(), name="me"),
]
