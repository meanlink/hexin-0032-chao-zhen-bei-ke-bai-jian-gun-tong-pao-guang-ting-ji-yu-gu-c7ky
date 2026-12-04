from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import trials
from domain.inputs import TrialInput

router = APIRouter(prefix="/trials", tags=["Pilot curves"])


@router.get("")
def library(_user=Depends(allow())):
    with transaction() as conn:
        return trials.listing(conn)


@router.post("", status_code=201)
def write(body: TrialInput, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return trials.create(conn, body)


@router.post("/{trial_id}/seal")
def seal(trial_id: int, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return trials.seal(conn, trial_id)
