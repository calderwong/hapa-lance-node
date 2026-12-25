# Hapa Lance Node Agent Guide

<!-- HAPA_ECOSYSTEM_AGENT_CONTEXT_START -->
## Ecosystem stage and claim discipline

- Treat this repository's Hapa-facing work as **First Pass / Prototype Stage** unless the owning docs explicitly declare a narrower, evidence-backed maturity for the capability in scope. Never imply a general stability, compatibility, availability, support, or production-readiness guarantee.
- `Core` means important to current ecosystem operation, not production-ready. Preserve explicit local states such as released, verified, MVP, scaffold, deprecated, or archive/reference, and keep each claim bounded to its evidence.
- Use Hapa as an artist kit: apps/nodes are work surfaces or specialized paints, Cards/Decks are reusable swatches and recipes, agents are paintbrushes, and protocols keep the canvas attributable and reversible. Begin from the nearest existing app, Card, agent pattern, or protocol as a jump-off point; inspect it, adapt it, verify it, and write useful evidence back.
- Preserve origin ownership, custody, authority, privacy, licenses, upstream attribution, and lineage. Hapa presence or integration never transfers upstream ownership.
- The open invite to for-profit and nonprofit teams is exploratory. Do not imply partnership, endorsement, acceptance, compatibility, decentralization, funding, nonprofit status, commerce capability, or commercial terms without separate evidence and explicit human approval.
- Canonical guidance: `$HAPA_FRONT_DOOR_ROOT/docs/ECOSYSTEM_STAGE_AND_PARTICIPATION.md` ([public copy](https://github.com/calderwong/hapa/blob/main/docs/ECOSYSTEM_STAGE_AND_PARTICIPATION.md)).
<!-- HAPA_ECOSYSTEM_AGENT_CONTEXT_END -->

Universal Hapa Card Plane v1 is released. Lance is a rebuildable projection/subscriber and small origin; it never becomes acknowledged Card truth and must commit its projection before acknowledging Overwind cursors.

**If this is your entry point:** Read the Hapa front door overview + quickstart before deep work on any single node:

- `$HAPA_DESKTOP_ROOT/hapa/README.md`
- `docs/NEW_AGENT_QUICKSTART.md`
- `docs/ECOSYSTEM_ARCHITECTURE.md` + `docs/GLOSSARY.md`

## Node Role

`hapa-lance-node` is Hapa's local projection and indexing layer for Markdown, card records, JSONL rows, embeddings, and multimodal retrieval experiments. It should be treated as a queryable view over Hapa knowledge, not the canonical source of truth.

## Source Of Truth

- `README.md` defines the node role, API, CLI, configuration, and boundaries.
- `hapa_lance_node/` owns the FastAPI service, CLI, ingestion, search, vector, and telemetry behavior.
- `tests/` covers service and projection behavior.
- `web/index.html` is the local browser UI.
- `SECURITY.md` defines publication secret checks.
- `Makefile` contains the fast install/start/test/self-test commands.

## Safe Edit Boundaries

- Keep the service loopback-first and bearer-token gated for write/query routes.
- Do not commit `.node_token`, `.env`, Lance datasets, generated caches, local embeddings, or copied source corpora.
- Keep generated datasets under `data/datasets/` or an explicit external data root.
- Preserve lineage fields when ingesting wiki, card, or Second Brain records so projection rows can point back to canonical sources.
- Prefer additive API fields over breaking existing CLI/API contracts used by other Hapa nodes.

## Hapa Connectivity

- Reads Hapa wiki Markdown, card JSON/JSONL, Second Brain exports, and future vault manifests.
- Produces Lance datasets, exact/vector search results, telemetry, and projection metadata.
- Related nodes: Hapa wiki, `hapa_second_brain`, `hapa-lore-node`, `hapa-telemetry-node`, `hapa-quest-keeper`, and Overwatch Kanban.
- Durable datasets and large embedding artifacts belong in `hapa-vault`; this repo should hold source code, tests, docs, schemas, and tiny examples.

## Completion Commit Protocol

- A source or documentation task is not complete until its intended changes are verified and recorded in a focused commit.
- Before committing, inspect the worktree and staged diff, then stage only the files intended for the task.
- Never commit credentials, runtime databases, logs, generated media, build outputs, private payloads, or workstation-specific absolute paths.
- Use a focused commit message, preserve the repository's configured identity, and never rewrite global Git identity settings.
- Push what you commit, at once. Code and documentation always sync to this repository's home on GitHub, public or private, and nobody asks Calder about it. Data that a running copy made follows `.hapa/sync.json`; without a rule it stays. Keys never go. Never force. The rule: [Code, documentation and data](https://github.com/calderwong/hapa/blob/main/docs/CODE_DOCS_AND_DATA.md).
- If required verification fails, the task is not complete: keep the failure visible and report the blocker.

## Verification

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt
python -m pytest tests
python -m hapa_lance_node self-test
```

Before a commit, look for keys and large files and confirm that no generated `.lance` dataset is tracked.


## New Application Build Gate

Whenever an agent picks up, resumes, or receives a handoff for a new application build task, it MUST complete this gate before implementation:

1. Re-read `$HAPA_FRONT_DOOR_ROOT/docs/HAPA_PROTOCOL_STANDARDS.md` on every pickup, resume, or handoff; a prior task review does not carry forward.
2. Confirm the intended app root and repository boundary. Every new standalone app MUST be initialized as its own Git repository before implementation files are created. If the app intentionally belongs in a monorepo, verify that the app path is tracked by that repository before implementation; do not create an accidental nested repository.
3. Inspect `git status --short --branch`, then establish or update the app README and `AGENTS.md` so Hapa standards remain visible inside the repository.
4. Record the standards review and verified repository root in the task, handoff, session note, or append-only board evidence.
