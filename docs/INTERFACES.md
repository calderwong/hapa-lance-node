# Hapa Lance Node Interface Contract

Loopback FastAPI projection service at `127.0.0.1:8741`. Public `GET /health`; bearer-authenticated capabilities and `/v1/*` dataset/search/telemetry operations. UI: `web/index.html` served by the node.

CLI: `python3 -m hapa_lance_node` provides `token`, `start`, `health`, `capabilities`, `list`, `create`, `append`, `inspect`, `search`, `vector-search`, `ingest-jsonl`, and `ingest-markdown`. It projects knowledge and must not be treated as canonical source ownership.

Verify with `python3 -m pytest tests` and `python3 -m hapa_lance_node self-test`; the self-test creates temporary local datasets.
