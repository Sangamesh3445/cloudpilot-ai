from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from core.ownership import owned_drivers
from .models import Driver
from .serializers import DriverSerializer


class DriverViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing drivers.
    """

    queryset = Driver.objects.none()

    serializer_class = DriverSerializer

    permission_classes = [
        IsAuthenticated,
    ]

    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    filterset_fields = [
        "status",
    ]

    search_fields = [
        "first_name",
        "last_name",
        "license_number",
        "phone",
    ]

    ordering_fields = [
        "first_name",
        "last_name",
        "created_at",
    ]

    ordering = [
        "first_name",
    ]

    def get_queryset(self):
        return owned_drivers(self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
