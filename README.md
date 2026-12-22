# Game Account Manager

Серверная часть системы аутентификации и управления игровыми аккаунтами с поддержкой привязки платформ. Учебный проект по курсу «Проектирование и разработка серверных частей интернет-ресурсов», реализованный на FastAPI + PostgreSQL по принципам Clean Architecture.

## О проекте

Приложение позволяет игроку:

- зарегистрироваться по email и паролю;
- входить через Steam (OpenID 2.0) и Яндекс (OAuth 2.0);
- привязывать несколько платформ к одному аккаунту (Steam, Яндекс, а также любые будущие);
- иметь единый игровой прогресс, синхронизированный между всеми способами входа;
- управлять аккаунтом: отвязывать платформы, добавлять email/пароль к Steam-аккаунту, удалять аккаунт.

Ключевая идея: один игрок - один аккаунт с несколькими способами входа. Прогресс и профиль привязаны к `player_id`, поэтому вход через Steam, Яндекс и через email ведёт в один и тот же личный кабинет.

## Технологии

| Слой | Технологии |
|---|---|
| Web | FastAPI, Uvicorn |
| БД | PostgreSQL 15, SQLAlchemy 2.0 (async), asyncpg |
| Аутентификация | PyJWT, bcrypt, fastapi-steam (OpenID 2.0), , fastapi-sso (OAuth 2.0)  |
| Валидация | Pydantic 2, pydantic-settings |
| Инфраструктура | Docker, docker compose |

## Требования

- **Docker Desktop** (Windows / macOS) или **Docker Engine + compose plugin** (Linux);
- Свободные порты: **8000** (приложение) и **5432** (PostgreSQL);
- **Steam-аккаунт** и **Steam Web API Key** - если планируется тестировать вход через Steam.
- **Яндекс-аккаунт** и зарегистрированное приложение в [Яндекс OAuth](https://oauth.yandex.ru/) — если планируется тестировать вход через Яндекс.

## Запуск

### 1. Клонирование репозитория

```bash
git clone <URL-репозитория>
cd <имя-репозитория>/fast_api_clean_app
```

После клонирования вы должны оказаться в папке `fast_api_clean_app`, где лежат `Dockerfile` и `compose.yaml`. Все дальнейшие команды выполняются из этой папки.

### 2. Создание `.env`

Файл `.env` не хранится в репозитории, так содержит секреты. Создайте его вручную в папке `fast_api_clean_app`:

**Windows (cmd):**
```cmd
type nul > .env
```

**PowerShell:**
```powershell
New-Item .env
```

**Linux/macOS:**
```bash
touch .env
```

Откройте `.env` в редакторе и вставьте:

```env
# PostgreSQL
POSTGRES_USER=myuser
POSTGRES_PASSWORD=mypassword
POSTGRES_DB=mydb

# Строка подключения (хост "db" - имя сервиса из compose.yaml)
DATABASE_URL=postgresql+asyncpg://myuser:mypassword@db:5432/mydb

# JWT - ОБЯЗАТЕЛЬНО замените на свой случайный ключ
JWT_SECRET=change-me-to-a-long-random-string

# Steam Web API Key
# Получить: https://steamcommunity.com/dev/apikey
# Если не планируется тестировать Steam - можно оставить пустым
STEAM_API_KEY=

# Адреса для Steam
STEAM_REALM=http://localhost:8000
STEAM_RETURN_URL=http://localhost:8000/auth/steam/callback

# Яндекс OAuth
# Получить: https://oauth.yandex.ru/ и создать приложение ("Веб-сервисы")
YANDEX_CLIENT_ID=
YANDEX_CLIENT_SECRET=
YANDEX_REDIRECT_URI=http://localhost:8000/auth/yandex/callback
YANDEX_LINK_REDIRECT_URI=http://localhost:8000/auth/yandex/link/callback

# Frontend
FRONTEND_URL=http://localhost:8000
```

> **Безопасность**: `JWT_SECRET` должен быть длинной случайной строкой. `STEAM_API_KEY` и `YANDEX_CLIENT_SECRET` - ваши личные ключи. Не стоит публиковать эти секреты.

### 3. Запуск контейнеров

```bash
docker compose up --build
```

При успешном старте в логах появится:

```
web-1  | INFO:     Uvicorn running on http://0.0.0.0:8000
web-1  | INFO:     Application startup complete.
```

### 4. Открытие приложения

- **Frontend**: [http://localhost:8000](http://localhost:8000)
- **Swagger UI** (документация API): [http://localhost:8000/docs](http://localhost:8000/docs)

## Если образ `python:3.12-slim` не загружается

В некоторых сетях Docker не может скачать базовый образ. Рядом с `Dockerfile` лежит файл `python-3.12-slim.tar`, загрузите его вручную:

```bash
docker load -i python-3.12-slim.tar
```

Проверьте, что образ появился:

```bash
docker images | grep python
```

После этого повторите:

```bash
docker compose up --build
```

## Демонстрация работы

Сценарий, показывающий ключевую идею проекта - **синхронизацию прогресса между способами входа**:

### Steam

1. Откройте http://localhost:8000.
2. Зарегистрируйтесь по email (например, email@test.com / Pass1234).
3. В личном кабинете нажмите «Клик!» 5 раз - счётчик покажет 5.
4. Нажмите «Привязать Steam», авторизуйтесь в Steam; вернётесь в кабинет, в списке платформ появится steam.
5. Нажмите «Выйти».
6. Нажмите «Войти через Steam», войдите в тот же Steam-аккаунт; попадёте в тот же кабинет, тот же счётчик 5.

### Яндекс

1. Находясь в том же кабинете (email-аккаунт), нажмите «Привязать Яндекс».
2. Пройдите согласие в Яндексе; вернётесь в кабинет, в списке платформ появится yandex.
3. Нажмите «Выйти», затем «Войти через Яндекс».
4. Вы попадёте в тот же кабинет - тот же счётчик 5 и тот же email.

### Другие сценарии для проверки

- **Steam-only / Yandex-only аккаунт**: попробуйте отвязать единственную платформу - получите `409` (нельзя остаться без способа входа).
- **Добавление email к OAuth-аккаунту**: войдите через Steam или Яндекс, в кабинете появится форма «Добавить email и пароль». Заполните. Теперь можно входить двумя или даже тремя способами.
- **Удаление аккаунта**: в «Опасной зоне» введите `DELETE`; аккаунт удалён со всеми привязками, сессиями и прогрессом.

## Остановка

```bash
# Остановить контейнеры (данные БД сохраняются)
docker compose down

# Остановить и удалить данные БД (полный сброс)
docker compose down -v
```

## Пересборка после изменений

Код приложения монтируется в контейнер через volume, поэтому изменения в `.py`-файлах подхватываются автоматически (`--reload`).

Пересборка нужна только при изменении `requirements.txt` или `Dockerfile`:

```bash
docker compose up --build
```

При изменении схемы БД (моделей SQLAlchemy) `create_all()` не применит `ALTER TABLE`. Нужно пересоздать volume:

```bash
docker compose down -v && docker compose up --build
```

## Известные ограничения

- **`create_all()` вместо Alembic** - на этапе разработки схема создаётся автоматически, миграции не поддерживаются.
- **Токены в `localStorage`** - для демонстрации.
- **Steam Web API Key** - обязателен для `fastapi-steam` (библиотека получает профиль пользователя после OpenID-входа). Без ключа вход через Steam не работает.
- **Email из OAuth-провайдеров не сохраняется автоматически**. Яндекс возвращает email, но он намеренно не записывается в Player.email - иначе пользователь не смог бы добавить пароль через форму «Добавить email и пароль». Пользователь может указать email вручную в форме.
