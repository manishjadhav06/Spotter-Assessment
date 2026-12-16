from django.db.models import Sum
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import DriverProfile, User
from accounts.permissions import IsAdminRole
from accounts.serializers import DriverProfileSerializer
from hos_engine.models import HosAnalysis
from hos_engine.serializers import HosAnalysisSerializer
from trips.access import accessible_trips
from trips.serializers import TripReadSerializer


class DashboardSummaryView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        trips = accessible_trips(request.user)
        analyzed_trips = HosAnalysis.objects.filter(trip__in=trips)
        analysis_count = analyzed_trips.count()
        compliant_count = analyzed_trips.filter(is_compliant=True).count()
        if request.user.role == User.Role.DISPATCHER:
            driver_count = DriverProfile.objects.filter(
                trips__in=trips
            ).distinct().count()
        else:
            driver_count = int(
                DriverProfile.objects.filter(user=request.user).exists()
            )

        total_miles = trips.aggregate(
            total=Sum("route__distance_miles")
        )["total"] or 0
        compliance_score = (
            round(compliant_count / analysis_count * 100)
            if analysis_count
            else 0
        )
        return Response(
            {
                "trips": trips.count(),
                "drivers": driver_count,
                "miles": float(total_miles),
                "compliance_score": compliance_score,
            }
        )


class TripReportView(generics.ListAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = TripReadSerializer

    def get_queryset(self):
        return accessible_trips(self.request.user)


class DriverReportView(generics.ListAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = DriverProfileSerializer

    def get_queryset(self):
        if self.request.user.role == User.Role.ADMIN:
            return DriverProfile.objects.filter(
                user=self.request.user
            ).select_related("user")
        if self.request.user.role == User.Role.DISPATCHER:
            return DriverProfile.objects.filter(
                trips__in=accessible_trips(self.request.user)
            ).select_related("user").distinct()
        return DriverProfile.objects.filter(
            user=self.request.user
        ).select_related("user")


class ComplianceReportView(generics.ListAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = HosAnalysisSerializer

    def get_queryset(self):
        return HosAnalysis.objects.filter(
            trip__in=accessible_trips(self.request.user)
        ).select_related("trip")


class AdminTripListView(generics.ListAPIView):
    permission_classes = (IsAuthenticated, IsAdminRole)
    serializer_class = TripReadSerializer

    def get_queryset(self):
        return accessible_trips(self.request.user)


class AdminSettingsView(APIView):
    permission_classes = (IsAuthenticated, IsAdminRole)
    message = (
        "System settings are environment-managed and cannot be changed "
        "through this API."
    )

    def get(self, request):
        return Response(
            {"detail": self.message},
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )

    def put(self, request):
        return Response(
            {"detail": self.message},
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )
