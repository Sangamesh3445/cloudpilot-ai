from django_filters.rest_framework import DjangoFilterBackend, FilterSet, ModelChoiceFilter
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.ownership import owned_drivers, owned_fleets, owned_trips, owned_vehicles
from services.trip_status_service import TripStatusService
from .models import Trip
from .serializers import TripSerializer


class TripFilter(FilterSet):
    fleet = ModelChoiceFilter(queryset=lambda request: owned_fleets(getattr(request, "user", None)))
    vehicle = ModelChoiceFilter(queryset=lambda request: owned_vehicles(getattr(request, "user", None)))
    driver = ModelChoiceFilter(queryset=lambda request: owned_drivers(getattr(request, "user", None)))

    class Meta:
        model = Trip
        fields = ("status", "fleet", "vehicle", "driver")


class TripViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing trips.
    """

    queryset = Trip.objects.none()

    serializer_class = TripSerializer
    permission_classes = [IsAuthenticated]

    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    filterset_class = TripFilter

    search_fields = [
        "current_location",
        "dropoff_location",
    ]

    ordering_fields = [
        "created_at",
        "updated_at",
        "distance_km",
        "duration_hr",
    ]

    ordering = [
        "-created_at",
    ]
    def get_queryset(self):
        return owned_trips(self.request.user)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        trip = self.get_object()

        TripStatusService.complete_trip(trip)

        return Response(
            {"message": "Trip completed successfully."},
            status=status.HTTP_200_OK,
        )