from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .lance_service import LanceService

CARD_DATASETS = {"hapa_card_current", "hapa_card_events", "hapa_card_relationships", "hapa_card_embeddings", "hapa_card_checkpoints"}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode()).hexdigest()


def _b64(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


class LanceCardPlane:
    """Append-only Lance projection driven by canonical Overwind Card events."""

    def __init__(self, root: Path, origin_node: str = "hapa-lance-node"):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.lance = LanceService(root)
        self.origin_node = origin_node
        self.state = sqlite3.connect(root / "hapa-card-plane-state.sqlite3")
        self.state.row_factory = sqlite3.Row
        self.state.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS consumed_events(event_id TEXT PRIMARY KEY, ledger_position INTEGER NOT NULL, event_digest TEXT NOT NULL, consumed_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS subscriber_state(subscriber_id TEXT PRIMARY KEY, ledger_position INTEGER NOT NULL, event_id TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS origin_outbox(event_id TEXT PRIMARY KEY, origin_sequence INTEGER UNIQUE NOT NULL, card_id TEXT NOT NULL, revision INTEGER NOT NULL, event_json TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS origin_heads(card_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, event_id TEXT NOT NULL, event_digest TEXT NOT NULL);
        """)
        self.state.commit()

    def close(self):
        self.state.close()

    def _append(self, name: str, rows: List[Dict[str, Any]]):
        if rows:
            self.lance.write_records(name, rows, mode="append")
            uri=self.lance.dataset_uri(name)
            for item in [uri,*uri.rglob('*')]:
                try:os.chmod(item,0o700 if item.is_dir() else 0o600)
                except OSError:pass

    def consume(self, events: Iterable[Dict[str, Any]], subscriber_id: str = "lance-card-plane") -> Dict[str, Any]:
        accepted = duplicates = 0
        heads = {row["card_id"]: row for row in self.current_rows()}
        event_rows: List[Dict[str, Any]] = []
        current_rows: List[Dict[str, Any]] = []
        relationship_rows: List[Dict[str, Any]] = []
        embedding_rows: List[Dict[str, Any]] = []
        checkpoint_rows: List[Dict[str, Any]] = []
        consumed_rows = []
        for event in sorted(events, key=lambda e: int(e["ledger_position"])):
            event_id = event["event_id"]
            raw = event.get("event") or event.get("payload")
            position = int(event["ledger_position"])
            previous = self.state.execute(
                "SELECT ledger_position,event_digest FROM consumed_events WHERE event_id=?", (event_id,)
            ).fetchone()
            if previous:
                if previous["ledger_position"] != position or previous["event_digest"] != raw["digests"]["event"]:
                    raise ValueError("An existing event does not match the incoming cursor and digest")
                duplicates += 1
                continue
            card_id = raw["card_id"]
            revision = int(raw["revision"]["resulting"])
            event_type = raw["event_type"]
            body = raw.get("payload", {})
            card = body.get("card", {})
            private = str(raw.get("visibility") or card.get("visibility") or "fleet") == "private"
            prior = heads.get(card_id, {})
            head = {
                "card_id": card_id, "revision": revision, "ledger_position": position,
                "event_id": event_id, "event_digest": raw["digests"]["event"], "event_type": event_type,
                "tombstoned": event_type == "card.tombstoned", "title": "[private Card]" if private else card.get("title", prior.get("title", "")),
                "summary": "" if private else card.get("summary", prior.get("summary", "")), "origin_node": raw["origin"]["node"],
                "lineage_json": canonical_json({"causality": raw.get("causality"), "provenance": {"redacted":True} if private else card.get("provenance")}),
                "source_watermark": position,
            }
            event_row = {**head, "event_json": canonical_json({"redacted":True,"event_id":event_id,"event_digest":raw["digests"]["event"]}) if private else canonical_json(raw)}
            event_rows.append(event_row)
            current_rows.append(head)
            heads[card_id] = head
            if event_type == "card.relationship.appended":
                relationship_rows.append({
                    "relationship_id": body["relationship_id"], "relationship_type": body["relationship_type"],
                    "operation": body["operation"], "source_card_id": body["source_card_id"],
                    "target_card_id": body["target_card_id"], "event_id": event_id, "ledger_position": position,
                })
            text = " ".join(filter(None, [head["title"], head["summary"]]))
            if text and not private:
                vector = self.lance.embed_text(text)
                embedding_rows.append({"card_id": card_id, "revision": revision, "event_id": event_id,
                    "ledger_position": position, "embedding_model": "hapa-local-hash-v1", "embedding_dims": len(vector), "vector": vector})
            consumed_rows.append((event_id, position, raw["digests"]["event"]))
            checkpoint_rows.append({"subscriber_id": subscriber_id, "ledger_position": position, "event_id": event_id})
            accepted += 1
        self._append("hapa_card_events", event_rows)
        self._append("hapa_card_current", current_rows)
        self._append("hapa_card_relationships", relationship_rows)
        self._append("hapa_card_embeddings", embedding_rows)
        self._append("hapa_card_checkpoints", checkpoint_rows)
        if consumed_rows:
            last_event_id, last_position, _ = consumed_rows[-1]
            with self.state:
                self.state.executemany("INSERT INTO consumed_events(event_id,ledger_position,event_digest) VALUES(?,?,?)", consumed_rows)
                self.state.execute("INSERT INTO subscriber_state(subscriber_id,ledger_position,event_id) VALUES(?,?,?) ON CONFLICT(subscriber_id) DO UPDATE SET ledger_position=excluded.ledger_position,event_id=excluded.event_id,updated_at=CURRENT_TIMESTAMP", (subscriber_id, last_position, last_event_id))
        return {"ok": True, "accepted": accepted, "duplicates": duplicates, **self.status(subscriber_id)}

    def current_rows(self) -> List[Dict[str, Any]]:
        uri = self.lance.dataset_uri("hapa_card_current")
        if not uri.exists():
            return []
        rows = self.lance.inspect("hapa_card_current", sample_rows=0)
        import lance
        all_rows = lance.dataset(str(uri)).to_table().to_pylist()
        heads: Dict[str, Dict[str, Any]] = {}
        for row in all_rows:
            if row["card_id"] not in heads or int(row["revision"]) > int(heads[row["card_id"]]["revision"]):
                heads[row["card_id"]] = row
        return [heads[key] for key in sorted(heads)]

    def rebuild(self, events: Iterable[Dict[str, Any]], subscriber_id: str = "lance-card-plane") -> Dict[str, Any]:
        for name in CARD_DATASETS:
            uri = self.lance.dataset_uri(name)
            if uri.exists():
                shutil.rmtree(uri)
        with self.state:
            self.state.execute("DELETE FROM consumed_events")
            self.state.execute("DELETE FROM subscriber_state WHERE subscriber_id=?", (subscriber_id,))
        result = self.consume(events, subscriber_id)
        result["rebuild"] = True
        result["projection_digest"] = digest(self.current_rows())
        return result

    def status(self, subscriber_id: str = "lance-card-plane") -> Dict[str, Any]:
        row = self.state.execute("SELECT ledger_position,event_id FROM subscriber_state WHERE subscriber_id=?", (subscriber_id,)).fetchone()
        return {"subscriber_id": subscriber_id, "source_watermark": int(row["ledger_position"]) if row else 0,
                "last_event_id": row["event_id"] if row else None, "current_cards": len(self.current_rows()),
                "truth_role": "rebuildable_projection", "subscriber_truth": "overwind-postgres",
                "truth_state": "local-projection-unverified" if row else "local-stale"}

    def publish(self, local_id: str, card: Dict[str, Any], occurred_at: str) -> Dict[str, Any]:
        card_id = f"hapa-card:v1:{_b64(self.origin_node)}:{_b64(local_id)}"
        head = self.state.execute("SELECT * FROM origin_heads WHERE card_id=?", (card_id,)).fetchone()
        sequence = int(self.state.execute("SELECT coalesce(max(origin_sequence),0) FROM origin_outbox").fetchone()[0]) + 1
        revision = int(head["revision"]) + 1 if head else 1
        event_type = "card.created" if revision == 1 else "card.revised"
        envelope = {"schema":"hapa.card.envelope.v1","card_id":card_id,"identity":{"global_id":card_id,"origin_node":self.origin_node,"origin_local_id":local_id,"aliases":[]},
            "card_type":str(card.get("card_type") or "lance_record"),"title":str(card.get("title") or local_id),"summary":str(card.get("summary") or ""),
            "owner":str(card.get("owner") or self.origin_node),"actor":self.origin_node,"truth":{"state":"origin-acknowledged","record_owner":self.origin_node},
            "visibility":"fleet","revision":{"number":revision,"event_id":None},"provenance":{"created_by_node":self.origin_node,"source_schema":"hapa.lance.card.v1","source_ref":f"lance://{local_id}"},
            "timestamps":{"origin_created_at":occurred_at,"origin_updated_at":occurred_at,"acknowledged_at":occurred_at},"content":{"authoritative":card,"digest":digest(card)},"projections":{},"derived":{}}
        body={"card":envelope}; content_digest=digest(body)
        suffix=hashlib.sha256(canonical_json([self.origin_node,sequence,card_id,event_type,content_digest]).encode()).hexdigest()[:24]
        event_id=f"hapa-card-event:v1:{_b64(self.origin_node)}:{sequence:020d}:{suffix}"
        event={"schema":"hapa.card.event.v1","event_id":event_id,"event_type":event_type,"card_id":card_id,"origin":{"node":self.origin_node,"sequence":sequence},
            "causality":{"correlation_id":f"lance:{local_id}","causation_id":head["event_id"] if head else None,"lamport":sequence},"actor":{"id":self.origin_node,"type":"service"},
            "revision":{"expected":revision-1,"resulting":revision},"digests":{"previous_event":head["event_digest"] if head else None,"content":content_digest,"event":None},
            "occurred_at":occurred_at,"received_at":occurred_at,"visibility":"fleet","payload":body}
        unsigned=json.loads(canonical_json(event)); unsigned["digests"].pop("event"); event["digests"]["event"]=digest(unsigned)
        with self.state:
            self.state.execute("INSERT INTO origin_outbox(event_id,origin_sequence,card_id,revision,event_json) VALUES(?,?,?,?,?)",(event_id,sequence,card_id,revision,canonical_json(event)))
            self.state.execute("INSERT INTO origin_heads(card_id,revision,event_id,event_digest) VALUES(?,?,?,?) ON CONFLICT(card_id) DO UPDATE SET revision=excluded.revision,event_id=excluded.event_id,event_digest=excluded.event_digest",(card_id,revision,event_id,event["digests"]["event"]))
        return {"ok":True,"outcome":"committed_pending_ack","origin_cursor":sequence,"event":event}
