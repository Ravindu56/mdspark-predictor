"""The requests and answers of contract C1 (contract/openapi.yaml)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WorkloadProfile(BaseModel):
    model_config = ConfigDict(strict=True)

    algorithm: str = Field(min_length=1)
    dataset_bytes: int = Field(ge=0)
    rows: int = Field(ge=0)
    features: int = Field(ge=0)
    iterations: int = Field(ge=1)
    k: int | None = Field(default=None, ge=1)
    drivers: int = Field(ge=1)
    cores_per_driver: int = Field(ge=1)
    driver_heap_mib: int | None = Field(default=None, ge=1)
    sync_strategy: Literal["allreduce", "parameter-server", "fedavg", "none"]

    @model_validator(mode="after")
    def kmeans_needs_k(self) -> "WorkloadProfile":
        if self.algorithm == "kmeans" and self.k is None:
            raise ValueError("k is required for kmeans")
        return self


class BatchRequest(BaseModel):
    profiles: list[WorkloadProfile] = Field(min_length=1, max_length=64)


class Demand(BaseModel):
    p50: float = Field(ge=0)
    upper: float = Field(ge=0)
    quantile: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def upper_is_not_below_p50(self) -> "Demand":
        if self.upper < self.p50:
            raise ValueError("upper is below p50")
        return self


class Prediction(BaseModel):
    model_version: str = Field(min_length=1)
    status: Literal["ok", "out_of_range", "unsupported"]
    reasons: list[str]
    out_of_range_features: list[str] = []
    cpu_cores: Demand | None = None
    memory_mib: Demand | None = None

    @model_validator(mode="after")
    def numbers_match_status(self) -> "Prediction":
        expected = self.status != "unsupported"
        if (self.cpu_cores is not None) != expected or (self.memory_mib is not None) != expected:
            raise ValueError(f"a prediction with status {self.status} has the wrong numbers")
        return self


class BatchResponse(BaseModel):
    predictions: list[Prediction]
