from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas import SORImportRequest, SORImportResponse
from app.services import SORService

router = APIRouter(prefix="/sor", tags=["SOR Pricebook"])


@router.post("/import", response_model=SORImportResponse)
async def import_sor(
    payload: SORImportRequest,
    session: AsyncSession = Depends(get_db),
) -> SORImportResponse:
    result = await SORService(session).import_items(payload.items)
    return SORImportResponse.model_validate(result)
