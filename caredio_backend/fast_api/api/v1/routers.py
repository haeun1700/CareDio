
from fastapi import APIRouter
from .endpoints import preictal, session

router_v1 = APIRouter()
router_v1.include_router(preictal.router, prefix="/preictal", tags=["preictal"])
router_v1.include_router(session.router, prefix="/session", tags=["session"])


