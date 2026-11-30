from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .card_plane import LanceCardPlane


class OverwindCardSubscriber:
    """Authenticated snapshot/delta client for the rebuildable Lance Card projection."""

    def __init__(self, plane: LanceCardPlane, base_url: Optional[str] = None, token: Optional[str] = None,
                 subscriber_id: str = "hapa-lance-node"):
        self.plane = plane
        self.base_url = (base_url or os.environ.get("HAPA_OVERWIND_URL") or "http://127.0.0.1:8788").rstrip("/")
        token_files = [Path(os.environ["HAPA_OVERWIND_TOKEN_FILE"])] if os.environ.get("HAPA_OVERWIND_TOKEN_FILE") else []
        token_files += [Path.home()/".hapa-overwind"/"identities"/"hapa-lance-node.token",Path.home()/".hapa-overwind"/".node_token"]
        discovered = next((p.read_text().strip() for p in token_files if p.exists() and p.read_text().strip()), "")
        self.token = token if token is not None else (os.environ.get("HAPA_LANCE_OVERWIND_TOKEN") or os.environ.get("HAPA_OVERWIND_TOKEN") or discovered)
        self.subscriber_id = subscriber_id

    def request(self, path: str, method: str = "GET", body: Dict[str, Any] | None = None) -> Dict[str, Any]:
        headers = {"Accept": "application/json", "Content-Type": "application/json", "X-Hapa-Origin-Node": "hapa-lance-node"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        raw = json.dumps(body).encode() if body is not None else None
        with urlopen(Request(f"{self.base_url}{path}", data=raw, headers=headers, method=method), timeout=60) as response:
            return json.loads(response.read())

    def register(self) -> Dict[str, Any]:
        return self.request("/v1/cards/subscriptions/register", "POST", {
            "subscriber_id": self.subscriber_id,
            "max_batch": 500,
            "backpressure_threshold": 5000,
            "config": {"consumer": "hapa-lance-node", "projection": "lance-vector-columnar", "freshness_slo_seconds": 60}
        })

    def acknowledged_cursor(self) -> int:
        query = urlencode({"subscriber_id": self.subscriber_id})
        status = self.request(f"/v1/cards/subscriptions/status?{query}")
        cursor, head = status.get("cursor"), status.get("head")
        if (status.get("ok") is not True or status.get("schema") != "hapa.card.subscription.v1"
                or status.get("subscriber_id") != self.subscriber_id
                or status.get("replay_authority") != "postgres"
                or type(cursor) is not int or type(head) is not int or not 0 <= cursor <= head):
            raise ValueError("Invalid Overwind subscriber checkpoint")
        return cursor

    def deltas(self, after: int) -> Tuple[List[Dict[str, Any]], int]:
        items: List[Dict[str, Any]] = []
        head = after
        while True:
            query = urlencode({"subscriber_id": self.subscriber_id, "after": after, "limit": 500})
            page = self.request(f"/v1/cards/subscriptions/deltas?{query}")
            head = int(page.get("head") or head)
            batch = page.get("items") or []
            for item in batch:
                items.append({**item, "ledger_position": int(item["cursor"])})
            if batch:
                after = int(batch[-1]["cursor"])
            if not page.get("has_more") or not batch:
                break
        return items, head

    def acknowledge(self, items: List[Dict[str, Any]], projection: Dict[str, Any]) -> bool:
        if not items:
            return False
        tail = items[-1]
        cursor = int(tail["ledger_position"])
        if projection["source_watermark"] != cursor or projection["last_event_id"] != tail["event_id"]:
            raise ValueError("Overwind batch tail does not match the local projection")
        receipt = self.request("/v1/cards/subscriptions/ack", "POST", {
            "subscriber_id": self.subscriber_id,
            "cursor": cursor,
            "event_id": tail["event_id"]
        })
        if (receipt.get("ok") is not True or receipt.get("schema") != "hapa.card.subscription.v1"
                or receipt.get("subscriber_id") != self.subscriber_id
                or type(receipt.get("acknowledged_cursor")) is not int
                or receipt["acknowledged_cursor"] != cursor):
            raise ValueError("Overwind acknowledgement does not match the projected batch")
        return True

    def rebuild(self) -> Dict[str, Any]:
        self.register()
        items, head = self.deltas(0)
        result = self.plane.rebuild(items, self.subscriber_id)
        acknowledged = self.acknowledge(items, result)
        return {**result, "head": head, "lag": max(0, head - int(result["source_watermark"])),
                "truth_state": "overwind-acknowledged" if acknowledged else result["truth_state"], "fallback_policy": {"mode": "explicit_local_projection", "bounded": True, "reversible": True, "max_stale_seconds": 3600}}

    def sync(self) -> Dict[str, Any]:
        self.register()
        after = self.acknowledged_cursor()
        local = self.plane.status(self.subscriber_id)
        if after > local["source_watermark"]:
            raise ValueError("Overwind checkpoint is ahead of the local projection; rebuild required")
        items, head = self.deltas(after)
        result = self.plane.consume(items, self.subscriber_id)
        acknowledged = self.acknowledge(items, result)
        return {**result, "head": head, "lag": max(0, head - int(result["source_watermark"])),
                "truth_state": "overwind-acknowledged" if acknowledged else result["truth_state"], "fallback_policy": {"mode": "explicit_local_projection", "bounded": True, "reversible": True, "max_stale_seconds": 3600}}
