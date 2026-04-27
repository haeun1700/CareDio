
from fastapi import APIRouter
from .endpoints import preictal

router_v1 = APIRouter()
router_v1.include_router(preictal.router, prefix="/preictal", tags=["preictal"])


