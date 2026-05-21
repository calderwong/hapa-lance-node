import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

from .auth import TokenAuth
from .config import base_url, host, port, repo_root


def token() -> str:
    return TokenAuth().get_token()


def headers() -> Dict[str, str]:
    return {"Authorization": f"Bearer {token()}", "Content-Type": "application/json"}


def print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def request(method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Any:
    with httpx.Client(timeout=30.0) as client:
        res = client.request(method, f"{base_url()}{path}", headers=headers(), json=body)
        try:
            data = res.json()
        except Exception:
            data = {"text": res.text}
        if res.status_code >= 400:
            raise SystemExit(f"{res.status_code}: {data}")
        return data


def start(_args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("hapa_lance_node.app:app", host=host(), port=port(), reload=False)
    return 0


def health(_args: argparse.Namespace) -> int:
    with httpx.Client(timeout=5.0) as client:
        print_json(client.get(f"{base_url()}/health").json())
    return 0


def capabilities(_args: argparse.Namespace) -> int:
    print_json(request("GET", "/v1/capabilities"))
    return 0


def list_datasets(_args: argparse.Namespace) -> int:
    print_json(request("GET", "/v1/datasets"))
    return 0


def parse_record(text: str) -> Dict[str, Any]:
    if text.startswith("@"):
        return json.loads(Path(text[1:]).expanduser().read_text(encoding="utf-8"))
    return json.loads(text)


def create(args: argparse.Namespace) -> int:
    print_json(request("POST", "/v1/datasets", {
        "name": args.name,
        "mode": "overwrite" if args.overwrite else "create",
        "records": [parse_record(args.record)],
    }))
    return 0


def append(args: argparse.Namespace) -> int:
    print_json(request("POST", f"/v1/datasets/{args.name}/records", {
        "records": [parse_record(args.record)],
    }))
    return 0


def inspect(args: argparse.Namespace) -> int:
    print_json(request("GET", f"/v1/datasets/{args.name}?sample_rows={args.sample_rows}"))
    return 0


def delete(args: argparse.Namespace) -> int:
    print_json(request("DELETE", f"/v1/datasets/{args.name}"))
    return 0


def search(args: argparse.Namespace) -> int:
    print_json(request("GET", f"/v1/datasets/{args.name}/search?q={args.query}&limit={args.limit}"))
    return 0


def vector_search(args: argparse.Namespace) -> int:
    body: Dict[str, Any] = {
        "query": args.query,
        "vector_column": args.vector_column,
        "limit": args.limit,
    }
    if args.vector:
        body["vector"] = json.loads(args.vector)
    print_json(request("POST", f"/v1/datasets/{args.name}/vector-search", body))
    return 0


def ingest_jsonl(args: argparse.Namespace) -> int:
    print_json(request("POST", "/v1/ingest/jsonl", {
        "dataset": args.name,
        "path": str(Path(args.path).expanduser()),
        "mode": args.mode,
        "limit": args.limit,
        "embed_text": args.embed,
        "text_field": args.text_field,
    }))
    return 0


def ingest_markdown(args: argparse.Namespace) -> int:
    print_json(request("POST", "/v1/ingest/markdown-folder", {
        "dataset": args.name,
        "path": str(Path(args.path).expanduser()),
        "mode": args.mode,
        "limit": args.limit,
        "embed_text": args.embed,
    }))
    return 0


def show_token(_args: argparse.Namespace) -> int:
    print(token())
    return 0


def self_test(_args: argparse.Namespace) -> int:
    from .self_test import run

    return run()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="hapa-lance", description="Hapa Lance Node CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("start").set_defaults(func=start)
    sub.add_parser("health").set_defaults(func=health)
    sub.add_parser("capabilities").set_defaults(func=capabilities)
    sub.add_parser("list").set_defaults(func=list_datasets)
    sub.add_parser("token").set_defaults(func=show_token)
    sub.add_parser("self-test").set_defaults(func=self_test)

    p = sub.add_parser("create")
    p.add_argument("name")
    p.add_argument("--record", required=True)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(func=create)

    p = sub.add_parser("append")
    p.add_argument("name")
    p.add_argument("--record", required=True)
    p.set_defaults(func=append)

    p = sub.add_parser("inspect")
    p.add_argument("name")
    p.add_argument("--sample-rows", type=int, default=5)
    p.set_defaults(func=inspect)

    p = sub.add_parser("delete")
    p.add_argument("name")
    p.set_defaults(func=delete)

    p = sub.add_parser("search")
    p.add_argument("name")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=search)

    p = sub.add_parser("vector-search")
    p.add_argument("name")
    p.add_argument("query", nargs="?")
    p.add_argument("--vector")
    p.add_argument("--vector-column", default="vector")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=vector_search)

    p = sub.add_parser("ingest-jsonl")
    p.add_argument("name")
    p.add_argument("path")
    p.add_argument("--mode", default="append")
    p.add_argument("--limit", type=int)
    p.add_argument("--embed", action="store_true")
    p.add_argument("--text-field", default="text")
    p.set_defaults(func=ingest_jsonl)

    p = sub.add_parser("ingest-markdown")
    p.add_argument("name")
    p.add_argument("path")
    p.add_argument("--mode", default="append")
    p.add_argument("--limit", type=int)
    p.add_argument("--embed", action="store_true")
    p.set_defaults(func=ingest_markdown)

    args = parser.parse_args(argv)
    return args.func(args)
