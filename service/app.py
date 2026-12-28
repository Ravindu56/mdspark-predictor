"""The prediction service (contract C1).

There is no trained model yet. The service then checks each request and answers 503, and the
framework falls back to static sizes.
"""

import time
from typing import Any, Protocol

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from service.schemas import BatchRequest, BatchResponse, Prediction, WorkloadProfile


class Model(Protocol):
    version: str
    algorithms: frozenset[str]
    """Names of the workloads in the training data."""
    card: dict[str, Any]

    def predict(self, profile: WorkloadProfile) -> Prediction: ...


class NoModelError(Exception):
    pass


def create_app(model: Model | None = None) -> FastAPI:
    app = FastAPI(title="MDSpark predictor", docs_url=None, redoc_url=None, openapi_url=None)
    registry = CollectorRegistry()
    requests = Counter(
        "mdspark_predictor_requests",
        "Requests by HTTP status code",
        ["endpoint", "code"],
        registry=registry,
    )
    seconds = Histogram(
        "mdspark_predictor_request_seconds", "Response time", ["endpoint"], registry=registry
    )
    predictions = Counter(
        "mdspark_predictor_predictions",
        "Predictions by status",
        ["algorithm", "status"],
        registry=registry,
    )
    if model is not None:
        info = Gauge(
            "mdspark_predictor_model_info", "Active model", ["model_version"], registry=registry
        )
        info.labels(model.version).set(1)

    def active() -> Model:
        if model is None:
            raise NoModelError
        return model

    def predict_one(profile: WorkloadProfile) -> Prediction:
        prediction = active().predict(profile)
        known = profile.algorithm in active().algorithms
        predictions.labels(profile.algorithm if known else "other", prediction.status).inc()
        return prediction

    @app.middleware("http")
    async def measure(request: Request, call_next):
        started = time.perf_counter()
        code = 500
        try:
            response = await call_next(request)
            code = response.status_code
            return response
        finally:
            # Only known routes, so that random paths do not create new time series.
            route = request.scope.get("route")
            endpoint = getattr(route, "path", "other")
            requests.labels(endpoint, str(code)).inc()
            seconds.labels(endpoint).observe(time.perf_counter() - started)

    @app.exception_handler(NoModelError)
    async def no_model(_: Request, __: NoModelError) -> JSONResponse:
        return JSONResponse({"errors": ["no model is loaded"]}, status_code=503)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        problems = [
            f"{'.'.join(str(part) for part in e['loc'] if part != 'body') or 'request'}: {e['msg']}"
            for e in error.errors()
        ]
        return JSONResponse({"errors": problems}, status_code=422)

    @app.post("/v1/predict", response_model_exclude_none=True)
    def predict(profile: WorkloadProfile) -> Prediction:
        return predict_one(profile)

    @app.post("/v1/predict/batch", response_model_exclude_none=True)
    def predict_batch(request: BatchRequest) -> BatchResponse:
        return BatchResponse(predictions=[predict_one(profile) for profile in request.profiles])

    @app.get("/v1/models/active")
    def active_model() -> dict[str, Any]:
        return {"model_version": active().version, "card": active().card}

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/readyz")
    def ready() -> dict[str, str]:
        return {"model_version": active().version}

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
