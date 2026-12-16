from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from trips.access import accessible_trips
from trips.models import Stop
from trips.serializers import StopSerializer


class TripStopsView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, trip_id):
        trip = get_object_or_404(
            accessible_trips(request.user),
            pk=trip_id,
        )
        stops = list(Stop.objects.filter(trip=trip))
        return Response(
            {
                "fuel_stops": StopSerializer(
                    [stop for stop in stops if stop.stop_type == Stop.Type.FUEL],
                    many=True,
                ).data,
                "rest_stops": StopSerializer(
                    [stop for stop in stops if stop.stop_type == Stop.Type.BREAK],
                    many=True,
                ).data,
                "overnight_stops": StopSerializer(
                    [
                        stop
                        for stop in stops
                        if stop.stop_type == Stop.Type.OVERNIGHT
                    ],
                    many=True,
                ).data,
            }
        )
