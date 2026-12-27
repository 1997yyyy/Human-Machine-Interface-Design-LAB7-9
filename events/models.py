# -*- coding: utf-8 -*-
"""
Модель предметной области «Campus Events».

Схема повторяет физическую модель из ЛР4 (db/schema.sql): те же имена таблиц
и смысл перечислений. Пользователь хранится в стандартной таблице Django
(auth_user), а кампусные атрибуты (роль, факультет, группа) — в профиле
app_user_profile.
"""
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from taggit.managers import TaggableManager
from taggit.models import GenericUUIDTaggedItemBase, TaggedItemBase


# --------------------------------------------------------------------------
# Перечисления (значения совпадают с enum-типами физической модели ЛР4)
# --------------------------------------------------------------------------
class UserRole(models.TextChoices):
    GUEST = "Гость", "Гость"
    STUDENT = "Студент", "Студент"
    ORGANIZER = "Организатор", "Организатор"
    ADMIN = "Администратор", "Администратор"


class ClubPosition(models.TextChoices):
    LEADER = "Руководитель", "Руководитель"
    DEPUTY = "Заместитель", "Заместитель"
    MEMBER = "Член", "Член"


class EventStatus(models.TextChoices):
    DRAFT = "Черновик", "Черновик"
    MODERATION = "На модерации", "На модерации"
    PUBLISHED = "Опубликовано", "Опубликовано"
    REJECTED = "Отклонено", "Отклонено"
    CANCELLED = "Отменено", "Отменено"
    FINISHED = "Завершено", "Завершено"


class PublishMode(models.TextChoices):
    FREE = "Свободный", "Свободный"
    APPROVAL = "С утверждением", "С утверждением"


class RegistrationStatus(models.TextChoices):
    BOOKED = "Записан", "Записан"
    WAITLIST = "В листе ожидания", "В листе ожидания"
    CANCELLED = "Отменено", "Отменено"
    ATTENDED = "Посетил", "Посетил"
    NO_SHOW = "Неявка", "Неявка"


class RegSource(models.TextChoices):
    APP = "Приложение", "Приложение"
    WEB = "Веб", "Веб"
    ONSITE = "Регистрация на месте", "Регистрация на месте"


class TicketStatus(models.TextChoices):
    VALID = "Действителен", "Действителен"
    USED = "Использован", "Использован"
    REVOKED = "Отозван", "Отозван"


class OfferStatus(models.TextChoices):
    ISSUED = "Выдано", "Выдано"
    ACCEPTED = "Принято", "Принято"
    EXPIRED = "Истекло", "Истекло"


class RequestStatus(models.TextChoices):
    PENDING = "На рассмотрении", "На рассмотрении"
    APPROVED = "Утверждено", "Утверждено"
    RETURNED = "Возвращено", "Возвращено"


class DecisionType(models.TextChoices):
    APPROVE = "Утвердить", "Утвердить"
    RETURN = "Вернуть", "Вернуть"


class ReviewStatus(models.TextChoices):
    PENDING = "На проверке", "На проверке"
    PUBLISHED = "Опубликовано", "Опубликовано"
    REJECTED = "Отклонено", "Отклонено"


class NotificationType(models.TextChoices):
    REMINDER = "Напоминание", "Напоминание"
    TICKET = "Билет", "Билет"
    CANCELLATION = "Отмена", "Отмена"
    CHANGE = "Изменение", "Изменение"


class Channel(models.TextChoices):
    EMAIL = "Email", "Email"
    PUSH = "Push", "Push"
    BOTH = "Оба", "Оба"


# --------------------------------------------------------------------------
# Справочники и пользователи
# --------------------------------------------------------------------------
class Category(models.Model):
    """Категория мероприятия (Наука, Спорт, Культура, ...)."""

    code = models.CharField(max_length=32, primary_key=True)
    name = models.CharField(max_length=80)
    sort_order = models.SmallIntegerField(default=0)

    class Meta:
        db_table = "category"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Club(models.Model):
    """Студенческий клуб или сообщество, проводящее мероприятия."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    logo_url = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "club"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Profile(models.Model):
    """Кампусные атрибуты пользователя (расширение auth_user)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    cas_login = models.CharField(max_length=64, blank=True)
    faculty = models.CharField(max_length=120, blank=True)
    study_group = models.CharField(max_length=40, blank=True)
    role = models.CharField(
        max_length=20, choices=UserRole.choices, default=UserRole.STUDENT
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "app_user_profile"

    def __str__(self):
        return f"{self.user} ({self.role})"


class Membership(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="memberships")
    position = models.CharField(
        max_length=32, choices=ClubPosition.choices, default=ClubPosition.MEMBER
    )
    from_date = models.DateField(default=timezone.localdate)
    to_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "membership"
        constraints = [
            models.UniqueConstraint(fields=["user", "club"], name="ux_membership_user_club"),
            models.CheckConstraint(
                condition=Q(to_date__isnull=True) | Q(to_date__gte=F("from_date")),
                name="membership_period_chk",
            ),
        ]


# --------------------------------------------------------------------------
# Мероприятие, сессии (потоки) и запись
# --------------------------------------------------------------------------
class UUIDTaggedItem(GenericUUIDTaggedItemBase, TaggedItemBase):
    """Промежуточная таблица тегов: Event использует UUID-первичный ключ."""

    class Meta:
        verbose_name = "Тег мероприятия"
        verbose_name_plural = "Теги мероприятий"


class Event(models.Model):
    """Публикуемое мероприятие клуба — центральная сущность афиши."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    club = models.ForeignKey(Club, on_delete=models.PROTECT, related_name="events")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="events")
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True, allow_unicode=True)
    description = models.TextField(blank=True)
    poster_url = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20, choices=EventStatus.choices, default=EventStatus.DRAFT
    )
    publish_mode = models.CharField(
        max_length=20, choices=PublishMode.choices, default=PublishMode.FREE
    )
    capacity = models.PositiveIntegerField(null=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_events"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=300, blank=True)

    tags = TaggableManager(through=UUIDTaggedItem, blank=True)

    class Meta:
        db_table = "event"
        ordering = ["-published_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(cancelled_at__isnull=True) | Q(status=EventStatus.CANCELLED),
                name="event_cancel_chk",
            ),
            models.CheckConstraint(
                condition=Q(capacity__isnull=True) | Q(capacity__gt=0),
                name="event_capacity_chk",
            ),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title, allow_unicode=True)[:200] or "event"
            slug, n = base, 2
            while Event.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("events:event_detail", args=[self.slug])

    # --- бизнес-правила -------------------------------------------------
    @property
    def is_published(self):
        return self.status == EventStatus.PUBLISHED

    def publish(self):
        """Публикация: фиксирует момент выхода на афишу."""
        self.status = EventStatus.PUBLISHED
        if self.published_at is None:
            self.published_at = timezone.now()
        self.save(update_fields=["status", "published_at"])

    def cancel(self, reason=""):
        self.status = EventStatus.CANCELLED
        self.cancelled_at = timezone.now()
        self.cancel_reason = reason
        self.save(update_fields=["status", "cancelled_at", "cancel_reason"])

    @property
    def next_session(self):
        """Ближайший будущий поток (или последний, если все прошли)."""
        now = timezone.now()
        qs = self.sessions.all()
        return qs.filter(starts_at__gte=now).order_by("starts_at").first() or qs.order_by("-starts_at").first()

    @property
    def last_session_end(self):
        """Момент окончания самого позднего потока (None, если потоков нет)."""
        return self.sessions.aggregate(end=models.Max("ends_at"))["end"]

    @property
    def is_expired(self):
        """Мероприятие просрочено, если все его потоки уже закончились."""
        end = self.last_session_end
        return end is not None and end < timezone.now()

    @property
    def rating_avg(self):
        published = [r.rating for r in self.reviews.all() if r.status == ReviewStatus.PUBLISHED]
        return round(sum(published) / len(published), 1) if published else None


class Session(models.Model):
    """Конкретный поток мероприятия: время, место, число мест."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="sessions")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    building = models.CharField(max_length=120)
    room = models.CharField(max_length=60, blank=True)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    taken = models.PositiveIntegerField(default=0)
    qr_key_version = models.SmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "session"
        ordering = ["starts_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")), name="session_interval_chk"
            ),
            models.CheckConstraint(
                condition=Q(taken__gte=0) & Q(taken__lte=F("capacity")),
                name="session_seats_chk",
            ),
        ]

    def __str__(self):
        return f"{self.event.title} — {timezone.localtime(self.starts_at):%d.%m.%Y %H:%M}"

    @property
    def seats_left(self):
        return max(0, self.capacity - self.taken)

    @property
    def is_full(self):
        return self.seats_left == 0


class Registration(models.Model):
    """Запись пользователя на поток мероприятия."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="registrations")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="registrations"
    )
    status = models.CharField(
        max_length=24, choices=RegistrationStatus.choices, default=RegistrationStatus.BOOKED
    )
    waitlist_position = models.PositiveIntegerField(null=True, blank=True)
    source = models.CharField(max_length=24, choices=RegSource.choices, default=RegSource.WEB)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    attended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "registration"
        constraints = [
            models.UniqueConstraint(
                fields=["session", "user"],
                condition=~Q(status=RegistrationStatus.CANCELLED),
                name="ux_registration_session_user",
            ),
            models.CheckConstraint(
                condition=Q(status__in=[RegistrationStatus.BOOKED, RegistrationStatus.ATTENDED, RegistrationStatus.NO_SHOW])
                | Q(status=RegistrationStatus.WAITLIST) & Q(waitlist_position__isnull=False)
                | Q(status=RegistrationStatus.CANCELLED) & Q(cancelled_at__isnull=False),
                name="reg_status_chk",
            ),
        ]

    def __str__(self):
        return f"{self.user} → {self.session}"


class Ticket(models.Model):
    """Электронный билет с QR-кодом, привязанный к записи."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.OneToOneField(
        Registration, on_delete=models.CASCADE, related_name="ticket"
    )
    qr_payload = models.CharField(max_length=300, unique=True)
    qr_signature = models.CharField(max_length=200)
    status = models.CharField(
        max_length=16, choices=TicketStatus.choices, default=TicketStatus.VALID
    )
    issued_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "ticket"


class SeatOffer(models.Model):
    """Предложение места из листа ожидания с ограниченным сроком."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="offers")
    registration = models.ForeignKey(Registration, on_delete=models.CASCADE, related_name="offers")
    issued_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=OfferStatus.choices, default=OfferStatus.ISSUED)

    class Meta:
        db_table = "seat_offer"
        constraints = [
            models.UniqueConstraint(
                fields=["registration"], condition=Q(status=OfferStatus.ISSUED),
                name="ux_seat_offer_registration_issued",
            ),
            models.CheckConstraint(
                condition=Q(expires_at__gt=F("issued_at")), name="offer_interval_chk"
            ),
        ]


# --------------------------------------------------------------------------
# Модерация публикаций
# --------------------------------------------------------------------------
class EventVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    snapshot = models.JSONField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="event_versions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_version"
        constraints = [
            models.UniqueConstraint(fields=["event", "number"], name="ux_event_version_number"),
            models.CheckConstraint(condition=Q(number__gte=1), name="event_version_number_chk"),
        ]


class ModerationRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="moderation_requests")
    version = models.ForeignKey(EventVersion, on_delete=models.PROTECT, related_name="moderation_requests")
    submitted_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField()
    status = models.CharField(max_length=24, choices=RequestStatus.choices, default=RequestStatus.PENDING)

    class Meta:
        db_table = "moderation_request"
        constraints = [
            models.UniqueConstraint(
                fields=["event"], condition=Q(status=RequestStatus.PENDING),
                name="ux_moderation_pending_event",
            ),
            models.CheckConstraint(condition=Q(due_at__gt=F("submitted_at")), name="request_due_chk"),
        ]


class Decision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.OneToOneField(ModerationRequest, on_delete=models.CASCADE, related_name="decision")
    type = models.CharField(max_length=16, choices=DecisionType.choices)
    comment = models.TextField(blank=True)
    admin = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="decisions")
    decided_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "decision"


# --------------------------------------------------------------------------
# Отзывы и уведомления
# --------------------------------------------------------------------------
class Review(models.Model):
    """Отзыв студента о прошедшем мероприятии (проходит модерацию)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "review"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["event", "user"], name="ux_review_event_user"),
        ]

    def __str__(self):
        return f"{self.user} — {self.rating}/5"


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    registration = models.ForeignKey(Registration, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=16, choices=NotificationType.choices)
    channel = models.CharField(max_length=8, choices=Channel.choices, default=Channel.EMAIL)
    payload = models.JSONField(null=True, blank=True)
    scheduled_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notification"
