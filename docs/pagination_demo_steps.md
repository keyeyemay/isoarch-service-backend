# Индексы в БД, пагинация и лента в Redis — порядок показа

Скриншоты лежат в [`screenshots/pagination/`](screenshots/pagination/). Перед показом нужно запустить
`docker compose up -d --wait`, `python main.py` и во фронтенде `npm run dev`.
С телефона страница открывается по адресу `https://<IP ноутбука>:3000`; после смены сети выполните `npm run cert`.

| № | Что показываем | Где | Скриншот |
|---|---|---|---|
| 1 | В БД больше 100 000 услуг (`python -m scripts.seed_bulk`) | Adminer → SQL command | [01](screenshots/pagination/01_db_100000_rows.png) |
| 2 | Бэкенд работает сам по себе: `page`, `limit`, фильтр → `{total, page, limit, data}` | Swagger `GET /services` (или Postman) | [02](screenshots/pagination/02_backend_page_limit_swagger.png) |
| 3 | Пагинация с фильтром по индексируемому полю δ¹³C ≤ −24.8: 1 582 записи, 132 страницы | React, ноутбук | [03](screenshots/pagination/03_react_pagination_filter_desktop.png) |
| 4 | То же на телефоне | React, телефон | [04](screenshots/pagination/04_react_pagination_filter_phone.png) |
| 5 | Индекс выключен: `DROP INDEX` → `EXPLAIN ANALYZE` — Seq Scan, ≈13 мс | Adminer | [05](screenshots/pagination/05_index_off_explain.png) |
| 6 | Индекс включён: `CREATE INDEX` → `EXPLAIN ANALYZE` — Bitmap Index Scan, ≈1,4 мс | Adminer | [06](screenshots/pagination/06_index_on_explain.png) |
| 7 | Лента, сформированная при загрузке приложения: карточка 3/100, набор 1 | React, телефон | [07](screenshots/pagination/07_feed_phone_card_3_of_100.png) |
| 8 | Набор из 100 карточек в Redis: ZSET «ID → порядковый номер», `ZSCORE` карточки с экрана = 3 | redis-cli | [08](screenshots/pagination/08_redis_feed_100_cards.png) |
| 9 | После 100 просмотренных карточек появляется новый набор: 1/100, набор 2 | React, телефон | [09](screenshots/pagination/09_feed_phone_new_batch_2.png) |
| 10 | В Redis `batch = 2`, в `seen` 200 ID без повторов | redis-cli | [10](screenshots/pagination/10_redis_feed_batch_2.png) |

SQL для шагов 5–6 (то же самое делает `python -m scripts.indexes drop|create|explain`):

```sql
DROP INDEX IF EXISTS idx_isotopic_signatures_delta_c13;
EXPLAIN ANALYZE SELECT count(*) FROM isotopic_signatures WHERE status = 'published' AND delta_c13 <= -24.8;

CREATE INDEX idx_isotopic_signatures_delta_c13 ON isotopic_signatures(delta_c13);
EXPLAIN ANALYZE SELECT count(*) FROM isotopic_signatures WHERE status = 'published' AND delta_c13 <= -24.8;
```

Команды Redis для шагов 8 и 10. Ключ гостя — `guest:` плюс SHA-256 от cookie `feed_id`; его проще всего взять из `--scan`:

```bash
docker compose exec redis redis-cli --scan --pattern 'isoarch:feed:*'
docker compose exec redis redis-cli HGETALL 'isoarch:feed:guest:<sha256>'
docker compose exec redis redis-cli ZRANGE 'isoarch:feed:guest:<sha256>:cards' 0 -1 WITHSCORES
docker compose exec redis redis-cli SCARD 'isoarch:feed:guest:<sha256>:seen'
```
