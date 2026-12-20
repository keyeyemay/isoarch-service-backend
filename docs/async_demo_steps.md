# Доп. ЛР «Межсервисное взаимодействие»: порядок показа

Ветки `async-service-threejs` в бэкенде и фронтенде, асинхронный сервис — репозиторий
`isoarch-async-service` (Rust).

| Компонент | Адрес | Запуск |
|---|---|---|
| PostgreSQL, Redis, MinIO | 5432, 6379, 9000 | `docker compose up -d --wait` |
| Основной сервис FastAPI | http://127.0.0.1:8000 | `.venv/bin/python main.py` |
| Асинхронный сервис Rust | http://127.0.0.1:8001 | `cargo run` в `isoarch-async-service` |
| Фронтенд (Vite, HTTPS) | https://localhost:3000 | `npm run dev` в `isoarch-service-frontend` |

У ветки своя БД `isoarch_async_db` (создаётся при первом старте): ветка `ai-native-clip` держит
`isoarch_db` на своей миграции 0003. Миграция `0003_model_rotation` заменяет `video_file` на
`model_file` (GLB) и добавляет углы `rotation_x`, `rotation_y` со случайными значениями.
100 000 записей для каталога: `.venv/bin/python -m scripts.seed_bulk` (по желанию).

Ключ псевдоавторизации — константа на 8 байт `IsoArch8` (`ASYNC_TOKEN` в `core/config.py`
и в `.env` асинхронного сервиса). Коллекция Insomnia — `insomnia_async_collection.json`
(Import → From File), в окружении `id=1`, `next_id=2`.

## Скриншоты 1–2. Лента с `?next=true` в браузере

1. Открыть https://localhost:3000/feed/1?next=true. Фронтенд вызывает
   `GET /services/feed/1?next=true` и показывает следующую запись (id 2). Бэкенд после ответа
   отправляет её углы в Rust-сервис. Скриншот 1: модель, углы X/Y справа сверху и плашка
   «Асинхронный сервис поворачивает модель…».
2. Подождать 5–10 секунд. Short Polling раз в 2 секунды вызывает `GET /services/feed/2`
   (видно в DevTools → Network). Когда сервис внёс результат, модель плавно поворачивается, углы
   меняются, плашка становится «Положение модели обновлено». Скриншот 2.

## Скриншоты 3–4. То же через Insomnia

3. `GET {{main}}/services/feed/1?next=true` → ответ с `id: 2`, запомнить `rotation_x`, `rotation_y`.
   В консоли Rust-сервиса: `[rotate] service 2: X=… Y=…, result in N s`.
4. Через 5–10 секунд `GET {{main}}/services/feed/2` → новые углы. В консоли сервиса:
   `[rotate] service 2: sent X=… Y=…`. Проверка формулы:
   `x' = (x + 45 + 15·sin y) mod 360`, `y' = (y + 30 + 15·cos x) mod 360`.

## Скриншоты 5–8. Метод асинхронного сервиса и метод основного сервиса с ключом

5. `POST {{async}}/rotate` с телом `{"id": 2, "rotation_x": 0, "rotation_y": 0}` → сразу
   `202 Accepted` и `delay_seconds` (5–10).
6. Сразу `GET {{main}}/services/feed/2` — углы прежние; через `delay_seconds` повторить —
   `rotation_x: 45, rotation_y: 45` (sin 0 = 0, cos 0 = 1): результат появился с задержкой.
7. `PUT {{main}}/services/2/rotation` с телом
   `{"token": "IsoArch8", "rotation_x": 90, "rotation_y": 180}` → `200`.
   С `"token": "WrongKey"` → `403 Invalid async service token`.
8. `GET {{main}}/services/feed/2` → `rotation_x: 90, rotation_y: 180`. Если страница
   https://localhost:3000/feed/2 открыта, Short Polling повернёт модель и в браузере.

## Страница «Добавление»

Войти (`archaeologist_main` / `StudyPassword123`), «Добавление» → фото и 3D-модель `.glb`
(пример — `docs/demo_models/amphora.glb`). Предпросмотр модели рисует Three.js. После «Далее»
черновик получает случайные `rotation_x`, `rotation_y` (видно под моделью), затем «Опубликовать».

## Проверки

```bash
.venv/bin/python -m unittest discover -s tests   # бэкенд: 35 тестов
cd ../isoarch-async-service && cargo test          # формула, диапазон углов, задержка 5–10 с
```
