# Normnative project map

Normnative is a cybersecurity event detection and incident visualization prototype. It normalizes security telemetry, scores event windows, correlates suspicious activity, and serves incidents to a dashboard. The repository includes a simulator for a scripted attack chain; it is a development/demo tool, not an endpoint protection product.

## Event flow

1. `simulator/` generates sample authentication, network, endpoint, and syslog events. The ingestor also accepts raw events from Redis `events:raw`.
2. `src/ingestor/` parses and validates events, publishes normalized events on `events:normalized`, extracts sliding-window ML features to `features:ml`, and graph edges to `features:graph`. It also attaches matches from its MITRE ATT&CK rules.
3. `src/ml_models/` consumes `features:ml`, combines LSTM and Isolation Forest scores, and publishes anomaly score objects on `scores:anomaly`.
4. `src/gnn_fusion/` consumes anomaly scores, adds graph and technique context, calculates risk, and publishes/stores incidents on `incidents:new` and under `output/`.
5. `src/dashboard_api/api/` exposes incidents, metrics, events, graphs, downloads, and a WebSocket stream for the UI.

The shared payload contracts live in `contracts/`. Redis list writes support API history reads; Redis pub/sub carries live updates between services.

## Repository layout

- `src/ingestor/`: parsers, event normalization, feature extraction, and rule matching.
- `src/ml_models/`: anomaly models, input/output validation, metrics, and training helpers.
- `src/gnn_fusion/`: graph construction, GNN inference, technique transitions, and incident assembly.
- `src/dashboard_api/api/`: FastAPI service and Redis-backed endpoints.
- `simulator/`: sample log generation and attack scenarios.
- `contracts/`: JSON schemas and example payloads.
- `tests/`: the ingestion and detection checks currently present in this checkout.

## Integration items to verify next

- `docker-compose.yml` currently refers to service build directories (`api/`, `frontend/`, `ingestor/`, `ml_models/`, and `gnn/`) that do not match the current `src/` layout; confirm or update the compose configuration before relying on the documented full-stack command.
- The root README's local commands still refer to an `ingestor/` directory. The implementation is under `src/ingestor/` and imports from the project root.
- The dashboard metrics endpoint has fallback metric values when Redis has no current metrics record. Treat those values as demo placeholders, not measured model performance.
- Before using real telemetry, review API exposure, CORS policy, authentication, data retention, and handling of sensitive event fields. The current code is a prototype and does not establish production controls for these areas.

## Suggested validation path

Start with the parser and contract checks in `tests/`, then run the simulator in dry-run mode. For an end-to-end run, verify Redis connectivity and each service's configured import paths and build context first. Compare emitted payloads to `contracts/` as they cross each Redis channel.
