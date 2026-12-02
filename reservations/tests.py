from datetime import date, time, timedelta

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from shops.models import Service, Shop

from .models import Reservation

PASSWORD = "Pass12345!"


class ReservationTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user("op1", "op1@test.com", PASSWORD, role=User.Role.OPERATOR)
        self.operator2 = User.objects.create_user("op2", "op2@test.com", PASSWORD, role=User.Role.OPERATOR)
        self.customer = User.objects.create_user("cust1", "c1@test.com", PASSWORD, role=User.Role.CUSTOMER)
        self.customer2 = User.objects.create_user("cust2", "c2@test.com", PASSWORD, role=User.Role.CUSTOMER)
        self.shop = Shop.objects.create(
            operator=self.operator, name="Test Wash", address="Cebu",
            opening_time=time(8, 0), closing_time=time(18, 0), slot_capacity=1)
        self.service = Service.objects.create(shop=self.shop, name="Basic", price=150, duration_minutes=30)
        self.long_service = Service.objects.create(shop=self.shop, name="Detail", price=500, duration_minutes=120)
        self.day = date.today() + timedelta(days=3)

    def login(self, user):
        self.assertTrue(self.client.login(username=user.username, password=PASSWORD))

    def payload(self, **overrides):
        data = {"service": self.service.pk, "date": self.day.isoformat(),
                "start_time": "09:00", "vehicle_plate": "ABC 1234", "notes": ""}
        data.update(overrides)
        return data

    def make_reservation(self, customer=None, **kwargs):
        defaults = dict(customer=customer or self.customer, shop=self.shop, service=self.service,
                        date=self.day, start_time=time(9, 0), vehicle_plate="ABC1234")
        defaults.update(kwargs)
        return Reservation.objects.create(**defaults)

    # --- valid input ---
    def test_valid_booking_is_saved(self):
        self.login(self.customer)
        response = self.client.post(reverse("reservations:create", args=[self.shop.pk]), self.payload())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertEqual(Reservation.objects.get().customer, self.customer)

    # --- invalid input ---
    def test_past_date_is_rejected(self):
        self.login(self.customer)
        past = (date.today() - timedelta(days=1)).isoformat()
        response = self.client.post(reverse("reservations:create", args=[self.shop.pk]), self.payload(date=past))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_invalid_plate_is_rejected(self):
        self.login(self.customer)
        response = self.client.post(reverse("reservations:create", args=[self.shop.pk]),
                                    self.payload(vehicle_plate="!!"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_service_ending_after_closing_is_rejected(self):
        self.login(self.customer)
        response = self.client.post(reverse("reservations:create", args=[self.shop.pk]),
                                    self.payload(service=self.long_service.pk, start_time="17:30"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_double_booking_is_blocked_when_slot_is_full(self):
        self.make_reservation(customer=self.customer2)
        self.login(self.customer)
        response = self.client.post(reverse("reservations:create", args=[self.shop.pk]), self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 1)

    # --- login required ---
    def test_login_required_for_booking(self):
        response = self.client.get(reverse("reservations:create", args=[self.shop.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_login_required_for_my_reservations(self):
        response = self.client.get(reverse("reservations:my_reservations"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    # --- access to another user's record ---
    def test_customer_cannot_edit_another_customers_reservation(self):
        reservation = self.make_reservation(customer=self.customer2)
        self.login(self.customer)
        response = self.client.get(reverse("reservations:update", args=[reservation.pk]))
        self.assertEqual(response.status_code, 404)

    def test_customer_cannot_cancel_another_customers_reservation(self):
        reservation = self.make_reservation(customer=self.customer2)
        self.login(self.customer)
        response = self.client.post(reverse("reservations:cancel", args=[reservation.pk]))
        self.assertEqual(response.status_code, 404)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.PENDING)

    def test_operator_cannot_manage_another_operators_reservation(self):
        reservation = self.make_reservation()
        self.login(self.operator2)
        response = self.client.post(reverse("reservations:set_status", args=[reservation.pk, "confirm"]))
        self.assertEqual(response.status_code, 404)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.PENDING)

    # --- role checks ---
    def test_operator_cannot_open_customer_booking_page(self):
        self.login(self.operator)
        response = self.client.get(reverse("reservations:create", args=[self.shop.pk]))
        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_open_operator_reservation_page(self):
        self.login(self.customer)
        response = self.client.get(reverse("reservations:shop_reservations"))
        self.assertEqual(response.status_code, 403)

    # --- POST-only actions and workflow ---
    def test_cancel_rejects_get_requests(self):
        reservation = self.make_reservation()
        self.login(self.customer)
        response = self.client.get(reverse("reservations:cancel", args=[reservation.pk]))
        self.assertEqual(response.status_code, 405)

    def test_operator_can_confirm_own_shop_reservation(self):
        reservation = self.make_reservation()
        self.login(self.operator)
        response = self.client.post(reverse("reservations:set_status", args=[reservation.pk, "confirm"]))
        self.assertEqual(response.status_code, 302)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CONFIRMED)

    def test_pending_reservation_cannot_be_completed_directly(self):
        reservation = self.make_reservation()
        self.login(self.operator)
        self.client.post(reverse("reservations:set_status", args=[reservation.pk, "complete"]))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.PENDING)