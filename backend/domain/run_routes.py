from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import batches, checkpoints, forecasts, runs
from domain.inputs import BatchInput, LoadInput, ReadingsInput

router = APIRouter(tags=["Work orders"])
worker_access = allow("operator", "admin")


@router.get("/drums")
def drums(_user=Depends(allow())):
    with transaction() as conn:
        return conn.execute("SELECT * FROM drums ORDER BY code").fetchall()


@router.get("/batches")
def list_batches(_user=Depends(allow())):
    with transaction() as conn:
        return batches.listing(conn)


@router.post("/batches", status_code=201)
def add_batch(body: BatchInput, _user=Depends(worker_access)):
    with transaction() as conn:
        return batches.register(conn, body)


@router.post("/drums/{drum_id}/runs", status_code=201)
def load(drum_id: int, body: LoadInput, user=Depends(worker_access)):
    with transaction() as conn:
        return runs.start(conn, drum_id, body.batch_ids, user["id"])


@router.get("/runs/{run_id}")
def run_detail(run_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return runs.detail(conn, run_id)


@router.get("/runs/{run_id}/roughness")
def roughness(run_id: int, _user=Depends(allow())):
    with transaction() as conn:
        runs.get(conn, run_id)
        return checkpoints.listing(conn, run_id)


@router.post("/runs/{run_id}/roughness", status_code=201)
def record(run_id: int, body: ReadingsInput, _user=Depends(worker_access)):
    with transaction() as conn:
        return checkpoints.record(conn, run_id, body.readings)


@router.post("/runs/{run_id}/forecasts", status_code=202)
def forecast(run_id: int, _user=Depends(worker_access)):
    with transaction() as conn:
        return forecasts.schedule(conn, run_id)


@router.get("/forecasts/{forecast_id}")
def read_forecast(forecast_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return forecasts.detail(conn, forecast_id)
