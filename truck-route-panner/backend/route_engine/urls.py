from django.urls import path

from route_engine.views import LocationSearchView


app_name = "route_engine"

urlpatterns = [
    path("search/", LocationSearchView.as_view(), name="location-search"),
]
