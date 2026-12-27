from django.contrib import admin
from django.db.models import Max
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    Category,
    Club,
    Decision,
    Event,
    EventVersion,
    Membership,
    ModerationRequest,
    Notification,
    Profile,
    Registration,
    Review,
    SeatOffer,
    Session,
    Ticket,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "sort_order")
    search_fields = ("name", "code")


@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "faculty", "study_group")
    list_filter = ("role", "faculty")
    search_fields = ("user__username", "user__email")


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "club", "position", "from_date", "to_date")
    list_filter = ("position", "club")


class SessionInline(admin.TabularInline):
    model = Session
    extra = 1



class ExpiryFilter(admin.SimpleListFilter):
    """Фильтр по сроку проведения: просроченные / актуальные / без потоков."""

    title = "срок проведения"
    parameter_name = "expiry"

    def lookups(self, request, model_admin):
        return (
            ("expired", "Просрочено"),
            ("active", "Актуально"),
            ("no_session", "Без потоков"),
        )

    def queryset(self, request, queryset):
        now = timezone.now()
        qs = queryset.annotate(last_end_at=Max("sessions__ends_at"))
        value = self.value()
        if value == "expired":
            return qs.filter(last_end_at__lt=now)
        if value == "active":
            return qs.filter(last_end_at__gte=now)
        if value == "no_session":
            return qs.filter(last_end_at__isnull=True)
        return queryset


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "club", "category", "status", "expiry_badge",
                    "publish_mode", "published_at", "owner")
    list_filter = ("status", ExpiryFilter, "category", "club", "publish_mode")
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}
    date_hierarchy = "published_at"
    inlines = [SessionInline]
    actions = ["make_published", "make_cancelled"]

    class Media:
        css = {"all": ("events/css/admin.css",)}

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(last_end_at=Max("sessions__ends_at"))
        )

    @admin.display(description="Срок проведения", ordering="last_end_at")
    def expiry_badge(self, obj):
        """Статусная метка: просрочено (красным) или актуально."""
        end = getattr(obj, "last_end_at", None)
        if end is None:
            return format_html('<span class="ce-badge ce-badge-none">Нет потоков</span>')
        stamp = timezone.localtime(end).strftime("%d.%m.%Y %H:%M")
        if end < timezone.now():
            return format_html(
                '<span class="ce-badge ce-badge-expired" '
                'title="Последний поток завершился {}">⚠ ПРОСРОЧЕНО</span> '
                '<span class="ce-expired-date">{}</span>',
                stamp, stamp,
            )
        return format_html(
            '<span class="ce-badge ce-badge-active">Актуально</span> '
            '<span class="ce-active-date">до {}</span>',
            stamp,
        )

    @admin.action(description="Опубликовать выбранные мероприятия")
    def make_published(self, request, queryset):
        for event in queryset:
            event.publish()

    @admin.action(description="Отменить выбранные мероприятия")
    def make_cancelled(self, request, queryset):
        for event in queryset:
            event.cancel("Отменено администратором")


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("event", "starts_at", "ends_at", "building", "room",
                    "capacity", "taken")
    list_filter = ("building",)
    search_fields = ("event__title", "building", "room")


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ("session", "user", "status", "source", "created_at")
    list_filter = ("status", "source")
    search_fields = ("user__username", "session__event__title")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("registration", "status", "issued_at")
    list_filter = ("status",)
    search_fields = ("qr_payload",)


@admin.register(SeatOffer)
class SeatOfferAdmin(admin.ModelAdmin):
    list_display = ("session", "registration", "status", "expires_at")
    list_filter = ("status",)


@admin.register(EventVersion)
class EventVersionAdmin(admin.ModelAdmin):
    list_display = ("event", "number", "author", "created_at")
    list_filter = ("author",)


@admin.register(ModerationRequest)
class ModerationRequestAdmin(admin.ModelAdmin):
    list_display = ("event", "status", "submitted_at", "due_at")
    list_filter = ("status",)


@admin.register(Decision)
class DecisionAdmin(admin.ModelAdmin):
    list_display = ("request", "type", "admin", "decided_at")
    list_filter = ("type",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("event", "user", "rating", "status", "created_at")
    list_filter = ("status", "rating")
    search_fields = ("text",)
    actions = ["approve"]

    @admin.action(description="Опубликовать выбранные отзывы")
    def approve(self, request, queryset):
        queryset.update(status="Опубликовано")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "type", "channel", "scheduled_at", "sent_at")
    list_filter = ("type", "channel")
