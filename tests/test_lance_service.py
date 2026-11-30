from pathlib import Path
import json

from hapa_lance_node.lance_service import LanceService
from hapa_lance_node.card_plane import LanceCardPlane, digest
import pytest


def test_write_append_inspect_and_search(tmp_path: Path):
    svc = LanceService(tmp_path)
    info = svc.write_records("cards", [{"id": "a", "text": "hello Hapa"}], mode="overwrite")
    assert info.exists
    assert info.rows == 1

    info = svc.write_records("cards", [{"id": "b", "text": "hello Lance"}])
    assert info.rows == 2

    matches = svc.search_text("cards", "lance")
    assert len(matches) == 1
    assert matches[0]["id"] == "b"


def test_ingest_markdown_folder(tmp_path: Path):
    folder = tmp_path / "wiki"
    folder.mkdir()
    (folder / "Page.md").write_text("# Page Title\n\nBody text", encoding="utf-8")

    svc = LanceService(tmp_path / "datasets")
    info = svc.ingest_markdown_folder("wiki", folder, mode="overwrite")
    assert info.rows == 1
    assert info.sample[0]["title"] == "Page Title"


def test_local_embeddings_and_vector_search(tmp_path: Path):
    svc = LanceService(tmp_path)
    records = svc.add_text_embeddings([
        {"id": "wormhole", "text": "wormhole canon cards ingestion"},
        {"id": "architect", "text": "blue architect operations"},
    ])
    info = svc.write_records("embedded-cards", records, mode="overwrite")
    assert info.rows == 2
    assert any(field["name"] == "vector" and "fixed_size_list" in field["type"] for field in info.fields)

    matches = svc.search_vector("embedded-cards", svc.embed_text("canon wormhole"), limit=1)
    assert matches[0]["id"] == "wormhole"
    assert "_distance" in matches[0]


def test_card_plane_producer_subscriber_and_rebuild_parity(tmp_path: Path):
    plane = LanceCardPlane(tmp_path / "datasets")
    created = plane.publish("local-1", {"title": "Lance Card", "summary": "vector lineage"}, "2026-07-11T00:00:00Z")
    revised = plane.publish("local-1", {"title": "Lance Card v2", "summary": "vector lineage revised"}, "2026-07-11T00:01:00Z")
    assert created["origin_cursor"] == 1 and revised["origin_cursor"] == 2
    events = [
        {"ledger_position": 1, "event_id": created["event"]["event_id"], "event": created["event"]},
        {"ledger_position": 2, "event_id": revised["event"]["event_id"], "event": revised["event"]},
    ]
    relationship = json.loads(json.dumps(revised["event"]))
    relationship.update(event_id="relationship-fixture", event_type="card.relationship.appended")
    relationship["revision"] = {"expected": 2, "resulting": 3}
    relationship["payload"] = {"relationship_id":"rel-1","relationship_type":"related_to","operation":"add",
        "source_card_id":relationship["card_id"],"target_card_id":"hapa-card:v1:dGFyZ2V0:Y2FyZA"}
    relationship["digests"]["event"] = digest(relationship)
    tombstone = json.loads(json.dumps(relationship))
    tombstone.update(event_id="tombstone-fixture", event_type="card.tombstoned")
    tombstone["revision"] = {"expected": 3, "resulting": 4}; tombstone["payload"] = {"reason":"fixture"}
    tombstone["digests"]["event"] = digest(tombstone)
    events += [{"ledger_position":3,"event_id":relationship["event_id"],"event":relationship},
               {"ledger_position":4,"event_id":tombstone["event_id"],"event":tombstone}]
    first = plane.consume(events)
    assert first["accepted"] == 4 and first["source_watermark"] == 4
    assert first["truth_state"] == "local-projection-unverified"
    duplicate = plane.consume(events)
    assert duplicate["accepted"] == 0 and duplicate["duplicates"] == 4
    before = digest(plane.current_rows())
    assert plane.current_rows()[0]["revision"] == 4 and plane.current_rows()[0]["tombstoned"] is True
    assert plane.lance.inspect("hapa_card_events").rows == 4
    assert plane.lance.inspect("hapa_card_relationships").rows == 1
    embeddings = plane.lance.inspect("hapa_card_embeddings")
    assert embeddings.rows >= 2 and any(field["name"] == "embedding_model" for field in embeddings.fields)
    rebuilt = plane.rebuild(events)
    assert rebuilt["projection_digest"] == before and rebuilt["source_watermark"] == 4
    with pytest.raises(ValueError):
        plane.lance.write_records("hapa_card_events", [{"id":"bad"}], mode="overwrite")
    with pytest.raises(ValueError):
        plane.lance.delete("hapa_card_current")
    plane.close()

def test_overwind_acknowledgement_requires_batch_and_receipt_binding():
    from hapa_lance_node.overwind_client import OverwindCardSubscriber

    class FixtureSubscriber(OverwindCardSubscriber):
        subscriber_id = "fixture"
        receipt = {"ok": True, "schema": "hapa.card.subscription.v1",
                   "subscriber_id": "fixture", "acknowledged_cursor": 4}

        def request(self, path, method, body):
            assert (path, method) == ("/v1/cards/subscriptions/ack", "POST")
            assert body == {"subscriber_id": "fixture", "cursor": 4, "event_id": "tail"}
            return self.receipt

    consumer = FixtureSubscriber.__new__(FixtureSubscriber)
    projection = {"source_watermark": 4, "last_event_id": "tail"}
    items = [{"ledger_position": 4, "event_id": "tail"}]
    assert not consumer.acknowledge([], projection)
    assert consumer.acknowledge(items, projection)
    with pytest.raises(ValueError, match="local projection"):
        consumer.acknowledge(items, {**projection, "last_event_id": "other"})
    consumer.receipt = {**consumer.receipt, "acknowledged_cursor": 5}
    with pytest.raises(ValueError, match="projected batch"):
        consumer.acknowledge(items, projection)

def test_sync_replays_from_overwind_checkpoint_after_ack_failure():
    from hapa_lance_node.overwind_client import OverwindCardSubscriber

    class Projection:
        watermark = 0

        def status(self, subscriber_id):
            assert subscriber_id == "fixture"
            return {"source_watermark": self.watermark,
                    "last_event_id": "tail" if self.watermark else None,
                    "truth_state": "local-projection-unverified" if self.watermark else "local-stale"}

        def consume(self, items, subscriber_id):
            assert items == [{"ledger_position": 1, "event_id": "tail"}]
            duplicates = self.watermark
            self.watermark = 1
            return {"duplicates": duplicates, **self.status(subscriber_id)}

    class FixtureSubscriber(OverwindCardSubscriber):
        subscriber_id = "fixture"
        fail_ack = True
        remote_cursor = 0

        def register(self):
            pass

        def deltas(self, after):
            assert after == 0
            return [{"ledger_position": 1, "event_id": "tail"}], 1

        def request(self, path, method="GET", body=None):
            if method == "GET":
                assert path == "/v1/cards/subscriptions/status?subscriber_id=fixture"
                return {"ok": True, "schema": "hapa.card.subscription.v1",
                        "subscriber_id": "fixture", "cursor": self.remote_cursor, "head": 1,
                        "replay_authority": "postgres"}
            if self.fail_ack:
                raise OSError("fixture acknowledgement unavailable")
            return {"ok": True, "schema": "hapa.card.subscription.v1",
                    "subscriber_id": "fixture", "acknowledged_cursor": 1}

    subscriber = FixtureSubscriber.__new__(FixtureSubscriber)
    subscriber.plane = Projection()
    with pytest.raises(OSError, match="fixture acknowledgement unavailable"):
        subscriber.sync()
    assert subscriber.plane.watermark == 1
    subscriber.fail_ack = False
    recovered = subscriber.sync()
    assert recovered["duplicates"] == 1
    assert recovered["truth_state"] == "overwind-acknowledged"

    subscriber.remote_cursor = 1
    subscriber.plane.watermark = 0
    with pytest.raises(ValueError, match="rebuild required"):
        subscriber.sync()
