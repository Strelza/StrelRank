from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.repositories import BOQRepository
from app.schemas import BOQCalculateRequest, BOQLineItemResponse, BOQResponse
from app.services import BOQService

router = APIRouter(prefix="/boq", tags=["BOQ"])


def to_response(boq, items) -> BOQResponse:
    def normalized_decimal(value: Decimal) -> Decimal:
        text = format(value, "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return Decimal(text)

    return BOQResponse(
        boq_id=boq.boq_id,
        drawing_id=boq.drawing_id,
        grand_total=Decimal(format(Decimal(str(boq.grand_total)), ".2f")),
        items=[
            BOQLineItemResponse(
                scope_item_id=item.scope_item_id,
                sor_code=item.sor_code,
                description=item.description,
                category=item.category,
                unit=item.unit,
                quantity=normalized_decimal(Decimal(str(item.quantity))),
                unit_rate=Decimal(format(Decimal(str(item.unit_rate)), ".2f")),
                line_total=Decimal(format(Decimal(str(item.line_total)), ".2f")),
            )
            for item in items
        ],
        warnings=list(boq.warnings or []),
    )


@router.post("/calculate", status_code=201, response_model=BOQResponse)
async def calculate_boq(
    payload: BOQCalculateRequest,
    session: AsyncSession = Depends(get_db),
) -> BOQResponse:
    boq = await BOQService(session).calculate(payload.drawing_id, payload.scope_items)
    await session.refresh(boq, attribute_names=["line_items"])
    return to_response(boq, boq.line_items)


@router.get("/{boq_id}/export")
async def export_boq(
    boq_id: str,
    session: AsyncSession = Depends(get_db),
) -> Response:
    boq = await BOQRepository(session).get_by_id(boq_id)
    if boq is None:
        raise HTTPException(status_code=404, detail="BOQ not found")
    items = await BOQRepository(session).get_line_items(boq_id, limit=100000)
    import csv
    import io

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "scope_item_id", "sor_code", "description", "category", "unit",
        "quantity", "unit_rate", "line_total",
    ])
    for item in items:
        writer.writerow([
            item.scope_item_id,
            item.sor_code,
            item.description,
            item.category,
            item.unit,
            format(Decimal(str(item.quantity)), ".2f"),
            format(Decimal(str(item.unit_rate)), ".2f"),
            format(Decimal(str(item.line_total)), ".2f"),
        ])
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="boq_{boq_id}.csv"'},
    )


@router.get("/{boq_id}", response_model=BOQResponse)
async def get_boq(
    boq_id: str,
    category: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> BOQResponse:
    repository = BOQRepository(session)
    boq = await repository.get_by_id(boq_id)
    if boq is None:
        raise HTTPException(status_code=404, detail="BOQ not found")
    offset = (page - 1) * page_size
    items = await repository.get_line_items(
        boq_id, category=category, offset=offset, limit=page_size
    )
    return to_response(boq, items)
