from fastapi import APIRouter

from domain import run_routes, trial_routes, unload_routes

router = APIRouter()
for group in (run_routes, trial_routes, unload_routes):
    router.include_router(group.router)
