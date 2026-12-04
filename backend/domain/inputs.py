from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Family = Literal["nacre", "matte"]
Recipe = Literal["fine", "medium"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class BatchInput(Body):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,29}$")
    family: Family
    recipe: Recipe
    mass_kg: float = Field(ge=0.1, le=100)
    target_ra_um: float = Field(ge=0.2, le=8)


class LoadInput(Body):
    batch_ids: list[int] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def unique_batches(self):
        if any(key < 1 for key in self.batch_ids) or len(set(self.batch_ids)) != len(self.batch_ids):
            raise ValueError("A load must contain distinct registered batch IDs")
        return self


class CurvePoint(Body):
    elapsed_min: int = Field(ge=0, le=720)
    ra_um: float = Field(ge=0.1, le=30)


class ReadingInput(CurvePoint):
    batch_id: int = Field(ge=1)


class ReadingsInput(Body):
    readings: list[ReadingInput] = Field(min_length=1, max_length=100)


class TrialInput(Body):
    reference: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,29}$")
    family: Family
    recipe: Recipe
    mass_kg: float = Field(ge=0.1, le=100)
    load_kg: float = Field(ge=0.1, le=100)
    target_ra_um: float = Field(ge=0.2, le=8)
    sealed: bool = False
    points: list[CurvePoint] = Field(min_length=4, max_length=40)

    @model_validator(mode="after")
    def complete_curve(self):
        time = [point.elapsed_min for point in self.points]
        if time[0] != 0 or any(a >= b for a, b in zip(time, time[1:])):
            raise ValueError("A trial starts at minute zero and has strictly ordered checkpoints")
        if self.mass_kg > self.load_kg:
            raise ValueError("The trial batch is heavier than the total load")
        if any(point.ra_um <= self.target_ra_um for point in self.points[:-1]):
            raise ValueError("End the trial at the first checkpoint meeting the target")
        if self.points[-1].ra_um > self.target_ra_um:
            raise ValueError("The last checkpoint must meet the target")
        return self


class UnloadSample(Body):
    batch_id: int = Field(ge=1)
    spot: Literal["face", "rim", "back"]
    ra_um: float = Field(ge=0.1, le=30)


class ReviewSamplesInput(Body):
    samples: list[UnloadSample] = Field(min_length=1, max_length=36)
