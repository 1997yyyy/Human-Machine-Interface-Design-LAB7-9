# Campus Events — главная

**Campus Events** — афиша мероприятий студенческих клубов БГУ и запись на них в один клик.
Проект по курсу «Проектирование человеко-машинных интерфейсов» (ЛР 7–9), группа 13,
автор — Zeng Yaoxin.

## Задача

Заменить запись через чаты и Google-формы единой афишей: студент видит свободные места,
записывается в два действия и получает билет с QR-кодом; организатор публикует мероприятие
и ведёт потоки; администратор модерирует публикации и отзывы.

## Разделы wiki

| Страница | Что внутри |
|---|---|
| [Функциональные требования](Функциональные-требования) | требования Ф-1…Ф-9, диаграмма Use case, текстовые сценарии |
| [Диаграмма файлов приложения](Диаграмма-файлов-приложения) | структура репозитория, назначение модулей |
| [Дополнительная спецификация](Дополнительная-спецификация) | ограничения, безопасность, надёжность, производительность |
| [Схема базы данных](Схема-базы-данных) | ERD, ссылка на `db/schema.sql`, ORD |
| [API проекта](API-проекта) | маршруты, параметры, примеры запросов, RSS/Atom/sitemap |
| [Коды ошибок и поведение](Коды-ошибок-и-поведение) | HTTP-коды 400/403/404/405/500, страницы ошибок со скриншотами, ошибки валидации, сообщения |
| [Презентация проекта](Презентация-проекта) | ссылка на презентацию и тезисы |

## Технологии

- Python 3.12, Django 5.2 LTS, django-taggit
- PostgreSQL 16 (в Docker) / SQLite (локально)
- Gunicorn + WhiteNoise, Docker Compose
- Bootstrap-независимый собственный CSS (палитра «Холодный сервис» из ЛР 5)

## Быстрый старт

```bash
git clone https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB7-9.git
cd Human-Machine-Interface-Design-LAB7-9
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Открыть <http://127.0.0.1:8000>.

## Документация в репозитории

- [`README.md`](https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB7-9/blob/main/README.md) — описание, установка, использование
- [`docs/tz.md`](https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB7-9/blob/main/docs/tz.md) — техническое задание
- [`docs/work-plan.md`](https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB7-9/blob/main/docs/work-plan.md) — план работ по бэкенду
- [`docs/branching.md`](https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB7-9/blob/main/docs/branching.md) — правила работы с ветками
- GitHub Pages: <https://1997yyyy.github.io/Human-Machine-Interface-Design-LAB7-9/>

## Команда

| Участник | Роль | Задачи |
|---|---|---|
| Zeng Yaoxin | тимлид, backend, документация | модели, представления, шаблоны, Docker, тесты, ТЗ, wiki, отчёт |
| — | — | вакансии распределены в [плане работ](https://github.com/1997yyyy/Human-Machine-Interface-Design-LAB7-9/blob/main/docs/work-plan.md) |
