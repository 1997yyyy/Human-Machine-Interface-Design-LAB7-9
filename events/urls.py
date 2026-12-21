from django.contrib.auth.views import LogoutView
from django.urls import include, path

from . import feeds, views

app_name = "events"

urlpatterns = [
    path("", views.event_list, name="event_list"),
    path("search/", views.event_search, name="event_search"),
    path("events/<str:slug>/", views.event_detail, name="event_detail"),
    path("events/<str:slug>/register/", views.register_for_event, name="register"),
    path("events/<uuid:event_id>/share/", views.event_share, name="event_share"),
    path("registrations/<uuid:registration_id>/cancel/", views.cancel_registration,
         name="cancel_registration"),
    path("my/", views.my_registrations, name="my_registrations"),

    # Аккаунт
    path("accounts/login/", views.CampusLoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/signup/", views.signup, name="signup"),

    # Ленты и карта сайта (глава 2 книги)
    path("rss/", feeds.LatestEventsFeed(), name="rss"),
    path("atom/", feeds.LatestEventsAtomFeed(), name="atom"),
]
