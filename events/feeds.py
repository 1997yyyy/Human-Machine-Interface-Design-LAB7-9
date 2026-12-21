from django.contrib.syndication.views import Feed
from django.urls import reverse
from django.utils.feedgenerator import Atom1Feed

from .models import Event, EventStatus


class LatestEventsFeed(Feed):
    title = "Campus Events — афиша"
    description = "Новые и скоро проходящие мероприятия студенческих клубов БГУ."
    link = "events:event_list"

    def items(self):
        return Event.objects.filter(status=EventStatus.PUBLISHED).order_by("-published_at")[:15]

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return item.description[:300] or f"{item.club.name} — {item.category.name}"

    def item_link(self, item):
        return reverse("events:event_detail", args=[item.slug])

    def item_pubdate(self, item):
        return item.published_at

    def item_categories(self, item):
        return [item.category.name, item.club.name]

    def item_author_name(self, item):
        return item.club.name


class LatestEventsAtomFeed(LatestEventsFeed):
    feed_type = Atom1Feed
    subtitle = LatestEventsFeed.description
