from django.db.models import Count, Q



class PerformanceService:

    @staticmethod
    def get_top_performers(drivers, vehicles, trips):

        # ----------------------------------------
        # Top Driver
        # ----------------------------------------

        top_driver = (
            drivers
            .annotate(
                completed_trips=Count(
                    "trips",
                    filter=Q(trips__status="COMPLETED", trips__in=trips)
                )
            )
            .order_by("-completed_trips")
            .first()
        )

        # ----------------------------------------
        # Top Vehicle
        # ----------------------------------------

        top_vehicle = (
            vehicles
            .annotate(
                completed_trips=Count(
                    "trips",
                    filter=Q(trips__status="COMPLETED", trips__in=trips)
                )
            )
            .order_by("-completed_trips")
            .first()
        )

        return {

            "driver": {

                "id": (
                    str(top_driver.id)
                    if top_driver else None
                ),

                "name": (
                    f"{top_driver.first_name} {top_driver.last_name}"
                    if top_driver else None
                ),

                "completed_trips": (
                    top_driver.completed_trips
                    if top_driver else 0
                ),
            },

            "vehicle": {

                "id": (
                    str(top_vehicle.id)
                    if top_vehicle else None
                ),

                "vehicle_number": (
                    top_vehicle.vehicle_number
                    if top_vehicle else None
                ),

                "completed_trips": (
                    top_vehicle.completed_trips
                    if top_vehicle else 0
                ),
            },
        }