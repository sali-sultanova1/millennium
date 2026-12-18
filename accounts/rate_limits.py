from datetime import timedelta
from ipaddress import ip_address
from math import ceil
from secrets import randbelow

from django.conf import settings
from django.db import transaction
from django.shortcuts import render
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import RequestLimit


class RequestRateLimitMiddleware:
    limits = {
        "manager:login": ("login", 20, 300),
        "admin:login": ("login", 20, 300),
        "inquiries:create": ("inquiry", 12, 600),
        "inquiries:tour_create": ("inquiry", 12, 600),
        "inquiries:favorites_create": ("inquiry", 12, 600),
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        if request.method != "POST" or not request.resolver_match:
            return None
        limit = self.limits.get(request.resolver_match.view_name)
        if not limit:
            return None

        header = settings.RATE_LIMIT_CLIENT_IP_HEADER
        if not header and settings.SECURE_PROXY_SSL_HEADER:
            return None
        raw_address = request.META.get(header or "REMOTE_ADDR", "")
        try:
            address = ip_address(raw_address.rsplit(",", 1)[-1].strip())
        except ValueError:
            return None

        scope, maximum, seconds = limit
        key = salted_hmac("millennium.request-limit", f"{scope}:{address}", algorithm="sha256").hexdigest()
        now = timezone.now()
        retry_after = self.count_request(key, now, maximum, seconds)
        if retry_after is not None:
            response = render(request, "429.html", status=429)
            response.headers["Retry-After"] = str(retry_after)
            response.headers["Cache-Control"] = "no-store"
            return response

        if randbelow(100) == 0:
            RequestLimit.objects.filter(resets_at__lte=now).delete()
        return None

    @staticmethod
    @transaction.atomic
    def count_request(key, now, maximum, seconds):
        resets_at = now + timedelta(seconds=seconds)
        bucket, created = RequestLimit.objects.select_for_update().get_or_create(
            key=key, defaults={"count": 1, "resets_at": resets_at}
        )
        if created:
            return None
        if bucket.resets_at <= now:
            bucket.count = 1
            bucket.resets_at = resets_at
        elif bucket.count >= maximum:
            return ceil((bucket.resets_at - now).total_seconds())
        else:
            bucket.count += 1
        bucket.save(update_fields=["count", "resets_at"])
        return None
