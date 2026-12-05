from backend import db


def test_memory_store_round_trip():
    store = db.MemoryStore()
    store.insert("audit", {"deal_id": "d1", "step": 1})
    store.insert("audit", {"deal_id": "d2", "step": 1})

    assert store.find("audit", {"deal_id": "d1"}) == [{"deal_id": "d1", "step": 1}]
    assert len(store.find("audit")) == 2
    assert store.find("missing") == []


def test_memory_store_keeps_its_own_copy():
    store = db.MemoryStore()
    doc = {"deal_id": "d1"}
    store.insert("audit", doc)
    doc["deal_id"] = "changed"
    store.find("audit")[0]["deal_id"] = "changed"

    assert store.find("audit") == [{"deal_id": "d1"}]


def test_no_uri_means_memory_store():
    assert db.connect("").kind == "memory"


def test_unreachable_mongo_falls_back_to_memory():
    assert db.connect("mongodb://127.0.0.1:1", timeout_ms=200).kind == "memory"


def test_clear_empties_the_store():
    store = db.MemoryStore()
    store.insert("ledger", {"deal_id": "d1"})
    store.insert("audit", {"deal_id": "d1"})
    store.clear()
    assert store.find("ledger") == [] and store.find("audit") == []


def test_reset_clears_the_store_in_use(monkeypatch):
    store = db.MemoryStore()
    store.insert("ledger", {"deal_id": "d1"})
    monkeypatch.setattr(db, "_store", store)
    assert db.reset() == "memory"
    assert store.find("ledger") == []


def test_the_database_name_can_be_set_apart_for_a_demo(monkeypatch):
    monkeypatch.delenv("MONGODB_DB", raising=False)
    assert db.db_name() == "veritas"
    monkeypatch.setenv("MONGODB_DB", "veritas_demo")
    assert db.db_name() == "veritas_demo"
    monkeypatch.setenv("MONGODB_DB", "")
    assert db.db_name() == "veritas"
