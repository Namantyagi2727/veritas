from uuid import uuid4

import pytest
from pymongo.errors import CollectionInvalid, DuplicateKeyError, WriteError

from backend import audit, db
from backend.agents.sources import load_terms
from backend.payout import engine, ledger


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


class IndexRecorder:
    def __init__(self, error=None):
        self.calls, self.error = [], error

    def create_index(self, keys, **options):
        self.calls.append((keys, options))
        if self.error:
            raise self.error


def mongo_store_with(ledger):
    store = db.MongoStore.__new__(db.MongoStore)
    store._db = {"ledger": ledger}
    return store


def test_the_ledger_gets_a_unique_index_per_deal_and_milestone():
    ledger = IndexRecorder()
    mongo_store_with(ledger)._ensure_indexes()
    assert ledger.calls == [([("deal_id", 1), ("milestone_id", 1)], {"unique": True})]


def test_a_failed_index_is_logged_by_type_only_and_does_not_raise(caplog):
    ledger = IndexRecorder(RuntimeError("mongodb+srv://user:secret@host"))
    mongo_store_with(ledger)._ensure_indexes()
    assert "RuntimeError" in caplog.text and "secret" not in caplog.text


class DbRecorder:
    """Stands in for a pymongo database: notes what it is asked to do, in order."""

    def __init__(self, existing=(), error=None):
        self.calls, self.existing, self.error = [], set(existing), error

    def create_collection(self, name, **options):
        self.calls.append(("create_collection", name, options))
        if self.error:
            raise self.error
        if name in self.existing:
            raise CollectionInvalid(f"collection {name} already exists")

    def command(self, command, value=None, **options):
        self.calls.append((command, value, options))

    def __getitem__(self, name):
        calls = self.calls

        class Collection:
            def create_index(self, keys, **options):
                calls.append(("create_index", name, options))

        return Collection()


def mongo_store_on(database):
    store = db.MongoStore.__new__(db.MongoStore)
    store._db = database
    return store


def test_both_collections_are_created_with_a_validator_for_their_required_fields():
    database = DbRecorder()
    mongo_store_on(database)._ensure_validators()

    assert database.calls == [
        ("create_collection", "ledger", {"validator": {"$jsonSchema": db.LEDGER_SCHEMA}}),
        ("create_collection", "audit", {"validator": {"$jsonSchema": db.AUDIT_SCHEMA}}),
    ]
    assert db.LEDGER_SCHEMA["required"] == [
        "id", "proposal_id", "amount_usd", "payee_account_id", "ledger", "status", "approved_by",
        "deal_id", "milestone_id"]
    assert db.AUDIT_SCHEMA["required"] == ["id", "ts", "deal_id", "step", "actor", "type", "payload"]


def test_the_validators_ask_for_required_fields_and_types_and_nothing_stricter():
    for schema in (db.LEDGER_SCHEMA, db.AUDIT_SCHEMA):
        assert set(schema) == {"bsonType", "required", "properties"}  # no additionalProperties
        assert set(schema["properties"]) == set(schema["required"])
        assert all(set(rule) == {"bsonType"} for rule in schema["properties"].values())
    assert db.LEDGER_SCHEMA["properties"]["amount_usd"] == {"bsonType": ["int", "long"]}


def test_a_collection_that_already_exists_gets_its_validator_with_collmod():
    database = DbRecorder(existing={"ledger"})
    mongo_store_on(database)._ensure_validators()

    assert [call[:2] for call in database.calls] == [
        ("create_collection", "ledger"), ("collMod", "ledger"), ("create_collection", "audit")]
    assert database.calls[1] == ("collMod", "ledger",
                                 {"validator": {"$jsonSchema": db.LEDGER_SCHEMA}})


def test_a_failed_validator_is_logged_by_type_only_and_does_not_raise(caplog):
    database = DbRecorder(error=RuntimeError("mongodb+srv://user:secret@host"))
    mongo_store_on(database)._ensure_validators()

    assert [call[:2] for call in database.calls] == [  # the second one is still tried
        ("create_collection", "ledger"), ("create_collection", "audit")]
    assert "RuntimeError" in caplog.text and "secret" not in caplog.text


def test_clear_sets_the_validators_again_and_then_the_index():
    class Client:
        def drop_database(self, name):
            database.calls.append(("drop_database", name))

    database = DbRecorder()
    store = mongo_store_on(database)
    store._client, store.name = Client(), "veritas_test"
    store.clear()

    assert [call[:2] for call in database.calls] == [
        ("drop_database", "veritas_test"), ("create_collection", "ledger"),
        ("create_collection", "audit"), ("create_index", "ledger")]


def store_whose_insert_raises(error):
    class Collection:
        def insert_one(self, doc):
            raise error

    return mongo_store_on({"ledger": Collection()})


def test_a_document_the_validator_refuses_is_an_invalid_error():
    store = store_whose_insert_raises(WriteError("Document failed validation", 121))
    with pytest.raises(db.Invalid):
        store.insert("ledger", {"id": "pay_1"})


def test_a_duplicate_key_is_still_a_duplicate_and_other_write_errors_pass_through():
    with pytest.raises(db.Duplicate):
        store_whose_insert_raises(DuplicateKeyError("E11000 duplicate key", 11000)).insert(
            "ledger", {"id": "pay_1"})
    with pytest.raises(WriteError) as raised:
        store_whose_insert_raises(WriteError("something else", 2)).insert("ledger", {"id": "pay_1"})
    assert raised.type is WriteError


PYTHON_TYPES = {"string": str, "int": int, "long": int, "object": dict}


def broken_rules(doc: dict, schema: dict) -> list[str]:
    """What MongoDB would refuse in this document: fields missing or of another type."""
    broken = [f"{field} is missing" for field in schema["required"] if field not in doc]
    for field, rule in schema["properties"].items():
        if field not in doc:
            continue
        names = rule["bsonType"] if isinstance(rule["bsonType"], list) else [rule["bsonType"]]
        value = doc[field]
        if isinstance(value, bool) or not isinstance(value, tuple(PYTHON_TYPES[n] for n in names)):
            broken.append(f"{field} is a {type(value).__name__}, not a {' or '.join(names)}")
    return broken


def test_the_checker_itself_sees_a_missing_field_and_a_wrong_type():
    row = {field: "x" for field in db.LEDGER_SCHEMA["required"]} | {"amount_usd": 200_000}
    assert broken_rules(row, db.LEDGER_SCHEMA) == []
    assert broken_rules({**row, "amount_usd": 200_000.0}, db.LEDGER_SCHEMA) == [
        "amount_usd is a float, not a int or long"]
    assert broken_rules({**row, "amount_usd": True}, db.LEDGER_SCHEMA) == [
        "amount_usd is a bool, not a int or long"]
    del row["deal_id"]
    assert broken_rules(row, db.LEDGER_SCHEMA) == ["deal_id is missing"]


def test_the_ledger_row_the_app_writes_passes_the_ledger_validator(monkeypatch):
    store = db.MemoryStore()
    monkeypatch.setattr(db, "_store", store)
    terms = load_terms("deal_001")
    proposal = engine.proposals(terms, [{"milestone_id": "m1", "verdict": "confirmed"}])[0]
    payout = {"id": "pay_" + uuid4().hex[:12], "proposal_id": proposal["id"],  # as approve() does
              "amount_usd": proposal["amount_usd"],
              "payee_account_id": proposal["payee_account_id"], "ledger": "sandbox",
              "status": "sent", "approved_by": "investor_001"}
    ledger.record(payout, terms["deal_id"], proposal["milestone_id"])

    (row,) = store.find("ledger")
    assert broken_rules(row, db.LEDGER_SCHEMA) == []
    assert set(row) == set(db.LEDGER_SCHEMA["required"])  # the schema names every field written


def test_the_audit_events_the_app_writes_pass_the_audit_validator(monkeypatch):
    store = db.MemoryStore()
    monkeypatch.setattr(db, "_store", store)
    audit.append("deal_001", "human:investor", "payout_approved", {"proposal_id": "prop_1"})
    audit.append("deal_001", "gate", "gate_checked")  # no payload: stored as an empty object

    events = store.find("audit")
    assert len(events) == 2
    for event in events:
        assert broken_rules(event, db.AUDIT_SCHEMA) == []
        assert set(event) == set(db.AUDIT_SCHEMA["required"])
