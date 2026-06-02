# CAMPFIRE: Hapa Lance Node

Campfire purpose: keep the node's relationship context easy for humans and agents to recover before they run or change it.

## One-line role

Hapa Lance Node is a local Lance projection/index node for Hapa artifacts: fast rows, schemas, samples, exact text search, and vector-search scaffolding over generated local datasets.

## Verified from code

- Runtime: Python FastAPI app in `hapa_lance_node/app.py`, launched by `python -m hapa_lance_node start`.
- UI: `web/index.html`, served by `GET /`.
- CLI: `hapa_lance_node/cli.py`, invoked as `python -m hapa_lance_node <command>`.
- Storage: Lance datasets under `HAPA_LANCE_DATASET_ROOT` or `./data/datasets`.
- Auth: bearer token from `HAPA_LANCE_TOKEN` or `.node_token`; authenticated routes use FastAPI HTTP bearer auth.
- Default port: `127.0.0.1:8741` via `HAPA_LANCE_HOST` / `HAPA_LANCE_PORT`.
- Tests: `tests/test_lance_service.py`; smoke: `python -m hapa_lance_node self-test`.

## Hapa relationship map

- Wiki / Lore Node: canonical human-readable meaning and Obsidian wikilinks.
- Lance Node: generated local projection datasets for retrieval, inspection, and agent workflows.
- Future append-only log / Hypercore lane: likely lineage and network truth.
- Cards: candidate record shape for local dataset rows and retrieval units.

## Connection opportunity

A human or AI can ingest a folder of Hapa wiki markdown, inspect rows and schemas, then search by text or vector without rewriting the source notes. This creates a shared diagnostic surface: the same dataset can be discussed by humans, Hapa agents, and tooling.

## Pain signals to watch

- Generated Lance datasets can look authoritative even though they are projections.
- Local token files are easy to leak if committed.
- Hash embeddings make vector-search demos work but do not carry strong semantic quality.
- The UI needs manual token paste before authenticated calls.

## Ritual before changing runtime behavior

1. Read `README.md`, `hapa_lance_node/app.py`, `hapa_lance_node/lance_service.py`, and `tests/test_lance_service.py`.
2. Run `python -m pytest tests`.
3. If API or auth behavior changed, run `python -m hapa_lance_node self-test`.
4. Update `README.md` and this campfire if commands, ports, auth, data paths, or Hapa role change.
5. Update the global wiki note: `${HAPA_SYSTEM_ROOT}/canon/wiki/hapa-worldbuilding-wiki/SOURCE/Nodes/Existing/hapa-lance-node.md`.

## License / attribution

Project-level license is MIT under Hapa.ai / Calder Wong. Contributors may opt into Bananas work-contribution tracking for attribution; Bananas is optional attribution metadata and does not replace MIT licensing or third-party notices.
