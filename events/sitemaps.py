from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Event, EventStatus


class EventSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Event.objects.filter(status=EventStatus.PUBLISHED).order_by("-published_at")

    def lastmod(self, obj):
        return obj.published_at or obj.created_at


class StaticViewSitemap(Sitemap):
    priority = 0.5
    changefreq = "daily"

    def items(self):
        return ["events:event_list", "events:event_search"]

    def location(self, item):
        return reverse(item)
