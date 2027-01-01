"""User-scoped querysets. No entitlement is inferred from a legacy NULL owner."""
from django.db.models import Q

from drivers.models import Driver
from fleets.models import Fleet
from vehicles.models import Vehicle
from trips.models import Trip


def _owned(model, user):
    if not getattr(user, "is_authenticated", False):
        return model.objects.none()
    return model.objects.filter(owner=user)


def owned_fleets(user):
    return _owned(Fleet, user)


def owned_drivers(user):
    return _owned(Driver, user)


def owned_vehicles(user):
    # Fail closed if legacy/admin-assigned references are inconsistent.
    if not getattr(user, "is_authenticated", False):
        return Vehicle.objects.none()
    return (
        _owned(Vehicle, user)
        .filter(Q(fleet__isnull=True) | Q(fleet__owner=user))
        .filter(Q(assigned_driver__isnull=True) | Q(assigned_driver__owner=user))
        .select_related("fleet", "assigned_driver")
    )


def owned_trips(user):
    if not getattr(user, "is_authenticated", False):
        return Trip.objects.none()
    return Trip.objects.filter(
        fleet__owner=user,
        vehicle__in=owned_vehicles(user),
        driver__in=owned_drivers(user),
    ).select_related("fleet", "vehicle", "driver")
