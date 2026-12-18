from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Destination, Tour, TourImage


class TourValidationTests(TestCase):
    def setUp(self):
        self.destination = Destination.objects.create(name="Китай", slug="china")
        self.tour = Tour(destination=self.destination, title="Тестовый тур", slug="test-tour", nights=6, hotel_stars=4, price=Decimal("260000.00"), currency=Tour.Currency.RUB, price_basis=Tour.PriceBasis.TOTAL, price_details="За 2 взрослых")

    def test_total_price_with_details_is_valid(self):
        self.tour.full_clean()

    def test_price_requires_basis(self):
        self.tour.price_basis = ""

        with self.assertRaises(ValidationError) as context:
            self.tour.full_clean()

        self.assertIn("price_basis", context.exception.message_dict)

    def test_total_price_requires_details(self):
        for details in ("", "   "):
            with self.subTest(details=details):
                self.tour.price_details = details

                with self.assertRaises(ValidationError) as context:
                    self.tour.full_clean()

                self.assertIn("price_details", context.exception.message_dict)

    def test_per_person_price_is_valid(self):
        self.tour.price = Decimal("130000.00")
        self.tour.price_basis = Tour.PriceBasis.PER_PERSON
        self.tour.price_details = ""

        self.tour.full_clean()

    def test_price_on_request_is_valid(self):
        self.tour.price = None
        self.tour.price_basis = ""
        self.tour.price_details = ""
        self.tour.price_from = False

        self.tour.full_clean()

    def test_price_from_requires_price(self):
        self.tour.price = None
        self.tour.price_from = True

        with self.assertRaises(ValidationError) as context:
            self.tour.full_clean()

        self.assertIn("price_from", context.exception.message_dict)

    def test_price_from_with_price_is_valid(self):
        self.tour.price_from = True

        self.tour.full_clean()

    def test_price_must_be_positive(self):
        for price in (Decimal("0.00"), Decimal("-0.01")):
            with self.subTest(price=price):
                self.tour.price = price

                with self.assertRaises(ValidationError) as context:
                    self.tour.full_clean()

                self.assertIn("price", context.exception.message_dict)

    def test_minimum_price_is_valid(self):
        self.tour.price = Decimal("0.01")

        self.tour.full_clean()

    def test_currency_is_required(self):
        self.tour.currency = ""

        with self.assertRaises(ValidationError) as context:
            self.tour.full_clean()

        self.assertIn("currency", context.exception.message_dict)

    def test_nights_must_be_positive(self):
        self.tour.nights = 0

        with self.assertRaises(ValidationError) as context:
            self.tour.full_clean()

        self.assertIn("nights", context.exception.message_dict)

    def test_one_night_is_valid(self):
        self.tour.nights = 1

        self.tour.full_clean()

    def test_hotel_stars_outside_range_are_invalid(self):
        for stars in (0, 6):
            with self.subTest(stars=stars):
                self.tour.hotel_stars = stars

                with self.assertRaises(ValidationError) as context:
                    self.tour.full_clean()

                self.assertIn("hotel_stars", context.exception.message_dict)

    def test_hotel_star_boundaries_are_valid(self):
        for stars in (1, 5):
            with self.subTest(stars=stars):
                self.tour.hotel_stars = stars

                self.tour.full_clean()

    def test_optional_trip_details_can_be_empty(self):
        self.tour.departure_city = ""
        self.tour.departure_date = None
        self.tour.nights = None
        self.tour.hotel_name = ""
        self.tour.hotel_stars = None
        self.tour.resort = ""
        self.tour.meal = ""
        self.tour.meal_details = ""

        self.tour.full_clean()


class CatalogRelationsTests(TestCase):
    def setUp(self):
        self.destination = Destination.objects.create(name="Китай", slug="china")
        self.tour = Tour.objects.create(destination=self.destination, title="Тестовый тур", slug="test-tour")

    def test_destination_with_tour_cannot_be_deleted(self):
        self.assertRaises(ProtectedError, self.destination.delete)

        self.assertTrue(Destination.objects.filter(pk=self.destination.pk).exists())
        self.assertTrue(Tour.objects.filter(pk=self.tour.pk).exists())

    def test_images_are_ordered_by_sort_order_then_pk(self):
        last_image = TourImage.objects.create(tour=self.tour, image="tours/test-last.jpg", sort_order=10)
        first_image = TourImage.objects.create(tour=self.tour, image="tours/test-first.jpg", sort_order=0)
        second_image = TourImage.objects.create(tour=self.tour, image="tours/test-second.jpg", sort_order=0)

        self.assertEqual(list(self.tour.images.all()), [first_image, second_image, last_image])

    def test_deleting_tour_deletes_image_records(self):
        tour_pk = self.tour.pk
        image = TourImage.objects.create(tour=self.tour, image="tours/test-photo.jpg")
        image_pk = image.pk

        self.tour.delete()

        self.assertFalse(Tour.objects.filter(pk=tour_pk).exists())
        self.assertFalse(TourImage.objects.filter(pk=image_pk).exists())
        self.assertTrue(Destination.objects.filter(pk=self.destination.pk).exists())


class CatalogViewsTests(TestCase):
    def setUp(self):
        self.destination = Destination.objects.create(name="Китай", slug="china", is_active=True)
        self.tour = Tour.objects.create(destination=self.destination, title="Тестовый тур", slug="test-tour", is_active=True)

    def test_tour_list_shows_published_tour(self):
        url = reverse("catalog:tour_list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/tour_list.html")
        self.assertContains(response, self.tour.title)

    def test_expired_tour_is_unavailable_in_public_entry_points(self):
        self.tour.departure_date = timezone.localdate() - timedelta(days=1)
        self.tour.save(update_fields=["departure_date"])

        self.assertNotContains(self.client.get(reverse("home")), self.tour.title)
        favorites = self.client.get(reverse("catalog:favorites_items"), {"ids": self.tour.pk})
        self.assertNotContains(favorites, self.tour.title)
        self.assertIn("no-store", favorites["Cache-Control"])

        for route in ("catalog:tour_detail", "inquiries:tour_create"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route, args=[self.tour.slug]))
                self.assertEqual(response.status_code, 404)

    def test_tour_list_hides_unpublished_tour(self):
        self.tour.is_active = False
        self.tour.save()
        url = reverse("catalog:tour_list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.tour.title)

    def test_tour_list_hides_inactive_destination(self):
        self.destination.is_active = False
        self.destination.save()
        url = reverse("catalog:tour_list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.tour.title)

    def test_tour_detail_shows_published_tour(self):
        url = reverse("catalog:tour_detail", kwargs={"slug": self.tour.slug})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.tour.title)
        self.assertTemplateUsed(response, "catalog/tour_detail.html")

    def test_tour_detail_hides_unpublished_tour(self):
        self.tour.is_active = False
        self.tour.save()

        url = reverse("catalog:tour_detail", kwargs={"slug": self.tour.slug})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_tour_detail_hides_inactive_destination(self):
        self.destination.is_active = False
        self.destination.save()

        url = reverse("catalog:tour_detail", kwargs={"slug": self.tour.slug})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_tour_detail_returns_404_for_unknown_slug(self):
        url = reverse("catalog:tour_detail", kwargs={"slug": "missing-tour"})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_tour_list_paginates_by_twelve(self):
        for i in range(12):
            Tour.objects.create(
                destination=self.destination,
                title=f"Дополнительный тур {i}",
                slug=f"extra-tour-{i}",
                is_active=True,
            )
        
        url = reverse("catalog:tour_list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["tours"]), 12)
        self.assertTrue(response.context["page_obj"].has_next())

        response = self.client.get(url, {"page": 2})

        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["tours"]), 1)
        self.assertFalse(response.context["page_obj"].has_next())


class CatalogFilterTests(TestCase):
    def setUp(self):
        self.today = date(2026, 12, 9)
        self.enterContext(patch("catalog.forms.timezone.localdate", return_value=self.today))
        self.destination1 = Destination.objects.create(name="Китай", slug="china", is_active=True)
        self.destination2 = Destination.objects.create(name="Турция", slug="turkey", is_active=True)
        self.tour1 = Tour.objects.create(destination=self.destination1, title="Первый", slug="test-tour1", meal="BB", departure_date=date(2026, 12, 10), is_active=True)
        self.tour2 = Tour.objects.create(destination=self.destination1, title="Второй", slug="test-tour2", meal="AI", departure_date=date(2026, 12, 15), is_active=True)
        self.tour3 = Tour.objects.create(destination=self.destination2, title="Третий", slug="test-tour3", meal="BB", departure_date=date(2026, 12, 20), is_active=True)
    
    def test_filter_by_departure_date(self):
        url = reverse("catalog:tour_list")
        cases = [
            ({"departure_from": "2026-12-15"}, [self.tour2, self.tour3]),
            ({"departure_to": "2026-12-15"}, [self.tour1, self.tour2]),
            ({"departure_from": "2026-12-10", "departure_to": "2026-12-15"}, [self.tour1, self.tour2]),
            ({"departure_from": "2026-12-15", "departure_to": "2026-12-15"}, [self.tour2])]

        for params, expected_tours in cases:
            with self.subTest(params=params):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 200)
                self.assertCountEqual(response.context["tours"], expected_tours)

    def test_reversed_departure_range_shows_error(self):
        response = self.client.get(
            reverse("catalog:tour_list"),
            {"departure_from": "2026-12-20", "departure_to": "2026-12-10"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("departure_to", response.context["filter_form"].errors)
        self.assertContains(response, "data-has-errors")

    def test_past_departures_are_unavailable_in_search(self):
        Tour.objects.filter(pk=self.tour1.pk).update(departure_date=date(2026, 12, 8))
        self.tour2.departure_date = self.today
        self.tour2.save(update_fields=["departure_date"])
        self.tour3.departure_date = None
        self.tour3.save(update_fields=["departure_date"])
        url = reverse("catalog:tour_list")

        response = self.client.get(url)
        self.assertCountEqual(response.context["tours"], [self.tour2, self.tour3])
        self.assertContains(response, 'min="2026-12-09"', count=2)

        for field in ("departure_from", "departure_to"):
            with self.subTest(field=field):
                response = self.client.get(url, {field: "2026-12-08"})
                self.assertIn(field, response.context["filter_form"].errors)
                self.assertFalse(response.context["tours"])
    
    def test_filter_by_destination(self):
        response = self.client.get(reverse("catalog:tour_list"), {"destination": "china"})

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context["tours"], [self.tour1, self.tour2])

    def test_filter_by_meal(self):
        response = self.client.get(reverse("catalog:tour_list"), {"meal": "BB"})

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context["tours"], [self.tour1, self.tour3])

    def test_filters_work_together(self):
        response = self.client.get(reverse("catalog:tour_list"), {"destination": "china", "meal": "BB"})

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context["tours"], [self.tour1])

    def test_unknown_destination_returns_empty_list(self):
        response = self.client.get(reverse("catalog:tour_list"), {"destination": "missing"})

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context["tours"], [])

    def test_unknown_meal_returns_empty_list(self):
        response = self.client.get(reverse("catalog:tour_list"), {"meal": "invalid"})

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context["tours"], [])

    def test_inactive_destination_is_not_in_filter_choices(self):
        self.destination1.is_active = False
        self.destination1.save()

        response = self.client.get(reverse("catalog:tour_list"), {"destination": "china"})

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(self.destination1, response.context["destinations"])
        self.assertIn(self.destination2, response.context["destinations"])
        self.assertCountEqual(response.context["tours"], [])

    def test_filtered_catalog_pagination(self):
        for i in range(12):
            Tour.objects.create(destination=self.destination1, title=f"Дополнительный тур {i}", slug=f"extra-tour-{i}", is_active=True, meal="BB")

        response = self.client.get(reverse("catalog:tour_list"), {"destination": "china", "meal": "BB", "page": 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(response.context["page_obj"].paginator.count, 13)
        self.assertEqual(len(response.context["tours"]), 1)
        self.assertFalse(response.context["page_obj"].has_next())
        self.assertTrue(response.context["page_obj"].has_previous())

        tour = response.context["tours"][0]
        self.assertEqual(tour.destination_id, self.destination1.pk)
        self.assertEqual(tour.meal, "BB")

    def test_price_range_matches_currency_and_basis(self):
        Tour.objects.filter(pk=self.tour1.pk).update(price=Decimal("100000.00"), currency=Tour.Currency.RUB, price_basis=Tour.PriceBasis.PER_PERSON, price_from=True)
        Tour.objects.filter(pk=self.tour2.pk).update(price=Decimal("100000.00"), currency=Tour.Currency.USD, price_basis=Tour.PriceBasis.PER_PERSON)
        Tour.objects.filter(pk=self.tour3.pk).update(price=Decimal("100000.00"), currency=Tour.Currency.RUB, price_basis=Tour.PriceBasis.TOTAL, price_details="За 2 взрослых")

        for slug, amount in (("below-budget", "79999.99"), ("above-budget", "100000.01"), ("without-price", None)):
            price = Decimal(amount) if amount is not None else None
            basis = Tour.PriceBasis.PER_PERSON if price is not None else ""
            Tour.objects.create(destination=self.destination1, title=slug, slug=slug, is_active=True, price=price, currency=Tour.Currency.RUB, price_basis=basis)

        response = self.client.get(reverse("catalog:tour_list"), {"price_min": "80000", "price_max": "100000", "currency": Tour.Currency.RUB, "price_basis": Tour.PriceBasis.PER_PERSON})

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context["tours"], [self.tour1])

    def test_price_requires_currency_and_basis(self):
        response = self.client.get(reverse("catalog:tour_list"), {"price_max": "100000"})

        self.assertEqual(response.status_code, 200)
        self.assertIn("currency", response.context["filter_form"].errors)
        self.assertIn("price_basis", response.context["filter_form"].errors)
        self.assertCountEqual(response.context["tours"], [])

    def test_reversed_price_range_shows_error(self):
        response = self.client.get(reverse("catalog:tour_list"), {"price_min": "100000", "price_max": "80000", "currency": Tour.Currency.RUB, "price_basis": Tour.PriceBasis.PER_PERSON})

        self.assertEqual(response.status_code, 200)
        self.assertIn("price_max", response.context["filter_form"].errors)
        self.assertCountEqual(response.context["tours"], [])

    def test_price_choices_without_amount_keep_unpriced_tours(self):
        response = self.client.get(reverse("catalog:tour_list"), {"currency": Tour.Currency.RUB, "price_basis": Tour.PriceBasis.PER_PERSON})

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.context["tours"], [self.tour1, self.tour2, self.tour3])
