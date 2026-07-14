from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Body, Depends, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from . import __version__
from .auth import TokenAuth
from .config import base_url, dataset_root, repo_root
from .lance_service import LanceService
from .card_plane import LanceCardPlane
from .overwind_client import OverwindCardSubscriber
from .models import DatasetCreate, JsonlIngest, MarkdownFolderIngest, RecordsAppend, VectorSearch

auth = TokenAuth()
service = LanceService()
card_plane = LanceCardPlane(dataset_root())
overwind_cards = OverwindCardSubscriber(card_plane)

app = FastAPI(title="Hapa Lance Node", version=__version__)


@app.get("/", response_class=HTMLResponse)
async def root():
    ui_path = repo_root() / "web" / "index.html"
    if ui_path.exists():
        return ui_path.read_text(encoding="utf-8")
    return "<h1>Hapa Lance Node</h1><p>UI not found.</p>"


@app.get("/health")
async def health():
    datasets = service.list_datasets()
    return {
        "status": "healthy",
        "ok": True,
        "node_id": "hapa-lance-node",
        "service_type": "lance_projection",
        "version": __version__,
        "dataset_count": len(datasets),
        "dataset_root": str(dataset_root()),
        "time": datetime.utcnow().isoformat() + "Z",
    }


def capabilities_payload():
    return {
        "node_id": "hapa-lance-node",
        "service_type": "lance_projection",
        "api_version": "v1",
        "version": __version__,
        "base_url": base_url(),
        "auth_required": True,
        "storage": {
            "format": "Lance",
            "python_package": "pylance",
            "dataset_root": str(dataset_root()),
        },
        "supported_operations": [
            "list_datasets",
            "create_dataset",
            "append_records",
            "ingest_jsonl",
            "ingest_markdown_folder",
            "inspect_dataset",
            "text_scan",
            "local_text_embedding",
            "vector_search",
            "delete_dataset",
            "card_event_publish",
            "overwind_delta_consume",
            "overwind_snapshot_delta_pull",
            "card_plane_rebuild",
            "card_plane_status",
        ],
        "future_lanes": [
            "hybrid_search",
            "card_embedding_projection",
            "production_embedding_model",
        ],
        "hapa_truth_role": "local_projection_index",
    }


@app.get("/capabilities")
@app.get("/v1/capabilities")
async def capabilities(_ok: bool = Depends(auth.verify)):
    return capabilities_payload()


@app.get("/v1/datasets")
async def list_datasets(_ok: bool = Depends(auth.verify)):
    return {"datasets": [info.model_dump() for info in service.list_datasets()]}


@app.post("/v1/datasets")
async def create_dataset(payload: DatasetCreate, _ok: bool = Depends(auth.verify)):
    try:
        if not payload.records:
            raise ValueError("create requires at least one record")
        info = service.write_records(payload.name, payload.records, mode=payload.mode)
        return info.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/v1/datasets/{name}")
async def inspect_dataset(name: str, sample_rows: int = Query(5, ge=0, le=100), _ok: bool = Depends(auth.verify)):
    info = service.inspect(name, sample_rows=sample_rows)
    if not info.exists:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {name}")
    return info.model_dump()


@app.delete("/v1/datasets/{name}")
async def delete_dataset(name: str, _ok: bool = Depends(auth.verify)):
    try:
        return {"deleted": service.delete(name), "name": name}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/v1/card-plane/status")
async def card_plane_status(_ok: bool = Depends(auth.verify)):
    return {**card_plane.status("hapa-lance-node"), "truth_state": "overwind-acknowledged" if card_plane.status("hapa-lance-node")["source_watermark"] else "local-stale", "freshness_slo_seconds": 60, "fallback_policy": {"mode": "explicit_local_projection", "bounded": True, "reversible": True, "max_stale_seconds": 3600}}


@app.get("/v1/card-plane/current")
async def card_plane_current(_ok: bool = Depends(auth.verify)):
    return {"cards": card_plane.current_rows(), **card_plane.status("hapa-lance-node")}


@app.post("/v1/card-plane/origin")
async def card_plane_publish(payload: Dict[str, Any] = Body(...), _ok: bool = Depends(auth.verify)):
    try:
        return card_plane.publish(str(payload["local_id"]), dict(payload["card"]), str(payload.get("occurred_at") or datetime.utcnow().isoformat() + "Z"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/card-plane/deltas")
async def card_plane_deltas(payload: Dict[str, Any] = Body(default={}), _ok: bool = Depends(auth.verify)):
    try:
        events = list(payload.get("events") or [])
        return card_plane.consume(events, str(payload.get("subscriber_id") or "hapa-lance-node")) if events else overwind_cards.sync()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/card-plane/rebuild")
async def card_plane_rebuild(payload: Dict[str, Any] = Body(default={}), _ok: bool = Depends(auth.verify)):
    try:
        events = list(payload.get("events") or [])
        return card_plane.rebuild(events, str(payload.get("subscriber_id") or "hapa-lance-node")) if events else overwind_cards.rebuild()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/datasets/{name}/records")
async def append_records(name: str, payload: RecordsAppend, mode: str = "append", _ok: bool = Depends(auth.verify)):
    try:
        info = service.write_records(name, payload.records, mode=mode)
        return info.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/ingest/jsonl")
async def ingest_jsonl(payload: JsonlIngest, _ok: bool = Depends(auth.verify)):
    try:
        return service.ingest_jsonl(
            payload.dataset,
            Path(payload.path).expanduser(),
            payload.mode,
            payload.limit,
            payload.embed_text,
            payload.text_field,
        ).model_dump()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/ingest/markdown-folder")
async def ingest_markdown_folder(payload: MarkdownFolderIngest, _ok: bool = Depends(auth.verify)):
    try:
        return service.ingest_markdown_folder(
            payload.dataset,
            Path(payload.path).expanduser(),
            payload.mode,
            payload.limit,
            payload.embed_text,
        ).model_dump()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/v1/datasets/{name}/search")
async def search_dataset(
    name: str,
    q: str,
    limit: int = Query(20, ge=1, le=200),
    columns: Optional[str] = None,
    _ok: bool = Depends(auth.verify),
):
    try:
        cols = [c.strip() for c in columns.split(",") if c.strip()] if columns else None
        return {"name": name, "query": q, "matches": service.search_text(name, q, cols, limit)}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/v1/datasets/{name}/vector-search")
async def vector_search_dataset(name: str, payload: VectorSearch, _ok: bool = Depends(auth.verify)):
    try:
        vector = payload.vector
        if vector is None:
            if not payload.query:
                raise ValueError("vector-search requires either vector or query")
            vector = service.embed_text(payload.query)
        return {
            "name": name,
            "query": payload.query,
            "vector_column": payload.vector_column,
            "matches": service.search_vector(name, vector, payload.vector_column, payload.limit),
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/v1/telemetry")
async def telemetry(_ok: bool = Depends(auth.verify)):
    datasets = service.list_datasets()
    return {
        "node_id": "hapa-lance-node",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "status": "online",
        "metrics": {
            "dataset_count": len(datasets),
            "total_rows": sum(d.rows for d in datasets),
        },
        "capabilities": capabilities_payload(),
    }
