import json
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from service.app import create_app
from service.schemas import Prediction, WorkloadProfile

CONTRACT = Path(__file__).parent.parent / "contract"
OPENAPI = yaml.safe_load((CONTRACT / "openapi.yaml").read_text())


def example(name):
    return json.loads((CONTRACT / "examples" / f"{name}.json").read_text())


KMEANS = example("valid/WorkloadProfile-kmeans")
WORDCOUNT = example("valid/WorkloadProfile-wordcount")


class ExampleModel:
    """Answers with the examples of the contract."""

    version = "gbm-q-2026.12.1"
    algorithms = frozenset({"kmeans"})
    card = example("valid/ActiveModel-card")["card"]

    def predict(self, profile: WorkloadProfile) -> Prediction:
        known = profile.algorithm in self.algorithms
        name = "Prediction-ok" if known else "Prediction-unsupported"
        return Prediction(**example(f"valid/{name}"))


@pytest.fixture
def stub():
    return TestClient(create_app())


@pytest.fixture
def service():
    return TestClient(create_app(ExampleModel()))


def assert_contract(response, path, method):
    """The status code and the body are what the contract lists for this operation."""
    answers = OPENAPI["paths"][path][method]["responses"]
    answer = answers[str(response.status_code)]
    if "$ref" in answer:
        answer = OPENAPI["components"]["responses"][answer["$ref"].split("/")[-1]]
    if "application/json" in answer.get("content", {}):
        schema = answer["content"]["application/json"]["schema"]
        full = {**schema, "components": OPENAPI["components"]}
        Draft202012Validator(full).validate(response.json())


@pytest.mark.parametrize("client", ["stub", "service"])
def test_every_operation_follows_the_contract(client, request):
    http = request.getfixturevalue(client)
    bodies = {
        "/v1/predict": [KMEANS, WORDCOUNT, {}],
        "/v1/predict/batch": [{"profiles": [KMEANS, WORDCOUNT]}, {"profiles": []}],
    }
    for path, operations in OPENAPI["paths"].items():
        for method in operations:
            for body in bodies.get(path, [None]):
                response = http.request(method, path, json=body)
                assert_contract(response, path, method)


def test_without_a_model_there_is_no_prediction(stub):
    for path in ("/v1/models/active", "/readyz"):
        assert stub.get(path).status_code == 503
    response = stub.post("/v1/predict", json=KMEANS)
    assert (response.status_code, response.json()) == (503, {"errors": ["no model is loaded"]})
    assert stub.get("/healthz").status_code == 200


def test_with_a_model(service):
    assert service.post("/v1/predict", json=KMEANS).json()["status"] == "ok"
    batch = service.post("/v1/predict/batch", json={"profiles": [KMEANS, WORDCOUNT]}).json()
    assert [p["status"] for p in batch["predictions"]] == ["ok", "unsupported"]
    assert "cpu_cores" not in batch["predictions"][1]
    assert service.get("/readyz").status_code == 200


@pytest.mark.parametrize(
    "path", sorted((CONTRACT / "examples/invalid").glob("WorkloadProfile-*")), ids=lambda p: p.stem
)
def test_invalid_examples_are_refused(stub, path):
    assert stub.post("/v1/predict", json=json.loads(path.read_text())).status_code == 422


def test_all_problems_are_listed(stub):
    bad = {**KMEANS, "drivers": 0, "rows": "many"}
    errors = stub.post("/v1/predict", json=bad).json()["errors"]
    assert len(errors) == 2
    assert errors[0].startswith("rows: ") and errors[1].startswith("drivers: ")


def test_metrics(service):
    service.post("/v1/predict", json=KMEANS)
    service.post("/v1/predict", json=WORDCOUNT)
    service.get("/random/path")
    text = service.get("/metrics").text
    for line in (
        'mdspark_predictor_requests_total{code="200",endpoint="/v1/predict"} 2.0',
        'mdspark_predictor_requests_total{code="404",endpoint="other"} 1.0',
        'mdspark_predictor_predictions_total{algorithm="kmeans",status="ok"} 1.0',
        'mdspark_predictor_predictions_total{algorithm="other",status="unsupported"} 1.0',
        'mdspark_predictor_model_info{model_version="gbm-q-2026.12.1"} 1.0',
    ):
        assert line in text
