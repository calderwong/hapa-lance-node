# Interface coverage

Read the [project guide](../README.md) and [agent instructions](../AGENTS.md) before checking this source edition. The steps below are for verification. They do not establish a live deployment or release approval.


| Capability | UI | API | CLI | Data source | Authorization | Verification | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Check the dataset service | Open the browser UI at `/` | `GET /health` | `python -m hapa_lance_node health` | Running Lance instance | The health route is unauthenticated | Confirm both queries reach the same instance. A loaded page alone cannot verify storage. | Read-only health |
| Discover dataset operations | Use the browser as a consumer | `GET /capabilities` | `python -m hapa_lance_node capabilities` | Service declarations | Use the configured bearer for protected `/v1/*` routes | Compare the advertised operations before opening a dataset. Omit tokens from output. | Discovery only, dataset access untested |
