"""Storage: MongoDB when MONGODB_URI is set and reachable, otherwise an in-memory store.

Both stores have the same methods, so callers never check which one they got.
"""
from __future__ import annotations

import logging
import os
from copy import deepcopy

log = logging.getLogger("veritas.db")


class Duplicate(Exception):
    """An insert broke a unique index: the database refused a second row for the same key."""


def db_name() -> str:
    """The MongoDB database to use. MONGODB_DB lets a demo or a second environment keep its own
    data on the same cluster."""
    return os.getenv("MONGODB_DB") or "veritas"


class MemoryStore:
    kind = "memory"

    def __init__(self):
        self._collections: dict[str, list[dict]] = {}

    def insert(self, collection: str, doc: dict) -> None:
        self._collections.setdefault(collection, []).append(deepcopy(doc))

    def find(self, collection: str, query: dict | None = None) -> list[dict]:
        query = query or {}
        return [deepcopy(doc) for doc in self._collections.get(collection, [])
                if all(doc.get(key) == value for key, value in query.items())]

    def clear(self) -> None:
        self._collections.clear()


class MongoStore:
    kind = "mongo"

    def __init__(self, uri: str, timeout_ms: int):
        from pymongo import MongoClient

        self._client = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms)
        self._client.admin.command("ping")  # fail now, not on the first request
        self.name = db_name()
        self._db = self._client[self.name]
        self._ensure_indexes()

    def _ensure_indexes(self) -> None:
        """Atlas itself enforces pay once per milestone: one ledger row per deal and milestone."""
        try:
            self._db["ledger"].create_index([("deal_id", 1), ("milestone_id", 1)], unique=True)
        except Exception as exc:
            # Only the error type: the message can contain the connection string. Raising here
            # would make connect() fall back to the in-memory store without a word.
            log.warning("Could not create the ledger index (%s)", type(exc).__name__)

    def insert(self, collection: str, doc: dict) -> None:
        from pymongo.errors import DuplicateKeyError

        try:
            self._db[collection].insert_one(deepcopy(doc))  # insert_one adds _id to what it is given
        except DuplicateKeyError as exc:
            raise Duplicate(collection) from exc

    def find(self, collection: str, query: dict | None = None) -> list[dict]:
        return list(self._db[collection].find(query or {}, {"_id": 0}))

    def clear(self) -> None:
        self._client.drop_database(self.name)
        self._ensure_indexes()  # dropping the database removed the indexes


def connect(uri: str | None = None, timeout_ms: int = 3000) -> MemoryStore | MongoStore:
    if uri is None:
        uri = os.getenv("MONGODB_URI", "")
    if not uri:
        log.warning("MONGODB_URI is not set: using the in-memory store")
        return MemoryStore()
    try:
        return MongoStore(uri, timeout_ms)
    except Exception as exc:
        # Only the error type: the message can contain the connection string.
        log.warning("MongoDB is not reachable (%s): using the in-memory store", type(exc).__name__)
        return MemoryStore()


_store: MemoryStore | MongoStore | None = None


def get_store() -> MemoryStore | MongoStore:
    global _store
    if _store is None:
        _store = connect()
    return _store


def reset() -> str:
    """Empty the store, for a clean sandbox demo. The app itself never calls this: it only
    ever inserts. Returns which store was emptied ("mongo" or "memory")."""
    store = get_store()
    store.clear()
    return store.kind


if __name__ == "__main__":  # python -m backend.db reset
    import sys

    from dotenv import load_dotenv

    if sys.argv[1:] != ["reset"]:
        sys.exit("usage: python -m backend.db reset   (empties the sandbox store)")
    load_dotenv()
    print(f"emptied the {reset()} store")
