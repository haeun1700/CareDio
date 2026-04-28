
from fastapi import APIRouter
from fast_api.api.v1 import auth
from .endpoints import preictal, session

router_v1 = APIRouter()
router_v1.include_router(auth.router)
router_v1.include_router(preictal.router, prefix="/preictal", tags=["preictal"])
router_v1.include_router(session.router, prefix="/session", tags=["session"])


