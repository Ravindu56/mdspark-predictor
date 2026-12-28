# mdspark-predictor

Resource-demand prediction service for MDSpark. Given a workload profile (algorithm, dataset size, iterations, driver count), it returns per-driver CPU and memory demand as an interval, a median and a p90 upper bound, so the MDSpark allocator can size each Spark driver before launch.

> **Status: stub (M2).** The service checks requests and serves health and metrics, but there is no trained model yet. It answers `503` to predictions, and MDSpark then uses static sizes. Training follows in M4. The full design is in the [MDSpark base specification](https://github.com/Ravindu56/mdspark-framework/blob/main/docs/specs/mdspark-base-spec.md), §5.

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

Requests and answers are in [`contract/examples/valid`](contract/examples/valid). Memory is in MiB. The `status` of a prediction says how far to trust it:

| Status | Meaning |
| --- | --- |
| `ok` | Every input is inside the training range |
| `out_of_range` | The numbers are extrapolated; the allocator uses static sizes instead |
| `unsupported` | No training data for this workload, so there are no numbers |

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest                          # includes checks against the contract
.venv/bin/uvicorn service.app:app         # http://127.0.0.1:8000/healthz
docker/build.sh                           # builds the image and prints its tag
```

A model is any object with the members of `Model` in `service/app.py`, passed to `create_app`.

## Layout

`training/` and `models/` do not exist yet.

```text
mdspark-predictor/
├── contract/        pinned copy of the C1 OpenAPI file and its examples
├── training/        ingest run records → features → train → evaluate
├── service/         FastAPI app, model loader, /metrics
├── models/          model cards only (weights in GitHub Releases or MinIO)
├── tests/           contract tests, coverage regression tests
└── docker/          Dockerfile and build script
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
