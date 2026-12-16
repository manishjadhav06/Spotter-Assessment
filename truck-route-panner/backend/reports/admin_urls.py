app_name = "admin_api"

from django.urls import path

from accounts.admin_views import AdminDriverListView, AdminUserListView
from reports.views import AdminSettingsView, AdminTripListView


urlpatterns = [
    path("users/", AdminUserListView.as_view(), name="users"),
    path("drivers/", AdminDriverListView.as_view(), name="drivers"),
    path("trips/", AdminTripListView.as_view(), name="trips"),
    path("settings/", AdminSettingsView.as_view(), name="settings"),
]
