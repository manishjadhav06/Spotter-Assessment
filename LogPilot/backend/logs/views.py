from pathlib import Path

from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import RetrieveAPIView

from logs.models import DailyLog, DutyEvent, LogExport
from logs.rendering import render_daily_log_svg
from logs.serializers import (
    DailyLogSerializer,
    DutyEventLocationUpdateSerializer,
    GenerateLogsRequestSerializer,
)
from logs.services import (
    LogGenerationError,
    LogsNotReadyError,
    generate_trip_logs,
)
from trips.access import accessible_trips, can_manage_trip


class TripDailyLogsView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, trip_id):
        trip = get_object_or_404(
            accessible_trips(request.user),
            pk=trip_id,
        )
        logs = DailyLog.objects.filter(trip=trip).select_related(
            "driver__user"
        ).prefetch_related("duty_events", "exports")
        return Response(DailyLogSerializer(logs, many=True).data)


class GenerateTripLogsView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request, trip_id):
        trip = get_object_or_404(accessible_trips(request.user), pk=trip_id)
        request_serializer = GenerateLogsRequestSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        timezone_name = request_serializer.validated_data.get("timezone_name")
        try:
            logs = generate_trip_logs(
                trip,
                timezone_name=timezone_name,
            )
        except LogsNotReadyError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_409_CONFLICT,
            )
        except LogGenerationError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        serialized_logs = DailyLogSerializer(logs, many=True).data
        timezone_name = logs[0].timezone_name if logs else timezone_name
        summary = {
            "day_count": len(logs),
            "total_miles": sum(
                (log.total_miles for log in logs),
                start=0,
            ),
            "total_drive_hours": sum(
                (log.total_drive_hours for log in logs),
                start=0,
            ),
            "total_on_duty_hours": sum(
                (log.total_on_duty_hours for log in logs),
                start=0,
            ),
            "total_off_duty_hours": sum(
                (log.total_off_duty_hours for log in logs),
                start=0,
            ),
            "total_sleeper_hours": sum(
                (log.total_sleeper_hours for log in logs),
                start=0,
            ),
        }
        return Response(
            {
                "trip_id": str(trip.pk),
                "timezone_name": timezone_name,
                "summary": summary,
                "logs": serialized_logs,
            },
            status=status.HTTP_201_CREATED,
        )


class DailyLogDetailView(RetrieveAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = DailyLogSerializer
    lookup_url_kwarg = "log_id"

    def get_queryset(self):
        return DailyLog.objects.filter(
            trip__in=accessible_trips(self.request.user)
        ).select_related(
            "trip",
            "driver__user",
        ).prefetch_related(
            "duty_events",
            "exports",
        )


class DailyLogSvgView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, log_id):
        daily_log = get_object_or_404(
            DailyLog.objects.filter(
                trip__in=accessible_trips(request.user)
            ).prefetch_related("duty_events"),
            pk=log_id,
        )
        return HttpResponse(
            render_daily_log_svg(daily_log),
            content_type="image/svg+xml; charset=utf-8",
        )


class DutyEventLocationView(APIView):
    permission_classes = (IsAuthenticated,)

    def patch(self, request, log_id, event_id):
        daily_log = get_object_or_404(
            DailyLog.objects.filter(
                trip__in=accessible_trips(request.user)
            ).select_related("trip", "driver__user"),
            pk=log_id,
        )
        is_assigned_driver = (
            daily_log.driver_id is not None
            and daily_log.driver.user_id == request.user.id
        )
        if not (
            can_manage_trip(request.user, daily_log.trip)
            or is_assigned_driver
        ):
            raise PermissionDenied(
                "You do not have permission to change this log."
            )
        event = get_object_or_404(
            DutyEvent.objects.filter(daily_log=daily_log),
            pk=event_id,
        )
        serializer = DutyEventLocationUpdateSerializer(
            event,
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class DailyLogDownloadView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request, log_id, file_format):
        daily_log = get_object_or_404(
            DailyLog.objects.filter(
                trip__in=accessible_trips(request.user)
            ),
            pk=log_id,
        )
        export = get_object_or_404(
            LogExport.objects.filter(
                daily_log=daily_log,
                format=file_format,
            ).order_by("-generated_at")
        )
        if not export.file:
            return Response(
                {"detail": "The requested log export has no file."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if not export.file.storage.exists(export.file.name):
            return Response(
                {"detail": "The requested log export file was not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        content_types = {
            LogExport.Format.PDF: "application/pdf",
            LogExport.Format.PNG: "image/png",
        }
        return FileResponse(
            export.file.open("rb"),
            as_attachment=True,
            filename=Path(export.file.name).name,
            content_type=content_types[file_format],
        )
