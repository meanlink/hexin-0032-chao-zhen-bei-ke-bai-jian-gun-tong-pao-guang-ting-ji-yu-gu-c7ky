from fastapi import APIRouter, Depends, Path

from core.access import allow
from core.db import transaction
from domain import recipe_models
from domain.inputs import Recipe

router = APIRouter(prefix="/recipes/{recipe}/models", tags=["Model versions"])


@router.get("")
def listing(recipe: Recipe, _user=Depends(allow())):
    with transaction() as conn:
        return recipe_models.listing(conn, recipe)


@router.post("", status_code=202)
def retrain(recipe: Recipe, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return recipe_models.submit(conn, recipe)


@router.get("/{version}")
def detail(recipe: Recipe, version: int = Path(ge=1), _user=Depends(allow())):
    with transaction() as conn:
        return recipe_models.detail(conn, recipe, version)
