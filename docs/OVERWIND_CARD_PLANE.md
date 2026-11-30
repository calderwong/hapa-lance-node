# Lance ↔ Overwind Card Plane

Hapa Lance is both a small Card-event producer and a rebuildable Overwind subscriber. It never becomes the durable subscriber truth: Overwind Postgres owns acknowledged history and Lance stores efficient columnar/vector projections.

Lance registers the durable subscriber identity `hapa-lance-node` with a 60-second freshness SLO. Empty-body delta and rebuild calls pull authenticated events directly from Overwind and acknowledge the checkpoint only after Lance datasets and the SQLite event ledger commit. Status names `overwind-acknowledged` versus `local-stale`, the source watermark, and a bounded/reversible one-hour offline projection policy.

Reserved append-only datasets are `hapa_card_events`, `hapa_card_current`, `hapa_card_relationships`, `hapa_card_embeddings`, and `hapa_card_checkpoints`. Each current snapshot is linked to its immutable event ID, canonical Card ID, revision, digest, lineage packet, embedding model/dimensions, and Overwind ledger watermark. The latest revision per Card is the current view; older snapshots remain available.

Generic overwrite and delete operations reject these names. Origin publication writes canonical create/revise events with a monotonic origin cursor into the SQLite/WAL outbox. Subscriber delivery records each Overwind event ID before advancing its durable cursor, making retries idempotent. Tombstones append instead of deleting history.

The explicit rebuild operation clears only rebuildable Card-plane datasets and replays the supplied authoritative Overwind event stream. Acceptance requires identical Card IDs, revisions, lineage, embedding metadata, tombstone state, source watermark, and projection digest.

## Verification limits for this source revision

The four local dataset and Card-plane tests cover synthetic source events,
duplicate delivery, rebuild parity, and reserved dataset protections.

A Lance watermark records local projection progress. The status route reports
a populated projection as `local-projection-unverified`. A live sync or rebuild
response reports `overwind-acknowledged` only when Overwind confirms the exact
subscriber and cursor for the projected batch tail. An empty batch has no new
receipt. Sync resumes from Overwind's accepted cursor, so an acknowledgement
failure after a local commit replays the unacknowledged events. Duplicate
event IDs must match the recorded position and digest. If the remote
checkpoint is ahead of the local projection, sync reports that a rebuild is
required. The offline status store carries no durable acknowledgement receipt.

Rebuild currently clears the serving datasets before replay. An interrupted or
invalid replay can leave a partial projection. A release review must verify
receipt-bound checkpoint recovery and an interruption-safe rebuild before
claiming those guarantees.
