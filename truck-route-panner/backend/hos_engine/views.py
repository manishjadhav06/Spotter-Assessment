from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from hos_engine.models import HosAnalysis
from hos_engine.serializers import (
    HosAnalysisRequestSerializer,
    HosAnalysisSerializer,
)
from hos_engine.services import RouteNotReadyError, calculate_trip_hos
from trips.access import accessible_trips


class TripHosAnalysisView(APIView):
    permission_classes = (IsAuthenticated,)

    def get_trip(self, user, trip_id):
        return get_object_or_404(accessible_trips(user), pk=trip_id)

    def get(self, request, trip_id):
        trip = self.get_trip(request.user, trip_id)
        analysis = get_object_or_404(
            HosAnalysis.objects.filter(trip=trip)
        )
        return Response(HosAnalysisSerializer(analysis).data)

    def post(self, request, trip_id):
        trip = self.get_trip(request.user, trip_id)
        serializer = HosAnalysisRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            analysis = calculate_trip_hos(
                trip,
                **serializer.validated_data,
            )
        except RouteNotReadyError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_409_CONFLICT,
            )
        except ValueError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(HosAnalysisSerializer(analysis).data)
