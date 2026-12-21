# -*- coding: utf-8 -*-
"""
Свои теги и фильтры шаблонов (глава 3 книги).

simple_tag           — последние / популярные / похожие мероприятия;
filter plural_ru     — правильное склонение «1 мероприятие / 2 мероприятия»;
filter stars         — звёздная шкала рейтинга.
"""
from django import template
from django.db.models import Count

from ..models import Event, EventStatus, ReviewStatus

register = template.Library()


def _published():
    return Event.objects.filter(status=EventStatus.PUBLISHED)


@register.simple_tag
def latest_events(count=3):
    return _published().order_by("-published_at")[:count]


@register.simple_tag
def popular_events(count=3):
    """Самые востребованные: больше всего записей на потоки."""
    return list(
        _published()
        .annotate(reg_count=Count("sessions__registrations", distinct=True))
        .filter(reg_count__gt=0)
        .order_by("-reg_count", "-published_at")[:count]
    )


@register.simple_tag
def similar_events(event, count=3):
    """Похожие мероприятия: пересечение тегов, затем та же категория."""
    by_tags = []
    tag_ids = list(event.tags.values_list("id", flat=True))
    if tag_ids:
        by_tags = list(
            _published()
            .filter(tags__id__in=tag_ids)
            .exclude(pk=event.pk)
            .annotate(shared=Count("tags"))
            .order_by("-shared", "-published_at")[:count]
        )
    if len(by_tags) < count:
        extra = (
            _published()
            .filter(category=event.category)
            .exclude(pk=event.pk)
            .exclude(pk__in=[e.pk for e in by_tags])
            .order_by("-published_at")[: count - len(by_tags)]
        )
        by_tags.extend(extra)
    return by_tags


@register.simple_tag
def all_tags():
    from taggit.models import Tag

    return Tag.objects.annotate(n=Count("taggit_taggeditem_items")).order_by("-n")[:12]


# --- фильтры -------------------------------------------------------------
@register.filter
def plural_ru(value, forms="мероприятие,мероприятия,мероприятий"):
    """Русское склонение: 1 мероприятие, 2 мероприятия, 5 мероприятий."""
    try:
        n = abs(int(value))
    except (ValueError, TypeError):
        return value
    one, few, many = [f.strip() for f in forms.split(",")]
    n10, n100 = n % 10, n % 100
    if 11 <= n100 <= 19:
        word = many
    elif n10 == 1:
        word = one
    elif 2 <= n10 <= 4:
        word = few
    else:
        word = many
    return f"{n} {word}"


@register.filter
def stars(value):
    """5 → «★★★★★», 3.5 → «★★★☆☆»."""
    try:
        n = int(round(float(value)))
    except (ValueError, TypeError):
        return ""
    n = max(0, min(5, n))
    return "★" * n + "☆" * (5 - n)


@register.simple_tag
def review_count(event):
    return event.reviews.filter(status=ReviewStatus.PUBLISHED).count()
