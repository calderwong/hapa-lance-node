# Hapa Lance Node

<!-- HAPA_ECOSYSTEM_CONTEXT_START -->
## Hapa ecosystem context

Unless this repository explicitly declares a narrower, evidence-backed maturity for a particular capability, treat its Hapa-facing work as **First Pass / Prototype Stage**. Interfaces and workflows may change. There is no general promise of stability, compatibility, uptime, production support, or fitness for a particular use. A label such as **Core** describes current ecosystem importance, not production readiness; a declared release, verified state, MVP, scaffold, or archive status applies only to the named surface and supporting evidence.

Use Hapa as an artist kit. Apps and nodes are work surfaces or specialized paints; Cards and Decks are reusable swatches, recipes, constraints, and remembered techniques; agents are paintbrushes that apply and combine them; Hapa protocols keep the canvas attributable, bounded, and reversible. Start from the closest existing app, Card, agent pattern, or protocol as a **jump-off point**, adapt that pre-existing wisdom to the new problem, verify the result, and preserve source ownership, custody, licenses, attribution, and lineage.

Calder welcomes **for-profit and nonprofit teams and organizations** to suggest a clearly attributed ecosystem presence, service integration, public-interest pilot, connector, Card/Deck, agent route, or future decentralized-commerce experiment. This is an open invitation to explore, not a promise of partnership, acceptance, compatibility, decentralization, funding, commerce capability, or commercial outcome. Canonical guidance: `$HAPA_FRONT_DOOR_ROOT/docs/ECOSYSTEM_STAGE_AND_PARTICIPATION.md` ([public copy](https://github.com/calderwong/hapa/blob/main/docs/ECOSYSTEM_STAGE_AND_PARTICIPATION.md)).
<!-- HAPA_ECOSYSTEM_CONTEXT_END -->

Universal Hapa Card Plane v1 is released. Lance is a small Card origin plus a rebuildable vector/columnar subscriber; Overwind Postgres—not Lance datasets—is acknowledged Card truth. Lance commits fixed-watermark snapshots/deltas before acknowledging its durable cursor. See `docs/OVERWIND_CARD_PLANE.md`.

Local, loopback-by-default Lance projection node for the Hapa ecosystem.

Hapa Lance Node wraps the Lance dataset format (`pylance`) with a small Python/FastAPI service, CLI, and browser UI. Its verified role is to turn local Hapa artifacts -- Cards, wiki markdown, JSONL records, multimodal rows, and embedding vectors -- into fast local Lance datasets for search and retrieval experiments.

## Ownership and upstream attribution

| Role | Source | What it owns |
| --- | --- | --- |
| Hapa Lance Node | This repository | Hapa ingestion, projection ownership rules, Card-plane adapter, auth, telemetry, UI/API/CLI, and deterministic local embeddings. |
| Upstream Lance | [lancedb/lance](https://github.com/lancedb/lance) | The Lance columnar/vector dataset format, `pylance` library, releases, and upstream performance/product claims. |

**Hapa relationship: Integrated.** Hapa owns the node and its Hapa data contracts, not the underlying Lance format or library.

It is a projection/index layer, not the source of truth for Hapa canon or memory. Canonical meaning should stay in the Hapa wiki / Lore Node, while lineage and network truth can live in append-only log layers. Lance datasets are the local, queryable working views.

**If you landed directly here:** For the full ecosystem map, quickstart, architecture, and glossary (including how Lance fits the broader picture and fleet view), visit the **Hapa front door** first: `$HAPA_DESKTOP_ROOT/hapa/README.md` (see especially the new `docs/NEW_AGENT_QUICKSTART.md` and `docs/ECOSYSTEM_ARCHITECTURE.md`).

## Hapa ecosystem role

Connection opportunity: this node gives humans and AI agents a shared local table/vector surface for exploring Hapa artifacts without mutating canon. Pain signal: raw markdown folders, JSON records, and future multimodal artifacts are hard to scan, sample, and retrieve consistently. Dao transition: Hapa artifacts move from scattered files into local projection datasets with schemas, counts, samples, exact text search, and vector search.

Verified capabilities from repository code:

- Store Lance datasets under `data/datasets/` by default.
- Create or overwrite datasets from JSON records.
- Append JSON records from API or CLI.
- Ingest JSONL files.
- Ingest Markdown folders, including the Hapa worldbuilding wiki.
- Inspect dataset schema, version count, row count, and sample rows.
- Run exact text scans over string columns.
- Add deterministic local text embeddings with `hapa-local-hash-v1` when no external embedding model is configured.
- Run Lance nearest-neighbor vector search over fixed-size `vector` columns.
- Publish canonical Lance-origin Card events and consume Overwind Card deltas into append-only current/history/relationship/embedding datasets with durable cursors.
- Serve a browser UI at `/` plus health, capabilities, telemetry, and authenticated `/v1/*` API routes.

Inferred ecosystem fit, not runtime truth: Hapa Lance Node is best treated as a local retrieval/projection bridge between the Hapa wiki, Cards, future Hypercore/log lineage, and local agent workflows that need fast row/vector access.

Global wiki note: `[[hapa-lance-node]]` in `${HAPA_SYSTEM_ROOT}/canon/wiki/hapa-worldbuilding-wiki/SOURCE/Nodes/Existing/hapa-lance-node.md`.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt

python -m hapa_lance_node start
```

Then open:

```bash
open http://127.0.0.1:8741
```

The bearer token is created on first use and persisted to `.node_token` unless `HAPA_LANCE_TOKEN` or `HAPA_LANCE_TOKEN_FILE` is set.

## Make targets

```bash
make install     # create .venv and install requirements
make start       # run the FastAPI/Uvicorn service
make test        # run unit tests with pytest
make self-test   # start service and exercise health/API/dataset/search/vector flow
```

## CLI

```bash
python -m hapa_lance_node token
python -m hapa_lance_node start
python -m hapa_lance_node health
python -m hapa_lance_node capabilities
python -m hapa_lance_node list
python -m hapa_lance_node create cards --record '{"id":"card-1","text":"hello Hapa"}'
python -m hapa_lance_node append cards --record '{"id":"card-2","text":"second"}'
python -m hapa_lance_node inspect cards
python -m hapa_lance_node search cards Hapa
python -m hapa_lance_node vector-search cards Hapa
python -m hapa_lance_node ingest-jsonl cards ./records.jsonl --mode overwrite --embed
python -m hapa_lance_node ingest-markdown wiki_sample ${HAPA_SYSTEM_ROOT}/canon/wiki/hapa-worldbuilding-wiki/SOURCE --limit 100 --embed
```

## API

Public:

- `GET /` -- browser UI from `web/index.html`
- `GET /health` -- unauthenticated health payload

Authenticated with `Authorization: Bearer <token>`:

- `GET /capabilities`
- `GET /v1/capabilities`
- `GET /v1/datasets`
- `POST /v1/datasets`
- `GET /v1/datasets/{name}`
- `DELETE /v1/datasets/{name}`
- `POST /v1/datasets/{name}/records`
- `POST /v1/ingest/jsonl`
- `POST /v1/ingest/markdown-folder`
- `GET /v1/datasets/{name}/search?q=...`
- `POST /v1/datasets/{name}/vector-search`
- `GET /v1/telemetry`
- `GET /v1/card-plane/status` and `/v1/card-plane/current`
- `POST /v1/card-plane/origin` -- append a Lance-origin create/revision to the durable local outbox.
- `POST /v1/card-plane/deltas` -- with supplied events, consume them idempotently; with an empty body, authenticate to Overwind and pull after the durable `hapa-lance-node` cursor.
- `POST /v1/card-plane/rebuild` -- with an empty body, register `hapa-lance-node`, pull the complete Overwind ledger, rebuild reserved projections, and acknowledge only after local commit.

## Configuration

Environment variables:

- `HAPA_LANCE_DATA_ROOT`: base data directory. Default: `./data` inside the repo.
- `HAPA_LANCE_DATASET_ROOT`: Lance dataset directory. Default: `./data/datasets`.
- `HAPA_LANCE_HOST`: bind host. Default: `127.0.0.1`.
- `HAPA_LANCE_PORT`: bind port. Default: `8741`.
- `HAPA_LANCE_TOKEN`: explicit bearer token. If set, no token file is needed.
- `HAPA_LANCE_TOKEN_FILE`: token file path. Default: `./.node_token`.
- `HAPA_OVERWIND_URL`: authoritative Card API. Default: `http://127.0.0.1:8788`.
- `HAPA_LANCE_OVERWIND_TOKEN`, `HAPA_OVERWIND_TOKEN`, or `HAPA_OVERWIND_TOKEN_FILE`: Overwind subscriber credential; the shared token file defaults to `~/.hapa-overwind/.node_token`.

Security posture: this service is loopback-by-default and uses a bearer token for `/v1/*`, `/capabilities`, and telemetry routes. Do not expose it to a network without adding stronger operational controls around token storage, TLS, and allowed origins.

## Data inputs and outputs

Inputs:

- JSON records from CLI/API.
- JSONL files, one object per line.
- Markdown folders such as `${HAPA_SYSTEM_ROOT}/canon/wiki/hapa-worldbuilding-wiki/SOURCE`.
- Optional numeric vector fields in records.

Outputs:

- Lance datasets at `data/datasets/<safe-name>.lance` by default.
- API/CLI JSON payloads containing dataset metadata, samples, search matches, vector matches, capabilities, and telemetry.
- A local token file at `.node_token` unless overridden.

`--embed` uses `hapa-local-hash-v1`, a deterministic local hash embedding that creates a valid Lance `vector` column without network calls or model downloads. It is good enough for smoke tests, demos, and wiring Hapa retrieval flows. Production semantic retrieval should swap in a real embedding model while keeping the same `vector` column contract.

## Development and verification

Cheap checks used by this repo:

```bash
python -m pytest tests
python -m hapa_lance_node self-test
```

The self-test starts the local service, checks `/health` and `/v1/capabilities`, creates/updates test Lance datasets, performs exact text search, performs vector search, checks telemetry, then shuts the service down.

## License and attribution

Project-level license: MIT under Hapa.ai / Calder Wong. See `LICENSE`.

Bananas attribution option: contributors may opt into Bananas work-contribution tracking for attribution and coordination. Bananas tracking is optional metadata for recognizing work; it does not replace the MIT project license or any third-party license notices. Preserve third-party notices from dependencies and generated artifacts when redistributing them.

## Current risks / boundaries

- Lance datasets in `data/datasets/` are generated local artifacts and should not be treated as canonical Hapa truth.
- Reserved `hapa_card_*` datasets reject generic overwrite/delete. Normal Card-plane operations append revisions, relationships, embeddings, checkpoints, and tombstones; only the authenticated rebuild route may replace these projections.
- `.node_token` is a local secret and should not be committed.
- The browser UI expects the operator to paste the local bearer token before calling authenticated dataset routes.
- Vector quality from `hapa-local-hash-v1` is only a deterministic wiring scaffold, not semantic retrieval quality.

<!-- HAPA-README-SCREENSHOT-2026-05-22 -->

## Screenshot

![hapa-lance-node UI screenshot](docs/assets/screenshots/readme-hapa-lance-node.png)

Hapa Lance Node local index/projection UI.


<!-- HAPA-README-QUALITY-PASS-2026-05-22 -->

## Hapa ecosystem context

<p>
  <img src="docs/assets/hapa-ecosystem-context/overview.jpg" alt="Hapa ecosystem context visual showing modular nodes, human and AI-agent interfaces, Hapa Cards, avatar-agents, Second Brain, and wiki enrichment loop" width="100%">
</p>

### Shared ecosystem pattern

Hapa is built as a constellation of modular nodes. Each node owns a focused capability, but participates in a shared protocol for provenance, handoff, cards, memory, and operations.

Every node is designed for both human operators and AI agents. The target contract is three surfaces: a UI for direct human review/control, an API for node-to-node and agent calls, and a CLI for scripted runs, audits, and handoffs. Individual repos may be at different maturity levels, but the public contract is that humans and agents can inspect, operate, and verify the node.

Hapa nodes power AI agents and avatar-agents that build new nodes and enhance existing ones. As work moves through the ecosystem, it is mined for utility, wisdom, and repeatable logic, then distilled into Hapa Cards: portable packets of skills, context, memories, and operational patterns.

Humans and AIs use Hapa Cards to discuss, ideate, prototype, and deploy increasingly complex workflows through a playable, card-collecting mechanic. Collaboration history, skills, work artifacts, and canonical decisions are stored in [hapa-second-brain](https://github.com/calderwong/hapa-second-brain), enriched into [Hapa Worldbuilding Wiki](https://github.com/calderwong/hapa-worldbuilding-wiki) entries, and converted back into cards. Avatar-agents can also be combined or specialized into purpose-built identities with their own storage, lore, canon, card decks, skills, and protocols.

### Purpose

Local projection/index layer for Cards, wiki chunks, embeddings, and multimodal records using Lance-style datasets.

### Current status

- Status: **active index/projection node**.
- Local source root: `${HAPA_NODE_ROOT}`.
- This README is intended to be useful to both human operators and future agents: it should explain what the node is for, what it consumes, what it emits, how it connects to other Hapa nodes, and what should stay out of git.

### Inputs

- Card records, wiki folder paths, text/vector search queries, embedding options, dataset write/append requests

### Outputs

- Local datasets, text/vector search results, ingest status, and projection/query responses

### Interfaces

- FastAPI/browser UI
- Dataset files outside generated caches
- Markdown ingest controls

### Related Hapa nodes

- [Hapa AG / Dev Proto](https://github.com/calderwong/hapa-dev-proto-private) — Primary local-first app; many nodes feed it cards, assets, chat, debug, or projection data.
- [Hapa Worldbuilding Wiki](https://github.com/calderwong/hapa-worldbuilding-wiki) — Canonical Markdown graph for lore, nodes, names, cards, systems, and provenance.
- [Overwatch](https://github.com/calderwong/overwatch) — Operations map: inventory, source index, task inbox, protocols, and runbooks.
- [Hapa Telemetry Node](https://github.com/calderwong/hapa-telemetry-node) — Discovery/monitoring hub for node health, capabilities, launchers, and relationships.
- [Hapa Keys Node](https://github.com/calderwong/hapa-keys-node) — Local key vault used by authenticated nodes and tools.
- [Hapa Lore Node](https://github.com/calderwong/hapa-lore-node) — Chronicle/canon service for daily progress, lore, and searchable wisdom.
- [Hapa Anvil Node](https://github.com/calderwong/hapa-anvil-node) — Card standardization/evaluation/forge node for turning raw card ideas into usable artifacts.
- [Hapa Janus World Node](https://github.com/calderwong/hapa-janus-world-node) — World-state truth kernel and event tape for Janus/desktop simulation work.
- [Hapa MLX Station](https://github.com/calderwong/hapa-mlx-station) — Apple Silicon media-generation station that produces visual/audio assets for cards, wiki, and production runs.

### Operating contract

- Treat generated media, local databases, model weights, dependency folders, build outputs, app bundles, and secrets as runtime artifacts unless this README explicitly says otherwise.
- Prefer loopback/local operation first; expose network services only with explicit auth and operator intent.
- When this node produces artifacts for another node, record enough provenance for the receiving node or wiki page to recover the source path, command, prompt, or API request.
- Keep `README.md`, `LICENSE`, `NOTICE.md` where applicable, and repo-local screenshots current as the node evolves.

<!-- HAPA_NODE_ATLAS_DEMO:START -->
## See It In Action

<a href="https://calderwong.github.io/hapa-node-atlas/">
  <img src="https://calderwong.github.io/hapa-node-atlas/assets/atalas-hero-loop-poster.jpg" alt="Hapa Node Atlas live demo" width="360">
</a>

[Open the Hapa Node Atlas demo](https://calderwong.github.io/hapa-node-atlas/)
<!-- HAPA_NODE_ATLAS_DEMO:END -->

See the [interface contract](docs/INTERFACES.md) for local routes and operator commands.

## Interface checks

[Compare the documented interfaces](docs/FEATURE_PARITY.md) and see what each check can establish for this source edition.
