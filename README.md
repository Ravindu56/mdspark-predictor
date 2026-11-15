# mdspark-predictor

Resource-demand prediction service for MDSpark. Given a workload profile (algorithm, dataset size, iterations, driver count), it returns per-driver CPU and memory demand as an interval, a median and a p90 upper bound, so the MDSpark allocator can size each Spark driver before launch.

> **Status: specification only.** Development starts after the Python prototype ([Multi-diver-spark-architecture-prototype](https://github.com/Ravindu56/Multi-diver-spark-architecture-prototype)) is finished and tagged. The full design lives in the [MDSpark base specification](https://github.com/Ravindu56/mdspark-framework/blob/main/docs/specs/mdspark-base-spec.md), §5.

## Where this repo fits

| Repository | Role |
| --- | --- |
| [mdspark-framework](https://github.com/Ravindu56/mdspark-framework) | Coordinator, drivers, sync, allocator; owns all contracts |
| **mdspark-predictor** (this repo) | Model training and the prediction service |
| [mdspark-deploy](https://github.com/Ravindu56/mdspark-deploy) | Runs the predictor next to the coordinator; runs experiments |

The predictor is called **once per driver at job launch, never per iteration**, so it stays off the execution path. If it is slow or down, the framework times out after 2 s and falls back to static allocation; a job never fails because of the predictor.

## API (contract C1, v1)

The source of truth is `mdspark-framework/mdspark-api/contracts/predictor/v1/openapi.yaml`; this repo keeps a pinned copy in `contract/` and tests against it.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/v1/predict` | Predict demand for one driver |
| POST | `/v1/predict/batch` | Predict for all drivers of one job |
| GET | `/v1/models/active` | Active model version and model card |
| GET | `/healthz`, `/readyz` | Liveness and readiness |
| GET | `/metrics` | Prometheus metrics |

```json
// POST /v1/predict
{ "algorithm": "kmeans", "dataset_bytes": 1073741824, "rows": 12000000,
  "features": 20, "iterations": 30, "k": 8, "drivers": 4,
  "sync_strategy": "allreduce" }

// 200 OK
{ "model_version": "gbm-q-2026.11.1",
  "cpu_cores": { "p50": 1.6, "upper": 2.4, "quantile": 0.90 },
  "memory_mb": { "p50": 1800, "upper": 2600, "quantile": 0.90 },
  "out_of_range": false, "out_of_range_features": [] }
```

`out_of_range` is true when an input falls outside the training data recorded in the model card; the allocator then uses static sizing instead of trusting an extrapolation.

## Planned layout

```text
mdspark-predictor/
├── contract/        pinned copy of the C1 OpenAPI file + C3 run-record schema
├── training/        ingest run records → features → train → evaluate
├── service/         FastAPI app, model loader, /metrics
├── models/          model cards only (weights in GitHub Releases or MinIO)
├── tests/           contract tests, coverage regression tests
└── Dockerfile
```

## Models

- **Primary:** quantile gradient-boosted trees / quantile regression (p50 and p90).
- **Optional:** an LSTM, as a comparison only.
- **Acceptance gate:** p90 upper-bound coverage of at least 90% on held-out runs, per algorithm, for both CPU and memory.
- **Training data:** MDSpark run records (contract C3) collected with Docker or Kubernetes limits actually enforced.

Every model ships with a model card: version, model family, training-data hash and run count, feature ranges, per-algorithm MAE and coverage, source framework version and training date.

## Stack

Python 3.11+, FastAPI, Pydantic, scikit-learn, LightGBM, pytest, ruff, mypy (PyTorch only if the optional LSTM is built).

## Contributing

`main` is protected. Use short-lived `feat/`, `fix/` or `exp/` branches, Conventional Commits, and a review from the other team member. Changes to the API start as a contract PR in mdspark-framework.

## Project

Part of the EC6070 research project *Resource Analysis and Optimization for Big Data Analytics in Cloud Environments*, Department of Computer Engineering, University of Jaffna. Students: Dayarathna D.D.R.N. (2022E033), Lawanya M.A.S. (2022E090). Supervisor: Dr. J. Jananie.

## License

[Apache License 2.0](LICENSE)
