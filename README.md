# Campus Events — афиша и запись на мероприятия БГУ

## Project Name

**Campus Events** — веб-приложение для публикации мероприятий студенческих клубов и записи
на них. Лабораторные работы № 7–9 по курсу «Проектирование человеко-машинных интерфейсов»,
группа 13, БГУ, ФПМИ.

## Description

Campus Events заменяет запись на мероприятия через чаты и Google-формы единой афишей: студент
видит свободные места, записывается в два действия и получает электронный билет с QR-кодом.
Организатор ведёт мероприятие и его потоки (дата, аудитория, число мест), а модератор публикует
отзывы и следит за статусами. Система поддерживает поиск по названию, описанию и клубу, фильтры
по категориям и тегам, «похожие» и «популярные» мероприятия, отзывы с оценкой 1–5, лист ожидания
при отсутствии мест, RSS/Atom-ленты и карту сайта. Приложение разворачивается в Docker вместе с
PostgreSQL, покрыто тестами и документировано в wiki и на GitHub Pages.

**Стек:** Python 3.12, Django 5.2 LTS, django-taggit, PostgreSQL 16 (в Docker) / SQLite (локально),
Gunicorn + WhiteNoise, Docker Compose.

![Афиша](docs/images/01-afisha.png)

## Installation

Требуется Python 3.11+ (проверено на 3.12). Для варианта с Docker — Docker Desktop.

```bash
git clone https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB7-9.git
cd Human-Machine-Interface-Design-LAB7-9

# 1. Виртуальное окружение и зависимости
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux, macOS
pip install -r requirements.txt

# 2. Настройки (необязательно: значения по умолчанию работают для SQLite)
copy .env.example .env           # Windows
# cp .env.example .env           # Linux, macOS

# 3. Миграции и демо-данные
python manage.py migrate
python manage.py seed_demo

# 4. Запуск
python manage.py runserver
```

Вариант с Docker (web + PostgreSQL поднимаются одной командой):

```bash
docker compose up -d --build
# приложение: http://localhost:8000
```

Тесты и проверка качества:

```bash
python manage.py check
python manage.py test events          # 26 тестов
python manage.py collectstatic --noinput
```

## Sub modules

| Модуль / репозиторий | Назначение |
|---|---|
| `events/` | веб-приложение Campus Events: модели, представления, шаблоны, тесты (этот репозиторий) |
| [Human-Machine-Interface-Design-LAB4](https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB4) | физическая модель БД (PostgreSQL), OpenAPI-спецификация и MCP-сервер — источник схемы для `db/schema.sql` |
| [Human-Machine-Interface-Design-LAB5](https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB5) | прототип интерфейса, дизайн-токены и style guide (палитра «Холодный сервис») |
| Мобильное приложение `campus-events-mobile` | клиент для студентов (React Native / Flutter) — планируется, ссылка будет добавлена |

## Usage

После `python manage.py runserver` откройте <http://127.0.0.1:8000>.

- **Афиша** — карточки опубликованных мероприятий, фильтры по категориям и тегам, пагинация.
- **Поиск** — `/search/?q=робот`: по названию, описанию и клубу.
- **Карточка мероприятия** — дата, место, свободные места, потоки, отзывы, похожие и популярные.
- **Запись** — кнопка «Записаться»; если мест нет, кнопка меняется на «Встать в лист ожидания».
- **Мои записи** — `/my/` (после входа): статус, билет с QR-кодом, отмена записи.
- **Отзыв** — оценка 1–5 и текст; появляется после модерации в админке.
- **Ленты** — `/rss/`, `/atom/`, `/sitemap.xml`.
- **Админка** — `/admin/`; демо-пользователи: `club_lead` / `campus2025` (организатор),
  `student1` / `campus2025` (студент). Администратор создаётся командой
  `python manage.py createsuperuser`.
- **Демо-данные** — `python manage.py seed_demo` (5 категорий, 6 клубов, 11 мероприятий,
  записи, билеты, отзывы; повторный запуск идемпотентен).

| Карточка мероприятия | Поиск |
|---|---|
| ![Карточка](docs/images/02-karta.png) | ![Поиск](docs/images/03-poisk.png) |

## Contributing

| Участник | Роль | Задачи |
|---|---|---|
| **Zeng Yaoxin** ([1997yyyy](https://github.com/1997yyyy)) | тимлид, backend-разработчик, документация | модели и миграции, представления, шаблоны и CSS, запись/лист ожидания, билеты, отзывы, RSS/sitemap, Docker, тесты, ТЗ и диаграммы, wiki, GitHub Pages, презентация, отчёт |

Правила работы с ветками — [`docs/branching.md`](docs/branching.md); план работ —
[`docs/work-plan.md`](docs/work-plan.md); техническое задание — [`docs/tz.md`](docs/tz.md).

## Документация проекта

- **Wiki:** главная, функциональные требования, диаграмма файлов, дополнительная спецификация,
  схема БД, API, презентация.
- **GitHub Pages:** <https://1997yyyy.github.io/Human-Machine-Interface-Design-LAB7-9/>
  (исходники сайта — в каталоге [`docs/`](docs/)).

## Структура репозитория

```
config/       настройки Django-проекта
events/       приложение: модели, views, admin, forms, feeds, sitemaps, templatetags, tests
db/           schema.sql — физическая модель PostgreSQL
docs/         ТЗ, план работ, правила веток, issues, сайт GitHub Pages
wiki/         исходники страниц wiki
assets/       диаграммы (PNG + PlantUML), скриншоты страниц
tools/        генераторы диаграмм, скриншотов, презентации и отчёта
presentation/ презентация проекта (HTML + PDF)
report/       отчёт по ЛР 7–9 (docx + pdf)
```

## Лицензия

Учебный проект, БГУ, ФПМИ, 2026.
