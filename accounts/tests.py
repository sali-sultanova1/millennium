from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import RequestLimit
from .rate_limits import RequestRateLimitMiddleware


class RequestRateLimitTests(TestCase):
    @override_settings(RATE_LIMIT_CLIENT_IP_HEADER="HTTP_X_FORWARDED_FOR")
    def test_login_limit_is_shared_between_login_pages_and_expires(self):
        login = {"username": "unused", "password": "unused"}
        proxy_headers = {"HTTP_X_FORWARDED_FOR": "192.0.2.1"}
        limits = {
            "manager:login": ("login", 1, 60),
            "admin:login": ("login", 1, 60),
        }
        with patch.object(RequestRateLimitMiddleware, "limits", limits):
            self.assertEqual(self.client.post(reverse("manager:login"), login, **proxy_headers).status_code, 200)
            blocked = self.client.post(reverse("admin:login"), login, **proxy_headers)
            self.assertEqual(blocked.status_code, 429)
            self.assertGreater(int(blocked["Retry-After"]), 0)
            self.assertEqual(
                self.client.post(reverse("admin:login"), login, HTTP_X_FORWARDED_FOR="192.0.2.2").status_code,
                200,
            )

            RequestLimit.objects.update(resets_at=timezone.now() - timedelta(seconds=1))
            self.assertEqual(self.client.post(reverse("admin:login"), login, **proxy_headers).status_code, 200)

    @override_settings(RATE_LIMIT_CLIENT_IP_HEADER="", SECURE_PROXY_SSL_HEADER=None)
    def test_inquiry_limit_applies_to_submissions_only(self):
        url = reverse("inquiries:create")
        with patch.object(RequestRateLimitMiddleware, "limits", {"inquiries:create": ("inquiry", 1, 60)}):
            self.assertEqual(self.client.post(url).status_code, 200)
            self.assertEqual(self.client.post(url).status_code, 429)
            self.assertEqual(self.client.get(url).status_code, 200)
