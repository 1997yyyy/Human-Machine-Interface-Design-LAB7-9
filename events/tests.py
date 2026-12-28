# -*- coding: utf-8 -*-
"""Тесты ключевых сценариев Campus Events (главы 1-3 книги + запись)."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.test import Client, RequestFactory, TestCase
from django.views.defaults import bad_request, permission_denied, server_error
from django.urls import reverse
from django.utils import timezone

from .models import (
    Category,
    Club,
    Event,
    EventStatus,
    Registration,
    RegistrationStatus,
    Review,
    ReviewStatus,
    Session,
    Ticket,
)


class BaseData(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(code="nauka", name="Наука", sort_order=1)
        cls.other_cat = Category.objects.create(code="sport", name="Спорт", sort_order=2)
        cls.club = Club.objects.create(name="Клуб робототехники", description="Роботы")
        cls.organizer = User.objects.create_user("lead", password="campus2025")
        cls.student = User.objects.create_user("student", password="campus2025",
                                               first_name="Алексей")
        cls.event = Event.objects.create(
            club=cls.club, category=cls.category, title="Мастер-класс по робототехнике",
            description="Собираем манипулятор на Arduino", owner=cls.organizer,
            capacity=20,
        )
        cls.event.publish()
        cls.event.tags.add("роботы", "ардуино")
        cls.session = Session.objects.create(
            event=cls.event, starts_at=timezone.now() + timedelta(days=3),
            ends_at=timezone.now() + timedelta(days=3, hours=2),
            building="Главный корпус", room="ауд. 1", capacity=2,
        )
        cls.other = Event.objects.create(
            club=cls.club, category=cls.other_cat, title="Волейбольный турнир",
            description="Турнир между факультетами", owner=cls.organizer, capacity=30,
        )
        cls.other.publish()
        cls.draft = Event.objects.create(
            club=cls.club, category=cls.category, title="Черновик мероприятия",
            owner=cls.organizer, status=EventStatus.DRAFT,
        )

    def login(self, user=None):
        self.client.force_login(user or self.student)


class EventListTests(BaseData):
    def test_list_shows_only_published(self):
        resp = self.client.get(reverse("events:event_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Мастер-класс по робототехнике")
        self.assertNotContains(resp, "Черновик мероприятия")

    def test_filter_by_category(self):
        resp = self.client.get(reverse("events:event_list"), {"category": "sport"})
        self.assertContains(resp, "Волейбольный турнир")
        self.assertNotContains(resp, "Мастер-класс по робототехнике")

    def test_filter_by_tag(self):
        resp = self.client.get(reverse("events:event_list"), {"tag": "роботы"})
        self.assertContains(resp, "Мастер-класс по робототехнике")
        self.assertNotContains(resp, "Волейбольный турнир")

    def test_detail_draft_returns_404(self):
        resp = self.client.get(f"/events/{self.draft.slug}/")
        self.assertEqual(resp.status_code, 404)

    def test_detail_shows_session_and_tags(self):
        resp = self.client.get(self.event.get_absolute_url())
        self.assertContains(resp, "Главный корпус")
        self.assertContains(resp, "#роботы")

    def test_pagination(self):
        for i in range(8):
            e = Event.objects.create(
                club=self.club, category=self.category, title=f"Событие номер {i}",
                owner=self.organizer,
            )
            e.publish()
            Session.objects.create(
                event=e, starts_at=timezone.now() + timedelta(days=5),
                ends_at=timezone.now() + timedelta(days=5, hours=1),
                building="Главный корпус", capacity=10,
            )
        resp = self.client.get(reverse("events:event_list"))
        self.assertTrue(resp.context["page"].has_next())
        self.assertLessEqual(len(resp.context["page"].object_list), 6)


class SearchTests(BaseData):
    def test_search_by_title(self):
        resp = self.client.get(reverse("events:event_search"), {"q": "волейбол"})
        self.assertContains(resp, "Волейбольный турнир")
        self.assertNotContains(resp, "Мастер-класс")

    def test_search_by_club(self):
        resp = self.client.get(reverse("events:event_search"), {"q": "робототехники"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Найдено")

    def test_empty_query(self):
        resp = self.client.get(reverse("events:event_search"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Введите слово")


class ReviewTests(BaseData):
    def test_review_requires_login(self):
        resp = self.client.post(self.event.get_absolute_url(), {"rating": 5, "text": "Класс"})
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Review.objects.exists())

    def test_logged_user_creates_pending_review(self):
        self.login()
        resp = self.client.post(self.event.get_absolute_url(),
                                {"rating": 5, "text": "Отличный мастер-класс"})
        self.assertEqual(resp.status_code, 302)
        review = Review.objects.get(event=self.event, user=self.student)
        self.assertEqual(review.status, ReviewStatus.PENDING)

    def test_only_published_reviews_visible(self):
        Review.objects.create(event=self.event, user=self.student, rating=5,
                              text="Опубликованный отзыв", status=ReviewStatus.PUBLISHED)
        Review.objects.create(event=self.event, user=self.organizer, rating=1,
                              text="Скрытый отзыв", status=ReviewStatus.PENDING)
        resp = self.client.get(self.event.get_absolute_url())
        self.assertContains(resp, "Опубликованный отзыв")
        self.assertNotContains(resp, "Скрытый отзыв")


class RegistrationTests(BaseData):
    def test_booking_creates_ticket_and_increments_taken(self):
        self.login()
        resp = self.client.post(f"/events/{self.event.slug}/register/")
        self.assertEqual(resp.status_code, 302)
        reg = Registration.objects.get(session=self.session, user=self.student)
        self.assertEqual(reg.status, RegistrationStatus.BOOKED)
        self.assertTrue(Ticket.objects.filter(registration=reg).exists())
        self.session.refresh_from_db()
        self.assertEqual(self.session.taken, 1)

    def test_waitlist_when_full(self):
        self.session.taken = self.session.capacity
        self.session.save(update_fields=["taken"])
        self.login()
        self.client.post(f"/events/{self.event.slug}/register/")
        reg = Registration.objects.get(session=self.session, user=self.student)
        self.assertEqual(reg.status, RegistrationStatus.WAITLIST)
        self.assertEqual(reg.waitlist_position, 1)
        self.assertFalse(Ticket.objects.filter(registration=reg).exists())

    def test_double_booking_prevented(self):
        self.login()
        self.client.post(f"/events/{self.event.slug}/register/")
        self.client.post(f"/events/{self.event.slug}/register/")
        self.assertEqual(
            Registration.objects.filter(session=self.session, user=self.student).count(), 1
        )

    def test_cancel_frees_seat(self):
        self.login()
        self.client.post(f"/events/{self.event.slug}/register/")
        reg = Registration.objects.get(session=self.session, user=self.student)
        self.client.post(f"/registrations/{reg.id}/cancel/")
        reg.refresh_from_db()
        self.assertEqual(reg.status, RegistrationStatus.CANCELLED)
        self.session.refresh_from_db()
        self.assertEqual(self.session.taken, 0)

    def test_anonymous_cannot_register(self):
        resp = self.client.post(f"/events/{self.event.slug}/register/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp["Location"])


class FeedsAndSitemapTests(BaseData):
    def test_rss_contains_event(self):
        resp = self.client.get(reverse("events:rss"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Мастер-класс по робототехнике")

    def test_sitemap_contains_event_url(self):
        resp = self.client.get("/sitemap.xml")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "/events/")

    def test_similar_events_tag_based(self):
        twin = Event.objects.create(
            club=self.club, category=self.other_cat, title="Робофутбол",
            owner=self.organizer,
        )
        twin.publish()
        twin.tags.add("роботы", "спорт")
        resp = self.client.get(self.event.get_absolute_url())
        self.assertContains(resp, "Робофутбол")

    def test_plural_filter(self):
        from .templatetags.events import plural_ru

        self.assertEqual(plural_ru(1, "мероприятие,мероприятия,мероприятий"), "1 мероприятие")
        self.assertEqual(plural_ru(2, "мероприятие,мероприятия,мероприятий"), "2 мероприятия")
        self.assertEqual(plural_ru(5, "мероприятие,мероприятия,мероприятий"), "5 мероприятий")
        self.assertEqual(plural_ru(11, "мероприятие,мероприятия,мероприятий"), "11 мероприятий")


class ShareTests(BaseData):
    def test_share_sends_email(self):
        from django.core import mail

        resp = self.client.post(
            reverse("events:event_share", args=[self.event.id]),
            {"name": "Алексей", "email": "friend@bsu.by", "comments": "Сходим?"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Мастер-класс по робототехнике", mail.outbox[0].body)


class ExpiryAdminTests(BaseData):
    """Срок проведения: модель и наглядная отметка в админке."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin_user = User.objects.create_superuser(
            "root", "root@bsu.by", "campus2025"
        )
        cls.expired = Event.objects.create(
            club=cls.club, category=cls.category, title="Просроченный хакатон",
            owner=cls.organizer, capacity=10,
        )
        cls.expired.publish()
        end = timezone.now() - timedelta(days=1)
        Session.objects.create(
            event=cls.expired, starts_at=end - timedelta(hours=2), ends_at=end,
            building="Главный корпус", room="ауд. 2", capacity=10,
        )

    def test_is_expired_rules(self):
        self.assertTrue(self.expired.is_expired)
        self.assertFalse(self.event.is_expired)   # поток ещё впереди
        self.assertFalse(self.other.is_expired)   # потоков нет

    def test_admin_list_marks_expired(self):
        self.client.force_login(self.admin_user)
        resp = self.client.get(reverse("admin:events_event_changelist"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "ce-badge-expired")
        self.assertContains(resp, "ПРОСРОЧЕНО")
        self.assertContains(resp, "ce-badge-active")

    def test_admin_expiry_filter(self):
        self.client.force_login(self.admin_user)
        resp = self.client.get(
            reverse("admin:events_event_changelist"), {"expiry": "expired"}
        )
        self.assertEqual(resp.status_code, 200)
        result = list(resp.context["cl"].result_list)
        self.assertIn(self.expired, result)
        self.assertNotIn(self.event, result)

    def test_change_form_banner(self):
        self.client.force_login(self.admin_user)
        expired_page = self.client.get(
            reverse("admin:events_event_change", args=[self.expired.pk])
        )
        self.assertEqual(expired_page.status_code, 200)
        self.assertContains(expired_page, "ce-expired-banner")
        active_page = self.client.get(
            reverse("admin:events_event_change", args=[self.event.pk])
        )
        self.assertNotContains(active_page, "ce-expired-banner")



class ErrorPagesTests(BaseData):
    """Собственные страницы ошибок 400/403/404/500 и поведение HTTP-кодов."""

    def test_custom_404_page(self):
        resp = self.client.get("/events/нет-такого-мероприятия/")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "Страница не найдена", status_code=404)
        self.assertContains(resp, "error-code", status_code=404)

    def test_csrf_failure_page_403(self):
        client = Client(enforce_csrf_checks=True)
        resp = client.post(reverse("events:register", args=[self.event.slug]))
        self.assertEqual(resp.status_code, 403)
        self.assertContains(resp, "Форма устарела", status_code=403)

    def test_400_and_403_pages(self):
        rf = RequestFactory()
        r400 = bad_request(rf.get("/"), SuspiciousOperation("bad host"))
        self.assertEqual(r400.status_code, 400)
        self.assertContains(r400, "Неверный запрос", status_code=400)
        r403 = permission_denied(rf.get("/"), PermissionDenied("нет прав"))
        self.assertEqual(r403.status_code, 403)
        self.assertContains(r403, "Доступ запрещён", status_code=403)

    def test_500_page(self):
        resp = server_error(RequestFactory().get("/"))
        self.assertEqual(resp.status_code, 500)
        self.assertContains(resp, "Внутренняя ошибка сервера", status_code=500)

    def test_register_get_returns_405(self):
        self.login()
        resp = self.client.get(reverse("events:register", args=[self.event.slug]))
        self.assertEqual(resp.status_code, 405)
        self.assertEqual(resp["Allow"], "POST")


class SignupValidationTests(BaseData):
    """Занятый логин при регистрации — ошибка формы, а не 500."""

    def test_duplicate_username_returns_form_error(self):
        before = User.objects.count()
        resp = self.client.post(
            reverse("events:signup"),
            {"username": "student", "first_name": "Тест",
             "email": "test@bsu.by", "password": "campus2025"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Этот логин уже занят")
        self.assertEqual(User.objects.count(), before)
