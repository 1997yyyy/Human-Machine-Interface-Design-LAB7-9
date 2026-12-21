# -*- coding: utf-8 -*-
"""
Демонстрационные данные для Campus Events.

Запуск:  python manage.py seed_demo
Идемпотентно: повторный запуск не создаёт дублей.
"""
import hashlib
from datetime import datetime, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.core.signing import dumps as sign_dumps
from django.db import transaction
from django.utils import timezone

from events.models import (
    Category,
    Club,
    Event,
    Profile,
    Registration,
    RegistrationStatus,
    Review,
    ReviewStatus,
    Session,
    Ticket,
)

CATEGORIES = [
    ("nauka", "Наука", 1),
    ("it", "IT и технологии", 2),
    ("sport", "Спорт", 3),
    ("kultura", "Культура", 4),
    ("karera", "Карьера", 5),
]

CLUBS = [
    ("Клуб робототехники", "Собираем и учим роботов, участвуем в соревнованиях."),
    ("IT-сообщество ФПМИ", "Хакатоны, митапы и проектные недели."),
    ("Театральная студия «Маска»", "Спектакли, читки и театральные мастер-классы."),
    ("Туристический клуб «Горизонт»", "Походы, ориентирование и походная кухня."),
    ("Карьерный центр", "Встречи с работодателями и разбор резюме."),
    ("Клуб настольных игр", "Вечера настолок, турниры и отдельный стол для новичков."),
]

EVENTS = [
    dict(title="Вечер настольных игр", cat="kultura", club=5, days=4, cap=40, tags=["настолки", "клуб"],
         desc="Приходите одни или с друзьями: в коллекции более пятидесяти настольных игр, ведущие объяснят правила. "
              "Новичкам — отдельный стол с простыми играми."),
    dict(title="Хакатон CampusTech-2026", cat="it", club=1, days=9, cap=60, tags=["хакатон", "it", "код"],
         desc="36 часов работы над прототипом сервиса для студентов. Команды 3–5 человек, менторы — "
              "инженеры из резидентов ПВТ. Победителей ждут призы и стажировки."),
    dict(title="Мастер-класс по робототехнике", cat="nauka", club=0, days=6, cap=24, tags=["роботы", "ардуино"],
         desc="Собираем манипулятор на Arduino: механика, сервоприводы и первая программа. "
              "Всё оборудование предоставляется, приходите с ноутбуком."),
    dict(title="Встреча с инженерами EPAM", cat="karera", club=4, days=3, cap=80, tags=["карьера", "it"],
         desc="Расскажем, как проходит отбор на стажировку, что спрашивают на интервью и какой стек "
              "используется в реальных проектах. Можно принести резюме на разбор."),
    dict(title="Театральная читка: «Ревизор»", cat="kultura", club=2, days=8, cap=35, tags=["театр", "книги"],
         desc="Читаем Гоголя по ролям: распределим текст на месте, репетировать ничего не нужно. "
              "После — полчаса обсуждения о том, что связывает классику и современную жизнь студентов."),
    dict(title="Весенний поход вдоль Свислочи", cat="sport", club=3, days=12, cap=30, tags=["поход", "спорт"],
         desc="16 километров лесом и берегом реки, привал с чаем. Нужны удобная обувь и вода. "
              "Транспорт до старта организован."),
    dict(title="Соревнование по робофутболу", cat="nauka", club=0, days=20, cap=40, tags=["роботы", "спорт"],
         desc="Команды ставят двух роботов на поле 1×1 метр и играют матчи по 5 минут. "
              "Зрителям — свободный вход, участникам нужна заявка."),
    dict(title="Кино-клуб: современное белорусское кино", cat="kultura", club=2, days=5, cap=50, tags=["кино", "клуб"],
         desc="Смотрим короткометражки молодых режиссёров и обсуждаем с авторами. Вход свободный по регистрации."),
    dict(title="Проектная неделя: идея → прототип", cat="it", club=1, days=15, cap=45, tags=["it", "проект"],
         desc="За пять вечеров собираем прототип сервиса и показываем его на демо-стенде. "
              "Участвовать можно без опыта — поможем с командами и инструментами."),
]

REVIEWS = [
    ("Вечер настольных игр", 5, "Отличный вечер: ведущие помогли выбрать игру под компанию."),
    ("Вечер настольных игр", 4, "Много игр, но в первые полчаса было тесно."),
    ("Мастер-класс по робототехнике", 5, "Наконец-то спаял свой манипулятор, всё объяснили по шагам."),
    ("Мастер-класс по робототехнике", 4, "Хотелось бы больше времени на самостоятельную сборку."),
    ("Встреча с инженерами EPAM", 4, "Полезно, особенно разбор резюме."),
]


class Command(BaseCommand):
    help = "Создаёт демонстрационную афишу, клубы, пользователей и записи"

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()

        cats = {}
        for code, name, order in CATEGORIES:
            cats[code], _ = Category.objects.get_or_create(
                code=code, defaults={"name": name, "sort_order": order}
            )
        clubs = [Club.objects.get_or_create(name=n, defaults={"description": d})[0]
                 for n, d in CLUBS]

        organizer, created = User.objects.get_or_create(
            username="club_lead",
            defaults={"first_name": "Мария", "last_name": "Ковалёва", "email": "lead@bsu.by"},
        )
        if created:
            organizer.set_password("campus2025")
            organizer.save()
        Profile.objects.get_or_create(user=organizer, defaults={"role": "Организатор",
                                                                 "faculty": "ФПМИ"})

        students = []
        names = ["Алексей", "Дарья", "Никита", "Полина", "Егор"]
        for i in range(1, 6):
            u, created = User.objects.get_or_create(
                username=f"student{i}",
                defaults={"first_name": names[i - 1],
                          "email": f"student{i}@bsu.by"},
            )
            if created:
                u.set_password("campus2025")
                u.save()
            Profile.objects.get_or_create(user=u, defaults={"role": "Студент",
                                                            "faculty": "ФПМИ",
                                                            "study_group": "13"})
            students.append(u)

        events = {}
        for data in EVENTS:
            slug = None
            ev, created = Event.objects.get_or_create(
                title=data["title"],
                defaults=dict(
                    club=clubs[data["club"]],
                    category=cats[data["cat"]],
                    description=data["desc"],
                    owner=organizer,
                    capacity=data["cap"],
                    status="Опубликовано",
                    published_at=now - timedelta(days=3),
                ),
            )
            if created:
                ev.tags.add(*data["tags"])
                day = timezone.localdate() + timedelta(days=data["days"])
                start = timezone.make_aware(
                    datetime(day.year, day.month, day.day, 18, 30), timezone.get_current_timezone()
                )
                Session.objects.create(
                    event=ev,
                    starts_at=start,
                    ends_at=start + timedelta(hours=2, minutes=30),
                    building="Главный корпус БГУ",
                    room="ауд. 3" if data["club"] != 3 else "сбор у входа",
                    capacity=data["cap"],
                    taken=0,
                )
                ev.refresh_from_db()
            events[ev.title] = ev

        # Черновик и отменённое — чтобы показать фильтрацию статусов в афише
        draft, _ = Event.objects.get_or_create(
            title="Черновик: открытый микрофон",
            defaults=dict(club=clubs[2], category=cats["kultura"], owner=organizer,
                          status="Черновик", description="Текст ещё редактируется."),
        )
        cancelled, _ = Event.objects.get_or_create(
            title="Отменено: турнир по волейболу",
            defaults=dict(club=clubs[3], category=cats["sport"], owner=organizer,
                          status="Отменено", description="Отменено из-за ремонта зала.",
                          cancelled_at=now),
        )

        # Записи и билеты на первые три мероприятия
        reg_total = 0
        for title, seats in (("Вечер настольных игр", 18),
                             ("Хакатон CampusTech-2026", 9),
                             ("Мастер-класс по робототехнике", 18)):
            ev = events[title]
            session = ev.sessions.first()
            for i, u in enumerate(students[:5]):
                if i >= seats:
                    break
                reg, created = Registration.objects.get_or_create(
                    session=session, user=u,
                    defaults={"status": RegistrationStatus.BOOKED, "source": "Веб"},
                )
                if created:
                    token = sign_dumps({"rid": str(reg.id)}, salt="campus-ticket")
                    Ticket.objects.create(
                        registration=reg,
                        qr_payload=token[:300],
                        qr_signature=hashlib.sha256(token.encode()).hexdigest(),
                    )
                    reg_total += 1
            session.taken = min(session.capacity, seats)
            session.save(update_fields=["taken"])

        for title, rating, text in REVIEWS:
            Review.objects.get_or_create(
                event=events[title], user=students[rating % 5],
                defaults={"rating": rating, "text": text,
                          "status": ReviewStatus.PUBLISHED},
            )

        self.stdout.write(self.style.SUCCESS(
            f"Готово: категорий {len(cats)}, клубов {len(clubs)}, "
            f"мероприятий {Event.objects.count()} (из них опубликовано "
            f"{Event.objects.filter(status='Опубликовано').count()}), "
            f"записей {Registration.objects.count()}, отзывов {Review.objects.count()}."
        ))
