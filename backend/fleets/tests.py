"""JWT-authenticated regression tests for tenant isolation and dashboard access."""
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from drivers.models import Driver
from fleets.models import Fleet
from vehicles.models import Vehicle
from trips.models import Trip


class FleetAccessTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.alice = User.objects.create_user(username="alice", password="alice-test-password")
        cls.bob = User.objects.create_user(username="bob", password="bob-test-password")
        cls.fleet_a = Fleet.objects.create(owner=cls.alice, fleet_name="Alice Fleet", fleet_code="ALICE", manager_name="Alice Manager")
        cls.fleet_b = Fleet.objects.create(owner=cls.bob, fleet_name="Bob Fleet", fleet_code="BOB", manager_name="Bob Manager")
        cls.legacy = Fleet.objects.create(fleet_name="Legacy Fleet", fleet_code="LEGACY", manager_name="Legacy Manager")
        cls.driver_a = cls.make_driver(cls.alice, "alice")
        cls.driver_b = cls.make_driver(cls.bob, "bob")
        cls.vehicle_a = cls.make_vehicle(cls.alice, cls.fleet_a, "ALICE-VEH")
        cls.vehicle_b = cls.make_vehicle(cls.bob, cls.fleet_b, "BOB-VEH")

    @classmethod
    def make_driver(cls, owner, name):
        return Driver.objects.create(owner=owner, first_name=name, last_name="Driver", email=f"{name}@example.invalid", phone="1234567890", license_number=f"LIC-{name}", license_expiry=date.today() + timedelta(days=5))

    @classmethod
    def make_vehicle(cls, owner, fleet, number):
        return Vehicle.objects.create(owner=owner, fleet=fleet, vehicle_number=number, manufacturer="Test", model="Truck", manufacturing_year=2020, vehicle_type="TRUCK", fuel_type="DIESEL", capacity_kg=1000)

    def login(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")

    def fleet_url(self, fleet):
        return f"/api/fleets/{fleet.pk}/"

    def trip_payload(self, **changes):
        payload = {"fleet": str(self.fleet_a.pk), "vehicle": str(self.vehicle_a.pk), "driver": str(self.driver_a.pk), "current_location": "Start", "dropoff_location": "End", "status": "PLANNED"}
        payload.update(changes)
        return payload

    def make_trip(self, fleet, vehicle, driver, name):
        return Trip.objects.create(fleet=fleet, vehicle=vehicle, driver=driver, current_location=name, dropoff_location="End", distance_km=10, duration_hr=1, status="COMPLETED")

    def test_anonymous_cannot_access_fleet_or_dashboard(self):
        for endpoint in ("/api/fleets/", self.fleet_url(self.fleet_a), "/api/dashboard/"):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.client.get(endpoint).status_code, 401)

    def test_list_scoped_to_each_user(self):
        for user, fleet in ((self.alice, self.fleet_a), (self.bob, self.fleet_b)):
            with self.subTest(user=user.username):
                self.login(user)
                result = self.client.get("/api/fleets/").json()
                self.assertEqual(result["count"], 1)
                self.assertEqual([r["id"] for r in result["results"]], [str(fleet.pk)])

    def test_cross_user_fleet_retrieve_update_delete_and_legacy_denied(self):
        self.login(self.alice)
        for target in (self.fleet_b, self.legacy):
            url = self.fleet_url(target)
            with self.subTest(target=target.pk):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.patch(url, {"fleet_name": "Changed"}, format="json").status_code, 404)
                self.assertEqual(self.client.put(url, {}, format="json").status_code, 404)
                self.assertEqual(self.client.delete(url).status_code, 404)
        self.fleet_b.refresh_from_db()
        self.assertEqual(self.fleet_b.fleet_name, "Bob Fleet")
        self.assertTrue(Fleet.objects.filter(pk=self.legacy.pk).exists())

    def test_owner_can_retrieve_and_edit_own_fleet(self):
        self.login(self.alice)
        url = self.fleet_url(self.fleet_a)
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.patch(url, {"fleet_name": "Alice Updated", "owner": self.bob.pk}, format="json")
        self.assertEqual(response.status_code, 200)
        self.fleet_a.refresh_from_db()
        self.assertEqual(self.fleet_a.fleet_name, "Alice Updated")
        self.assertEqual(self.fleet_a.owner, self.alice)

    def test_create_stamps_authenticated_owner(self):
        self.login(self.alice)
        response = self.client.post("/api/fleets/", {"fleet_name": "New Fleet", "fleet_code": "NEW", "manager_name": "Test Manager", "owner": self.bob.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Fleet.objects.get(pk=response.data["id"]).owner, self.alice)

    def test_search_and_filters_do_not_bypass_scope(self):
        self.login(self.alice)
        response = self.client.get("/api/fleets/", {"search": "Bob", "status": "ACTIVE"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 0)

    def test_dashboard_only_includes_own_fleets_and_related_data(self):
        self.make_trip(self.fleet_a, self.vehicle_a, self.driver_a, "Alice trip")
        self.make_trip(self.fleet_b, self.vehicle_b, self.driver_b, "Bob trip")
        for user, fleet, driver, vehicle, location in ((self.alice, self.fleet_a, self.driver_a, self.vehicle_a, "Alice trip"), (self.bob, self.fleet_b, self.driver_b, self.vehicle_b, "Bob trip")):
            with self.subTest(user=user.username):
                self.login(user)
                response = self.client.get("/api/dashboard/")
                self.assertEqual(response.status_code, 200, response.data)
                data = response.json()["data"]
                self.assertEqual(data["fleets"]["total"], 1)
                self.assertEqual(data["fleets"]["list"][0]["id"], str(fleet.pk))
                self.assertEqual(data["fleets"]["list"][0]["vehicle_count"], 1)
                self.assertEqual(data["drivers"]["total"], 1)
                self.assertEqual(data["vehicles"]["total"], 1)
                self.assertEqual(data["trips"]["total"], 1)
                self.assertEqual(data["recent_trips"][0]["current_location"], location)
                self.assertEqual(data["alerts"]["license_expiry"][0]["driver_id"], str(driver.pk))
                self.assertEqual(data["alerts"]["top_performers"]["vehicle"]["id"], str(vehicle.pk))
                self.assertEqual(data["alerts"]["top_performers"]["driver"]["completed_trips"], 1)

    def test_related_resource_lists_and_details_scoped(self):
        self.login(self.alice)
        for endpoint, own, other in (("drivers", self.driver_a, self.driver_b), ("vehicles", self.vehicle_a, self.vehicle_b)):
            with self.subTest(endpoint=endpoint):
                response = self.client.get(f"/api/{endpoint}/")
                self.assertEqual(response.json()["count"], 1)
                self.assertEqual(response.json()["results"][0]["id"], str(own.pk))
                url = f"/api/{endpoint}/{other.pk}/"
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.patch(url, {}, format="json").status_code, 404)
                self.assertEqual(self.client.delete(url).status_code, 404)

    def test_related_vehicle_assignments_cannot_cross_users(self):
        self.login(self.alice)
        url = f"/api/vehicles/{self.vehicle_a.pk}/"
        for payload in ({"fleet": str(self.fleet_b.pk)}, {"assigned_driver": str(self.driver_b.pk)}):
            self.assertEqual(self.client.patch(url, payload, format="json").status_code, 400)
        self.vehicle_a.refresh_from_db()
        self.assertEqual(self.vehicle_a.fleet, self.fleet_a)
        self.assertIsNone(self.vehicle_a.assigned_driver)

    def test_cross_tenant_trip_creation_rejected_without_route_calls(self):
        self.login(self.alice)
        for field, target in (("fleet", self.fleet_b), ("vehicle", self.vehicle_b), ("driver", self.driver_b)):
            with self.subTest(field=field), patch("services.trip_service.RouteService.calculate_route") as route:
                response = self.client.post("/api/trips/", self.trip_payload(**{field: str(target.pk)}), format="json")
                self.assertEqual(response.status_code, 400, response.data)
                route.assert_not_called()

    def test_owned_trip_create_succeeds_with_mocked_routing(self):
        self.login(self.alice)
        with patch("services.trip_service.GeocodingService.geocode", return_value=[0, 0]), patch("services.trip_service.RouteService.calculate_route", return_value={"distance_km": 12.0, "duration_hr": 1.2}):
            response = self.client.post("/api/trips/", self.trip_payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Trip.objects.get(pk=response.data["id"]).fleet, self.fleet_a)

    def test_trip_list_detail_mutations_completion_and_filter_scoped(self):
        trip_a = self.make_trip(self.fleet_a, self.vehicle_a, self.driver_a, "Alice trip")
        trip_b = self.make_trip(self.fleet_b, self.vehicle_b, self.driver_b, "Bob trip")
        self.login(self.alice)
        response = self.client.get("/api/trips/")
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["id"], str(trip_a.pk))
        url = f"/api/trips/{trip_b.pk}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.post(f"{url}complete/", {}, format="json").status_code, 404)
        self.assertEqual(self.client.get("/api/trips/", {"fleet": str(self.fleet_b.pk)}).status_code, 400)
        self.assertEqual(self.client.patch(f"/api/trips/{trip_a.pk}/", {"fleet": str(self.fleet_b.pk)}, format="json").status_code, 400)

    def test_inconsistent_legacy_links_fail_closed(self):
        self.make_vehicle(self.alice, self.fleet_b, "MISMATCH")
        self.make_trip(self.fleet_a, self.vehicle_b, self.driver_b, "Invalid legacy trip")
        self.login(self.alice)
        self.assertEqual(self.client.get("/api/vehicles/").json()["count"], 1)
        self.assertEqual(self.client.get("/api/trips/").json()["count"], 0)
        self.assertEqual(self.client.get("/api/dashboard/").json()["data"]["trips"]["total"], 0)
