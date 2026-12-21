# -*- coding: utf-8 -*-
"""Представления Campus Events: афиша, карточка, поиск, отзывы, запись."""
import hashlib

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.core.mail import send_mail
from django.core.signing import dumps as sign_dumps
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Count, F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ReviewForm, ShareEventForm, StudentSignupForm
from .models import (
    Category,
    Event,
    EventStatus,
    Profile,
    Registration,
    RegistrationStatus,
    Review,
    ReviewStatus,
    Session,
    Ticket,
)

PAGE_SIZE = 6


def _published():
    return Event.objects.filter(status=EventStatus.PUBLISHED).select_related(
        "club", "category", "owner"
    )


# ---------------------------------------------------------------- глава 1
def event_list(request):
    """Афиша: опубликованные мероприятия, по 6 на странице."""
    events = _published()
    code = request.GET.get("category", "").strip()
    current = Category.objects.filter(code=code).first() if code else None
    if current:
        events = events.filter(category=current)
    tag = request.GET.get("tag", "").strip()
    if tag:
        events = events.filter(tags__slug=tag)
    events = events.order_by("-published_at")
    paginator = Paginator(events, PAGE_SIZE)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "events/event_list.html",
        {
            "page": page,
            "categories": Category.objects.annotate(
                n=Count("events", filter=Q(events__status=EventStatus.PUBLISHED))
            ),
            "current_category": current,
            "current_tag": tag,
        },
    )


def event_detail(request, slug):
    """Карточка мероприятия + отзывы + форма отзыва + похожие события."""
    event = get_object_or_404(_published(), slug=slug)
    sessions = event.sessions.order_by("starts_at")
    reviews = event.reviews.filter(status=ReviewStatus.PUBLISHED).select_related("user")

    if request.method == "POST":
        if not request.user.is_authenticated:
            messages.info(request, "Чтобы оставить отзыв, войдите в систему.")
            return redirect(f"{reverse("events:login")}?next={request.path}")
        form = ReviewForm(request.POST)
        if form.is_valid():
            review, created = Review.objects.update_or_create(
                event=event,
                user=request.user,
                defaults={"rating": form.cleaned_data["rating"],
                          "text": form.cleaned_data["text"],
                          "status": ReviewStatus.PENDING},
            )
            messages.success(
                request,
                "Спасибо! Отзыв отправлен на модерацию и появится после проверки.",
            )
            return redirect(event.get_absolute_url())
    else:
        form = ReviewForm()

    my_registration = None
    if request.user.is_authenticated:
        my_registration = (
            Registration.objects.filter(
                user=request.user, session__event=event, status=RegistrationStatus.BOOKED
            )
            .select_related("session")
            .order_by("session__starts_at")
            .first()
        )

    return render(
        request,
        "events/event_detail.html",
        {
            "event": event,
            "next_session": event.next_session,
            "sessions": sessions,
            "reviews": reviews,
            "review_form": form,
            "my_registration": my_registration,
        },
    )


# ---------------------------------------------------------------- глава 2
def _search_events(query):
    """Поиск по названию, описанию и клубу.

    PostgreSQL умеет регистронезависимый поиск по кириллице (ILIKE), а SQLite
    сравнивает LIKE только для ASCII, поэтому там используется точный
    подстрочный поиск в Python по той же выборке.
    """
    qs = _published().order_by("-published_at")
    if connection.vendor == "postgresql":
        return (
            qs.filter(
                Q(title__icontains=query)
                | Q(description__icontains=query)
                | Q(club__name__icontains=query)
            )
            .distinct()
        )
    needle = query.lower()
    return [
        e
        for e in qs
        if needle in f"{e.title} {e.description or ''} {e.club.name}".lower()
    ]


def event_search(request):
    """Поиск по названию, описанию и клубу."""
    query = request.GET.get("q", "").strip()
    results = _search_events(query) if query else []
    paginator = Paginator(results, PAGE_SIZE)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "events/event_search.html",
        {"page": page, "query": query},
    )


def event_share(request, event_id):
    """Отправка ссылки на мероприятие другу (как в блоге из главы 2)."""
    event = get_object_or_404(_published(), pk=event_id)
    sent = False
    if request.method == "POST":
        form = ShareEventForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            link = request.build_absolute_uri(event.get_absolute_url())
            subject = f"{cd['name']} рекомендует мероприятие «{event.title}»"
            body = (
                f"Привет!\n\n{cd['name']} советует посмотреть «{event.title}» "
                f"в Campus Events.\n{link}\n\n{cd['comments']}\n"
            )
            send_mail(subject, body, None, [cd["email"]], fail_silently=False)
            sent = True
            messages.success(request, f"Письмо отправлено на {cd['email']}.")
    else:
        form = ShareEventForm()
    return render(
        request,
        "events/event_share.html",
        {"event": event, "form": form, "sent": sent},
    )


# ---------------------------------------------------------------- запись
@login_required
@require_POST
def register_for_event(request, slug):
    """Запись на ближайший поток: место или лист ожидания."""
    event = get_object_or_404(_published(), slug=slug)
    now = timezone.now()
    session = (
        event.sessions.filter(starts_at__gte=now).order_by("starts_at").first()
    )
    if session is None:
        messages.error(request, "На это мероприятие пока нет открытых потоков.")
        return redirect(event.get_absolute_url())

    with transaction.atomic():
        active = Registration.objects.filter(
            session=session, user=request.user
        ).exclude(status=RegistrationStatus.CANCELLED)
        if active.exists():
            messages.info(request, "Вы уже записаны на ближайший поток.")
            return redirect(event.get_absolute_url())

        session = Session.objects.select_for_update().get(pk=session.pk)
        if session.taken < session.capacity:
            reg = Registration.objects.create(
                session=session, user=request.user,
                status=RegistrationStatus.BOOKED, source="Веб",
            )
            token = sign_dumps({"rid": str(reg.id)}, salt="campus-ticket")
            Ticket.objects.create(
                registration=reg,
                qr_payload=token[:300],
                qr_signature=hashlib.sha256(token.encode()).hexdigest(),
            )
            session.taken = F("taken") + 1
            session.save(update_fields=["taken"])
            messages.success(
                request,
                f"Вы записаны! Билет с QR-кодом — в разделе «Мои записи».",
            )
        else:
            position = (
                Registration.objects.filter(
                    session=session, status=RegistrationStatus.WAITLIST
                ).count()
                + 1
            )
            Registration.objects.create(
                session=session, user=request.user,
                status=RegistrationStatus.WAITLIST,
                waitlist_position=position, source="Веб",
            )
            messages.warning(
                request,
                f"Свободных мест нет. Вы в листе ожидания, позиция {position}.",
            )
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def cancel_registration(request, registration_id):
    reg = get_object_or_404(
        Registration, pk=registration_id, user=request.user,
        status=RegistrationStatus.BOOKED,
    )
    with transaction.atomic():
        reg.status = RegistrationStatus.CANCELLED
        reg.cancelled_at = timezone.now()
        reg.save(update_fields=["status", "cancelled_at"])
        Session.objects.filter(pk=reg.session_id, taken__gt=0).update(
            taken=F("taken") - 1
        )
    messages.success(request, "Запись отменена, место освобождено.")
    return redirect("events:my_registrations")


@login_required
def my_registrations(request):
    regs = (
        Registration.objects.filter(user=request.user)
        .select_related("session", "session__event", "ticket")
        .order_by("-created_at")
    )
    return render(request, "events/my_registrations.html", {"registrations": regs})


# ---------------------------------------------------------------- аккаунт
def signup(request):
    if request.method == "POST":
        form = StudentSignupForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            user = User.objects.create_user(
                username=data["username"], email=data["email"],
                password=data["password"], first_name=data["first_name"],
            )
            Profile.objects.create(user=user, role="Студент")
            login(request, user)
            messages.success(request, "Добро пожаловать в Campus Events!")
            return redirect("events:event_list")
    else:
        form = StudentSignupForm()
    return render(request, "registration/signup.html", {"form": form})


class CampusLoginView(LoginView):
    template_name = "registration/login.html"
