from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from hos_engine.engine import HosPlanningError
from route_engine.client import (
    RoutePlanningError,
    RouteProviderClient,
    RouteProviderConfigurationError,
    RouteProviderError,
)
from route_engine.models import Route
from route_engine.serializers import (
    LocationSearchQuerySerializer,
    RouteSerializer,
)
from route_engine.services import (
    calculate_trip_route,
    serialize_route_plan,
)
from trips.access import accessible_trips


class LocationSearchView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        serializer = LocationSearchQuerySerializer(
            data={"q": request.query_params.get("q", "")}
        )
        serializer.is_valid(raise_exception=True)
        try:
            suggestions = RouteProviderClient().search_locations(
                serializer.validated_data["q"]
            )
        except RouteProviderConfigurationError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RouteProviderError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response({"results": suggestions})


class TripRouteView(APIView):
    permission_classes = (IsAuthenticated,)

    def get_trip(self, user, trip_id):
        return get_object_or_404(accessible_trips(user), pk=trip_id)

    def get(self, request, trip_id):
        trip = self.get_trip(request.user, trip_id)
        route = get_object_or_404(
            Route.objects.filter(trip=trip)
        )
        return Response(RouteSerializer(route).data)

    def post(self, request, trip_id):
        trip = self.get_trip(request.user, trip_id)
        try:
            plan = calculate_trip_route(trip)
        except RouteProviderConfigurationError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RouteProviderError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except (RoutePlanningError, HosPlanningError) as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        return Response(serialize_route_plan(plan))
