# IsoArch · Изотопные сигнатуры

**Лабораторная работа №4 · Вариант 18.** Веб-сервис исследований костных
останков: δ¹⁵N, δ¹³C, описание рациона, фото, 3D-модель (GLB) и лайки.

FastAPI · SQLAlchemy · PostgreSQL 16 · Redis 7 · MinIO · SPA на JavaScript.

- **Фронтенд (React SPA, ЛР5–ЛР7):** [isoarch-service-frontend](https://github.com/keyeyemay/isoarch-service-frontend)
- **Демо на GitHub Pages (mock-данные):** https://keyeyemay.github.io/isoarch-service-frontend/
- **Бэкенд:** https://github.com/keyeyemay/isoarch-service-backend (ветки по лабораторным: `lab1-…` – `lab4-completed-spa-backend`)

## Доп. ЛР «Межсервисное взаимодействие» (ветка `async-service-threejs`)

Видео услуги заменено 3D-моделью GLB, у услуги два угла поворота модели, а отложенное изменение
положения выполняет асинхронный сервис на Rust ([isoarch-async-service](../isoarch-async-service)).

- **Модель данных:** `video_file` → `model_file` (GLB в MinIO), `rotation_x` и `rotation_y` —
  углы в градусах [0, 360), при создании услуги задаются случайно (миграция `0003_model_rotation`).
  `POST /services` принимает `title`, `image` и `model` (glTF 2.0 binary до 32 МиБ, проверяются
  заголовок, длина и JSON-блок). Модель по умолчанию — `static/models/default_signature.glb`
  (стилизованная бедренная кость, `scripts/generate_models.py`).
- **Запуск асинхронного действия:** `GET /services/feed/{id}?next=true` возвращает следующую
  запись и после ответа (BackgroundTasks) отправляет её углы в `POST {ASYNC_SERVICE_URL}/rotate`.
  Без `next` метод только читает запись — так его опрашивает Short Polling фронтенда.
- **Приём результата:** `PUT /services/{id}/rotation` с телом `{token, rotation_x, rotation_y}`.
  Псевдоавторизация — `if token != ASYNC_TOKEN: 403`. Асинхронный сервис обращается к основному
  только по HTTP, в БД не ходит.
- Порядок показа (скриншоты 1–8): [docs/async_demo_steps.md](docs/async_demo_steps.md),
  коллекция Insomnia: [insomnia_async_collection.json](insomnia_async_collection.json).
- Диаграммы (развёртывание, ER, вторая диаграмма последовательности) — в репозитории фронтенда,
  `docs/diagrams/`.

## Что изменено после ЛР3

Фиксированный пользователь заменён авторизацией через серверные сессии в Redis
и cookie. Добавлены настоящий вход, выход, срок действия сессии и страница
регистрации/авторизации. Чтение публикаций публичное; собственный черновик,
создание, публикация, удаление и лайки требуют входа. Интерфейс стал SPA:
переходы между экранами и операции выполняются через AJAX без перезагрузки
документа. Swagger описывает cookie-авторизацию, входные и выходные схемы,
параметры и ограничения прав.

Документы:

- [Общая диаграмма классов](docs/lr4_architecture.md)
- [Соответствие требованиям и сдача](docs/lr4_submission.md)
- [Показ Swagger → cookie → Postman → Redis, скриншоты 1–9](docs/lr4_demo_steps.md)
- [Подготовка к защите ЛР4](docs/lr4_defense_preparation.md)
- [Индексы, пагинация и лента в Redis: порядок показа и скриншоты](docs/pagination_demo_steps.md)
- Диаграмма последовательности: [HTTP-сценарий](docs/lr4_sequence_preview.png),
  [операции доменов](docs/lr4_sequence_domains_preview.png)
- Postman: [полная коллекция](postman_collection.json), [коллекция для показа](postman_demo_collection.json)

Этот бэкенд нужен для ЛР7: фронтенд (`isoarch-service-frontend`) проксирует к нему
`/api` и `/s3`. Диаграмма развёртывания — в репозитории фронтенда,
`docs/diagrams/deployment_diagram.png`.

## Запуск

Python 3.10+, Docker и Docker Compose:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d --wait
python main.py
```

- SPA: http://localhost:8000/ (каталог, лента, черновик, недоступная запись, вход).
- Swagger: http://localhost:8000/docs; ReDoc: http://localhost:8000/redoc.
- OpenAPI: http://localhost:8000/openapi.json.
- Adminer: http://localhost:8080 — PostgreSQL, сервер `postgres`, БД `isoarch_db`,
  пользователь `isoarch_user`, пароль `isoarch_password`.
- MinIO: http://localhost:9001 — `root` / `rootpassword`; API: порт 9000.
- Redis: `localhost:6379`; проверка `docker compose exec redis redis-cli PING`.

Веб-сервис и все контейнеры слушают только `127.0.0.1`: из сети (например, с телефона)
к ним не подключиться напрямую, только через HTTPS реверс-прокси фронтенда на порту 3000.

MinIO запускается из образа `pgsty/minio` (поддерживаемая сборка MinIO с той же
командой и консолью): официальный `minio/minio` удалён из Docker Hub и Quay,
поэтому `docker compose up` с ним падал с `pull access denied`. Данные в volume
`minio-data` совместимы, пересоздавать его не нужно.

При запуске Alembic обновляет схему без удаления данных ЛР3, настраивается
MinIO, а в пустую БД добавляются демонстрационные данные и медиа.
Миграция `0002_lr4_sessions` сохранена для совместимости с промежуточной
версией ЛР4: таблица `auth_sessions` больше не используется для входа.
При недоступной БД/Redis/MinIO запуск завершается с ошибкой.

**В новой пустой БД** у демонстрационных пользователей `archaeologist_main`,
`researcher_petrov`, `student_sidorov` пароль `StudyPassword123`.
У `researcher_petrov` уже есть демонстрационный черновик.
В существующей БД пароли не меняются: реальные scrypt-пароли ЛР3 продолжают
работать; технические `hashed_password_*` и `legacy-account` не подходят
для входа. Для таких БД зарегистрируйте нового пользователя через SPA/API.

## REST API

Все ответы JSON, кроме пустого ответа 204. Файлы — `multipart/form-data`.
Успех/ошибка определяется HTTP-кодом, без `status: success/error`.
Поле `status: published` в услуге — её состояние в предметной области.

| Метод | Маршрут | Доступ и назначение |
|---|---|---|
| POST | `/auth/register` | Гость: `username`, `password`, необязательные `full_name`, `email`; 201 |
| POST | `/auth/login` | Гость: `username`, `password`; 200, пользователь и Set-Cookie |
| POST | `/auth/logout` | Удалить текущую сессию и cookie; 204; повторный выход допустим |
| GET | `/auth/me` | Сессия: пользователь без пароля; 200 |
| GET | `/services` | Публичный список опубликованных; фильтры `c13_max`, `filter`; пагинация `page` (с 1), `limit` (1–100, по умолчанию 10); ответ `{total, page, limit, data}` |
| POST | `/services/random-feed` | Публичная лента из Redis: создать набор из 100 случайных карточек для сессии или вернуть текущую; ответ `{batch, ordinal, size, item}` |
| POST | `/services/random-feed/next` | Следующая карточка ленты; после 100-й формируется новый набор |
| GET | `/services/feed` | Первая опубликованная запись; 404 при пустой ленте |
| GET | `/services/feed/{id}?next=true` | Публичная лента; следующая по ID, переход по кругу |
| GET | `/services/draft` | Сессия: свой черновик или `null`, без ID в URL |
| POST | `/services` | Сессия: `title`, бинарные `image`, `video`; 201 |
| PUT | `/services/{id}` | Автор: `description`, `delta_n15`, `delta_c13`, необязательный `title`; публикация или редактирование; 200 |
| DELETE | `/services/{id}` | Автор: soft delete; 204 |
| POST | `/services/{id}/like` | Сессия: `{"like":1}` / `{"like":0}`; 200, `like`, `likes_count` |

Публичные ответы содержат `is_creator`, `is_liked` (числа 0/1), `likes_count`,
`image_url`, `video_url`. Для гостя персональные флаги равны 0.
Пользователь определяется только по cookie; передать `creator_id` нельзя.
Результаты, зависящие от сессии, возвращаются с `Cache-Control: no-store`.

Совместимость: прежние `/api/services/...`, `PUT /api/services/{id}/publish`
и `/api/users/{register,login,logout}` работают с новой проверкой сессии.
`/api/docs` перенаправляет на `/docs`. Старые URL HTML-страниц открывают SPA.

Ошибки: 401 — нет действующей сессии/неверные реквизиты; 403 — чужая запись;
404 — запись скрыта или отсутствует; 409 — занятый логин/email, второй черновик
или неверный переход состояния; 413 — слишком большой файл; 422 — неверные
поля/файлы; 503 — отказ MinIO. Дополнительные входные поля отклоняются.

## Сессии и права

Вход создаёт случайный UUID в cookie `session_id` (`HttpOnly`, `SameSite=Lax`,
`Path=/`, срок по умолчанию сутки). Redis хранит SHA-256 токена и
ID пользователя: ключ `isoarch:session:<SHA-256(UUID)>`, значение — ID,
TTL по умолчанию 86400 секунд. Повторный вход атомарно заменяет
текущую сессию. Выход удаляет ключ из Redis и cookie, поэтому повторное
использование старого токена возвращает 401. Сессии сохраняются между
перезапусками приложения; истёкшие ключи автоматически удаляет Redis.
Docker Compose включает AOF и volume для сохранения сессий при перезапуске Redis.
При входе в той же транзакции в хеш `isoarch:usernames` записывается
`user_id → username`: Lua-скрипт `services/active_logins.lua` выполняется внутри
Redis и не может обратиться к PostgreSQL. Скрипт перебирает ключи сессий
через SCAN и для каждой активной сессии возвращает логин, `user_id`, ключ Redis
(`isoarch:session:<SHA-256 cookie>`) и оставшийся TTL. Python-обёртка группирует
их по логину и дополнительно выводит время входа, оставшееся время и
данные пользователя из PostgreSQL:

```bash
docker compose exec redis redis-cli EVAL "$(cat services/active_logins.lua)" 1 isoarch:usernames 'isoarch:session:*'
python -m scripts.active_logins      # тот же скрипт через redis-py EVAL
```

Сессии, созданные до появления хеша, показываются как `user_id=<ID>`.
При отказе Redis операции с сессиями отвечают 503; подмена гостем не выполняется.
Разные браузеры могут иметь независимые сессии одного пользователя.
Пароли хранятся как scrypt-хеш с индивидуальной солью, проверяются через
`compare_digest` и не возвращаются клиенту. Пробелы пароля сохраняются.

Для проверки в Swagger выполните `/auth/register`, затем `/auth/login`:
браузер сохранит HttpOnly cookie и автоматически приложит её к запросам.
Схема `SessionCookie` видна в OpenAPI. Ввод cookie через окно Swagger Authorize
ограничен браузером; для ручной передачи используйте Postman.
Swagger UI загружается из `static/vendor/swagger-ui`: внешний CDN не нужен.
Публичные GET в OpenAPI явно допускают запрос без сессии.
Без входа закрытые методы дают 401 даже при вызове из Swagger.
Регистрация и вход по определению доступны без сессии.

В Postman возьмите UUID из заголовка `Set-Cookie` ответа login и вручную добавьте:

```http
Cookie: session_id=<UUID>
```

В задании в демонстрационном примере встречается `session-id` с дефисом;
сервер принимает оба написания. Браузер получает `session_id` с подчёркиванием,
как в разделе 4 задания; при наличии обоих приоритет у `session_id`.
Обе коллекции не используют переменных Postman: адрес, ID и Cookie записаны
явным текстом, поэтому во всех запросах значения видны белыми. В заголовке
`Cookie` стоит заглушка `session_id=00000000-0000-0000-0000-000000000000`:
после входа замените нули на UUID из `Set-Cookie`, а `0` в URL — на ID своего
черновика. Cookie jar и вкладка Authorization отключены, поэтому сессию передаёт
только строка Headers. Серыми Postman показывает лишь служебные hidden headers,
которые добавляет сам (`Host`, `User-Agent`, `Postman-Token`, boundary multipart).

## Пагинация, 100 000 услуг, индекс и лента в Redis

```bash
python -m scripts.seed_bulk                  # добавить 100 000 услуг (Faker, ~10–30 с)
python -m scripts.indexes create|drop|status # индекс idx_isotopic_signatures_delta_c13
python -m scripts.indexes explain --c13-max -24.8   # EXPLAIN ANALYZE запросов GET /services
```

`GET /services` выполняет два запроса: `COUNT(*)` для `total` и страницу `ORDER BY id LIMIT/OFFSET`.
Индекс по `delta_c13` ускоряет фильтр `c13_max`: без него — Seq Scan по всей таблице,
с ним — Bitmap Index Scan.

Лента формируется при загрузке фронтенда (`POST /services/random-feed`). Владелец ленты —
аккаунт (`user:<id>`) или гость с HttpOnly cookie `feed_id` (`guest:<SHA-256(feed_id)>`).
Ключи Redis с TTL сессии:

| Ключ | Тип | Содержимое |
|---|---|---|
| `isoarch:feed:<владелец>` | HASH | `batch` — номер набора, `position` — текущий порядковый номер, `size` |
| `isoarch:feed:<владелец>:cards` | ZSET | ID услуги → порядковый номер 1..100 (неповторяющиеся) |
| `isoarch:feed:<владелец>:seen` | SET | ID из уже выданных наборов: следующий набор их не повторяет |

```bash
docker compose exec redis redis-cli --scan --pattern 'isoarch:feed:*'
docker compose exec redis redis-cli ZRANGE 'isoarch:feed:<владелец>:cards' 0 -1 WITHSCORES
```

Удалённые после формирования набора карточки пропускаются. Когда непоказанных карточек
меньше 100, в набор попадают все оставшиеся, недостающие добираются из каталога и начинается новый цикл.

## Бизнес-правила и данные

Три модели предметной области: `User`, `IsotopicSignature`, `SignatureLike`.
Сессии хранятся отдельно в Redis. `AuthSession` сохранена только для совместимости
с промежуточной миграцией и не участвует в авторизации.
FK используют `ON DELETE RESTRICT`, каскадного удаления нет.

| Таблица | Основные поля и ограничения |
|---|---|
| `users` | `id`, уникальные `username`, `email`, `password` (хеш), `full_name`, `created_at` |
| `isotopic_signatures` | `id`, `title`, `description`, `status`, `image_file`, `video_file`, `delta_n15`, `delta_c13`, `creator_id`, `moderator_id`, `created_at`, `formed_at`, `completed_at` |
| `signature_likes` | `id`, `user_id`, `signature_id`, `created_at`; уникальная пара пользователь–услуга |
| `auth_sessions` | Не используется; совместимость с промежуточной версией ЛР4 |
| `alembic_version` | Номер миграции |

У пользователя максимум один черновик (частичный уникальный индекс).
Переходы: `draft → published`, `draft → deleted`, `published → deleted`.
Публикация, редактирование и удаление доступны только автору. Повторный PUT
обновляет поля опубликованной записи, сохраняя автора, лайки и дату публикации.
В каталоге собственные записи имеют кнопку «Изменить». Черновики и удалённые строки
скрыты в публичных выборках. Soft delete сохраняет строку, медиа и лайки.
Даты и системные поля вычисляет сервер; модератор остаётся NULL.
Лайки идемпотентны и доступны только опубликованным услугам.

Изображения: PNG/JPEG/WebP до 10 МиБ; 3D-модель: GLB (glTF 2.0) до 32 МиБ.
Проверяются MIME и сигнатуры изображений, заголовок, длина и JSON-блок GLB.
Оба файла проверяются до загрузки. Имена объектов — UUID латиницей.
При ошибке второй загрузки/БД уже загруженные объекты удаляются;
ошибка уборки при недоступном MinIO записывается в серверный лог.

## Настройки

| Переменная | По умолчанию |
|---|---|
| `DATABASE_URL` | `postgresql://isoarch_user:isoarch_password@localhost:5432/isoarch_async_db` (создаётся при старте) |
| `ASYNC_SERVICE_URL` | `http://127.0.0.1:8001` — асинхронный сервис (Rust) |
| `ASYNC_TOKEN` | `IsoArch8` — ключ на 8 байт для `PUT /services/{id}/rotation` |
| `MINIO_ENDPOINT` | `http://localhost:9000` |
| `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` | `root` / `rootpassword` |
| `MEDIA_BUCKET` | `isoarchservice` |
| `SESSION_TTL_SECONDS` | `86400`, положительное число секунд |
| `SESSION_COOKIE_SECURE` | `0`; для HTTPS установить `1` |
| `REDIS_URL` | `redis://localhost:6379/0` |

Медиа URL MinIO должны быть доступны браузеру. Для тестов поддерживается SQLite.
Если старый объект отсутствует в MinIO (404), SPA показывает запасные
`static/images/default_signature.png` (а React SPA — модель `default_signature.glb`),
как интерфейс ЛР3. Это не восстанавливает исходный объект: для оригинального
медиа нужен сам файл или резервная копия MinIO. Черновик показывает фото и 3D-модель
через `image_url`/`video_url`, возвращаемые API.

## Проверки

```bash
pip install -r requirements-dev.txt
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v
node --check static/js/spa.js
```

HTTP-тесты используют SQLite в памяти, fakeredis (с Lua через `lupa`) и имитацию MinIO: проверяют сессии, Lua-скрипт активных логинов,
права двух пользователей, публичное чтение, загрузку, публикацию, лайки,
soft delete, OpenAPI и совместимость маршрутов. Миграционные тесты проверяют
пустую БД, обновление ЛР2/ЛР3 и сохранение данных.

Интеграционные и браузерные проверки запускаются на **отдельной тестовой БД**,
поскольку создают пользователей и услуги. Команды и порядок демонстрации —
в [инструкции сдачи ЛР4](docs/lr4_submission.md).
Артефакты прежней проверки ЛР3 в `docs/verification.json`,
`docs/browser_verification.json`, `docs/postman_verification.json` и старые
скриншоты относятся к ЛР3; они не являются результатами проверки ЛР4.

Остановка: `Ctrl+C`, затем `docker compose down`; volumes сохраняются.
