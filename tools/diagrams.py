# -*- coding: utf-8 -*-
"""Генерация диаграмм PlantUML через публичный сервер plantuml.com.

Исходники сохраняются в assets/diagrams/src/*.puml, PNG — в assets/diagrams.
Если сервер недоступен, PNG-файлы остаются от предыдущего прогона.
"""
import base64
import sys
import time
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "diagrams" / "src"
OUT = ROOT / "assets" / "diagrams"

HEAD = """@startuml
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 12
skinparam ArrowColor #1B3A57
skinparam ActorBorderColor #1B3A57
skinparam ClassBorderColor #1B3A57
skinparam ClassBackgroundColor #F4F7FA
"""

DIAGRAMS = {
    "activity": HEAD + """
title Запись на мероприятие (активность)
start
:Открыть афишу;
:Выбрать мероприятие;
:Открыть карточку;
if (Есть свободные места?) then (да)
  if (Пользователь авторизован?) then (да)
    :Нажать «Записаться»;
    :Создать Registration (статус «Записан»);
    :Выпустить Ticket с QR-кодом;
    :taken = taken + 1;
    :Показать билет в «Моих записях»;
  else (нет)
    :Перейти на страницу входа;
    :Войти или зарегистрироваться;
  endif
else (нет)
  :Показать «Мест нет»;
  :Предложить лист ожидания;
  :Создать Registration («В листе ожидания», позиция N);
endif
stop
@enduml
""",
    "classes": HEAD + """
title Классы предметной области (реализовано в Django)
hide empty members

class Category <<справочник>> {
  code : CharField PK
  name : CharField
  sort_order : SmallInteger
}

class Club {
  id : UUID PK
  name : CharField (unique)
  description : TextField
  is_active : Boolean
}

class Event {
  id : UUID PK
  title : CharField
  slug : SlugField (unique)
  description : TextField
  status : EventStatus
  publish_mode : PublishMode
  capacity : PositiveInteger
  owner : FK(User)
  published_at : DateTime
  tags : M2M(Tag)
  + get_absolute_url()
  + publish()
  + cancel(reason)
  + next_session
  + rating_avg
}

class Session {
  id : UUID PK
  starts_at : DateTime
  ends_at : DateTime
  building : CharField
  room : CharField
  capacity : PositiveInteger
  taken : PositiveInteger
  + seats_left
  + is_full
}

class Registration {
  id : UUID PK
  status : RegistrationStatus
  waitlist_position : Integer
  source : RegSource
  created_at : DateTime
  cancelled_at : DateTime
}

class Ticket {
  id : UUID PK
  qr_payload : CharField (unique)
  qr_signature : CharField
  status : TicketStatus
  issued_at : DateTime
}

class Review {
  id : UUID PK
  rating : 1..5
  text : TextField
  status : ReviewStatus
  created_at : DateTime
}

class User <<auth_user>> {
  username : CharField
  first_name : CharField
  email : EmailField
}

Club "1" -- "*" Event : проводит >
Category "1" -- "*" Event : классифицирует >
User "1" -- "*" Event : владелец >
Event "1" -- "*" Session : имеет >
Session "1" -- "*" Registration : собирает >
User "1" -- "*" Registration : записывается >
Registration "1" -- "0..1" Ticket : выдаёт >
Event "1" -- "*" Review : получает >
User "1" -- "*" Review : пишет >
@enduml
""",
    "objects": HEAD + """
title Диаграмма объектов: пример записи
object "вечер : Event" as ev {
  title = "Вечер настольных игр"
  status = "Опубликовано"
  capacity = 40
  published_at = 18.12.2026
}
object "настолки : Category" as cat {
  code = "kultura"
  name = "Культура"
}
object "fg : Club" as club {
  name = "Настольные игры"
}
object "s1 : Session" as s1 {
  starts_at = 25.12.2026 15:20
  building = "Главный корпус"
  room = "ауд. 3"
  capacity = 40
  taken = 18
}
object "alexey : User" as u {
  username = "student1"
  first_name = "Алексей"
}
object "r1 : Registration" as r {
  status = "Записан"
  source = "Веб"
}
object "t1 : Ticket" as t {
  status = "Действителен"
  qr_payload = "eyJyaWQiOiAiLi4uIn0"
}
cat -- ev
club -- ev
ev -- s1
s1 -- r
u -- r
r -- t
@enduml
""",
    "components": HEAD + """
title Компоненты веб-приложения Campus Events

package "Django-проект config" {
  component [settings.py] as settings
  component [urls.py] as urls
}

package "Приложение events" {
  component [models.py\\nORM-модели] as models
  component [views.py\\nпредставления] as views
  component [admin.py] as admin
  component [forms.py] as forms
  component [sitemaps.py / feeds.py] as feeds
  component [templatetags\\nсвои теги и фильтры] as tags
}

package "Шаблоны и статика" {
  component [templates/*.html] as tpl
  component [static/css/style.css] as css
}

database "PostgreSQL" as db
queue "SMTP-сервер" as smtp
component "Браузер" as browser

browser --> urls : HTTP
urls --> views
views --> models
views --> forms
views --> tpl
views --> tags
admin --> models
feeds --> models
tpl --> css
models --> db : SQL
views --> smtp : send_mail()
@enduml
""",
    "deployment": HEAD + """
title Развёртывание: Docker Compose
node "Рабочая станция / сервер" as host {
  node "Клиент" as client {
    component "Браузер" as browser
  }
  node "Docker-хост" as docker {
    node "Контейнер web (python:3.12-slim)" as web {
      component "gunicorn" as gunicorn
      component "Django (config.wsgi)" as django
      component "WhiteNoise\\nстатика" as white
    }
    node "Контейнер db (postgres:16-alpine)" as dbc {
      database "PostgreSQL\\nvolume pgdata" as pg
    }
  }
}
node "SMTP-сервер" as smtp

browser --> gunicorn : http://localhost:8000
gunicorn --> django
django --> pg : psycopg, 5432
django --> white
django --> smtp : 25/587
@enduml
""",
    "erdfull": HEAD + """
title ERD (логическая модель, ЛР4)
@enduml
""",
}

CUSTOM = {"erdfull"}


_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"


def _enc6b(b: int) -> str:
    return _ALPHABET[b]


def encode(puml: str) -> str:
    """Deflate + base64 с алфавитом PlantUML (0-9 A-Z a-z - _)."""
    data = zlib.compress(puml.encode("utf-8"), 9)[2:-4]
    res = []
    for i in range(0, len(data), 3):
        b1 = data[i]
        b2 = data[i + 1] if i + 1 < len(data) else 0
        b3 = data[i + 2] if i + 2 < len(data) else 0
        res.append(_enc6b(b1 >> 2))
        res.append(_enc6b(((b1 & 0x3) << 4) | (b2 >> 4)))
        res.append(_enc6b(((b2 & 0xF) << 2) | (b3 >> 6)))
        res.append(_enc6b(b3 & 0x3F))
    return "".join(res)


def main():
    SRC.mkdir(parents=True, exist_ok=True)
    ok = 0
    for name, puml in DIAGRAMS.items():
        if name in CUSTOM:
            continue
        path = SRC / f"{name}.puml"
        path.write_text(puml, encoding="utf-8")
        url = "https://www.plantuml.com/plantuml/png/" + encode(puml)
        target = OUT / f"{name}.png"
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=40) as r:
                    data = r.read()
                if not data.startswith(b"\x89PNG"):
                    raise RuntimeError(data[:120])
                target.write_bytes(data)
                print(name, "ok", len(data))
                ok += 1
                break
            except Exception as exc:  # noqa: BLE001
                print(name, "попытка", attempt + 1, "ошибка:", exc)
                time.sleep(3)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
