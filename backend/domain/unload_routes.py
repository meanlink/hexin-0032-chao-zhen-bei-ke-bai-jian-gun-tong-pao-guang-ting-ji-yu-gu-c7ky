from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import unload_reviews
from domain.inputs import ReviewSamplesInput

router = APIRouter(tags=["Unload sampling"])


@router.post("/runs/{run_id}/unload-reviews", status_code=201)
def open_review(run_id: int, user=Depends(allow("operator"))):
    with transaction() as conn:
        return unload_reviews.begin(conn, run_id, user["id"])


@router.get("/unload-reviews/{review_id}")
def detail(review_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return unload_reviews.detail(conn, review_id)


@router.post("/unload-reviews/{review_id}/samples", status_code=201)
def sample(review_id: int, body: ReviewSamplesInput, user=Depends(allow("admin"))):
    with transaction() as conn:
        return unload_reviews.sample(conn, review_id, body.samples, user["id"])


@router.post("/unload-reviews/{review_id}/decision")
def decide(review_id: int, user=Depends(allow("admin"))):
    with transaction() as conn:
        return unload_reviews.decide(conn, review_id, user["id"])
