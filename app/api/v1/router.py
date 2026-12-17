from fastapi import APIRouter

from app.api.v1.endpoints.boq import router as boq_router
from app.api.v1.endpoints.sor import router as sor_router


api_router = APIRouter()
api_router.include_router(sor_router)
api_router.include_router(boq_router)
