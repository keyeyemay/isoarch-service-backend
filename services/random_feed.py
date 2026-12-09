"""Random feed stored in Redis: 100 unique published cards with ordinal numbers per session.

Keys (owner = ``user:<id>`` for a signed-in user, ``guest:<SHA-256(feed_id cookie)>`` for a guest):

* ``isoarch:feed:<owner>``        HASH  batch, position, size — номер набора, текущая карточка, размер набора
* ``isoarch:feed:<owner>:cards``  ZSET  member = ID услуги, score = порядковый номер 1..100
* ``isoarch:feed:<owner>:seen``   SET   ID из всех выданных наборов, чтобы новый набор их не повторял

All keys share one TTL that is refreshed on every request.
"""
import hashlib
import random
import uuid

from fastapi import HTTPException
from redis.exceptions import RedisError

from core.config import SESSION_TTL_SECONDS
from core.redis_client import redis_client
from repositories import isotopic_signatures as repository

FEED_SIZE = 100
FEED_PREFIX = "isoarch:feed:"
FEED_COOKIE = "feed_id"
FEED_TTL_SECONDS = SESSION_TTL_SECONDS


def new_guest_token() -> str:
    return str(uuid.uuid4())


def feed_owner(user_id: int | None, guest_token: str | None) -> str | None:
    if user_id is not None:
        return f"user:{user_id}"
    if guest_token and len(guest_token) <= 128:
        return "guest:" + hashlib.sha256(guest_token.encode()).hexdigest()
    return None


def _keys(owner: str):
    base = FEED_PREFIX + owner
    return base, base + ":cards", base + ":seen"


def _build_batch(db, owner: str, batch: int) -> dict:
    """Pick up to 100 random published IDs that were not shown in earlier batches."""
    state_key, cards_key, seen_key = _keys(owner)
    ids = repository.published_ids(db)
    if not ids:
        raise HTTPException(404, "No published services")
    size = min(FEED_SIZE, len(ids))
    seen = {int(value) for value in redis_client.smembers(seen_key)}
    unseen = [value for value in ids if value not in seen]
    reset_seen = len(unseen) < size
    if reset_seen:
        # Almost everything has been shown: take the rest and fill up from the catalogue, new cycle starts.
        unseen_set = set(unseen)
        cards = unseen + random.sample([value for value in ids if value not in unseen_set], size - len(unseen))
        random.shuffle(cards)
    else:
        cards = random.sample(unseen, size)
    with redis_client.pipeline(transaction=True) as tx:
        tx.delete(cards_key)
        if reset_seen:
            tx.delete(seen_key)
        tx.zadd(cards_key, {str(card_id): ordinal for ordinal, card_id in enumerate(cards, start=1)})
        tx.sadd(seen_key, *cards)
        tx.hset(state_key, mapping={"batch": batch, "position": 1, "size": size})
        for key in (state_key, cards_key, seen_key):
            tx.expire(key, FEED_TTL_SECONDS)
        tx.execute()
    return {"batch": batch, "position": 1, "size": size}


def _state(owner: str) -> dict | None:
    state_key, cards_key, _ = _keys(owner)
    raw = redis_client.hgetall(state_key)
    if not raw or not redis_client.exists(cards_key):
        return None
    return {name: int(raw[name]) for name in ("batch", "position", "size")}


def _touch(owner: str):
    with redis_client.pipeline(transaction=False) as pipe:
        for key in _keys(owner):
            pipe.expire(key, FEED_TTL_SECONDS)
        pipe.execute()


def _resolve(db, owner: str, state: dict) -> dict:
    """Return the card at the current position, skipping cards deleted after the batch was built."""
    state_key, cards_key, _ = _keys(owner)
    for _ in range(2):
        remaining = redis_client.zrangebyscore(cards_key, state["position"], "+inf", withscores=True)
        records = {record.id: record for record in repository.published_by_ids(db, [int(m) for m, _ in remaining])}
        for member, score in remaining:
            record = records.get(int(member))
            if record is not None:
                ordinal = int(score)
                if ordinal != state["position"]:
                    redis_client.hset(state_key, "position", ordinal)
                _touch(owner)
                return {"batch": state["batch"], "ordinal": ordinal, "size": state["size"], "item": record}
        # The rest of the batch is gone: build the next one.
        state = _build_batch(db, owner, state["batch"] + 1)
    raise HTTPException(404, "No published services")


def current_card(db, owner: str) -> dict:
    """Create the feed on first call (app start) or return the card the session stopped at."""
    try:
        state = _state(owner) or _build_batch(db, owner, 1)
        return _resolve(db, owner, state)
    except RedisError as exc:
        raise HTTPException(503, "Feed storage is unavailable") from exc


def next_card(db, owner: str) -> dict:
    """Advance by one card; after the 100th card a new batch of 100 is generated."""
    try:
        state = _state(owner)
        if state is None:
            state = _build_batch(db, owner, 1)
        elif state["position"] >= state["size"]:
            state = _build_batch(db, owner, state["batch"] + 1)
        else:
            state["position"] = redis_client.hincrby(_keys(owner)[0], "position", 1)
        return _resolve(db, owner, state)
    except RedisError as exc:
        raise HTTPException(503, "Feed storage is unavailable") from exc
