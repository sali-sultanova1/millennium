from django.db.models import Q
from django.utils import timezone

from .models import Tour

MAX_TOUR_ID = (1 << 63) - 1


def published_tours(today=None):
    today = today if today is not None else timezone.localdate()
    return (
        Tour.objects.filter(
            Q(departure_date__isnull=True) | Q(departure_date__gte=today),
            is_active=True,
            destination__is_active=True,
        )
        .select_related("destination")
        .prefetch_related("images")
    )


def parse_tour_ids(values):
    ids = {}
    for value in values:
        if not (0 < len(value) <= 19 and value.isascii() and value.isdecimal()):
            continue
        tour_id = int(value)
        if 0 < tour_id <= MAX_TOUR_ID:
            ids[tour_id] = None
    return list(ids)


def selected_published_tours(ids):
    available = published_tours().in_bulk(ids)
    return [available[tour_id] for tour_id in ids if tour_id in available]
