"""Быстрый smoke-тест страниц через тестовый клиент Django (без запуска сервера)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.test import Client  # noqa: E402

from events.models import Event  # noqa: E402

client = Client()
event = Event.objects.filter(status="Опубликовано").first()
urls = [
    "/",
    "/search/?q=робот",
    "/sitemap.xml",
    "/rss/",
    "/atom/",
    f"/events/{event.slug}/",
    f"/events/{event.id}/share/",
    "/my/",
    "/accounts/login/",
    "/accounts/signup/",
]
bad = 0
for url in urls:
    try:
        r = client.get(url)
        print(r.status_code, url, len(r.content))
        bad += r.status_code != 200
    except Exception as exc:  # noqa: BLE001
        bad += 1
        print("FAIL", url, type(exc).__name__, exc)
sys.exit(1 if bad else 0)
