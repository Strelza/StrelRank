"""Domain business logic services."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BOQ, BOQLineItem, SORItem
from app.repositories import BOQRepository, SORRepository


class ValidSORItem(BaseModel):
    sor_code: str = Field(min_length=1)
    description: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    unit_rate: Decimal
    category: str = Field(min_length=1)

    @field_validator("sor_code", "description", "unit", "category")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty")
        return value.strip()

    @field_validator("unit_rate")
    @classmethod
    def positive_rate(cls, value: Decimal) -> Decimal:
        if not value.is_finite() or value <= 0:
            raise ValueError("unit_rate must be greater than 0")
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class SORService:
    def __init__(self, session: AsyncSession):
        self.repository = SORRepository(session)
        self.session = session

    async def import_items(self, raw_items: list[dict]) -> dict:
        inserted = 0
        updated = 0
        errors = []

        for row_number, raw in enumerate(raw_items, start=1):
            sor_code = str(raw.get("sor_code", "")).strip() if isinstance(raw, dict) else ""
            try:
                if not isinstance(raw, dict):
                    raise ValueError("row must be an object")
                item = ValidSORItem.model_validate(raw)
            except ValidationError as exc:
                messages = [
                    str(error["msg"]).removeprefix("Value error, ")
                    for error in exc.errors()
                ]
                errors.append({
                    "row": row_number,
                    "sor_code": sor_code or None,
                    "error": "; ".join(messages),
                })
                continue
            except ValueError as exc:
                errors.append({
                    "row": row_number,
                    "sor_code": sor_code or None,
                    "error": str(exc),
                })
                continue

            existing = await self.repository.get_by_code(item.sor_code)
            if existing:
                existing.description = item.description
                existing.unit = item.unit
                existing.unit_rate = item.unit_rate
                existing.category = item.category
                updated += 1
            else:
                self.repository.add(SORItem(
                    sor_code=item.sor_code,
                    description=item.description,
                    unit=item.unit,
                    unit_rate=item.unit_rate,
                    category=item.category,
                ))
                inserted += 1

        await self.session.commit()
        return {
            "inserted": inserted,
            "updated": updated,
            "failed": len(errors),
            "errors": errors,
        }


class BOQService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.sor_repository = SORRepository(session)
        self.boq_repository = BOQRepository(session)

    async def calculate(self, drawing_id: str, scope_items: list) -> BOQ:
        codes = [str(getattr(item, "sor_code", "")).strip() for item in scope_items]
        pricebook = await self.sor_repository.get_by_codes(codes)
        warnings: list[str] = []
        line_items: list[BOQLineItem] = []
        grand_total = Decimal("0.00")

        for scope in scope_items:
            scope_id = str(scope.scope_item_id).strip()
            sor_code = str(scope.sor_code).strip()
            scope_unit = str(scope.unit).strip()

            try:
                quantity = Decimal(str(scope.quantity).strip())
            except (InvalidOperation, AttributeError):
                warnings.append(
                    f"Invalid quantity for scope item {scope_id}: quantity must be greater than 0"
                )
                continue
            if not quantity.is_finite() or quantity <= 0:
                warnings.append(
                    f"Invalid quantity for scope item {scope_id}: quantity must be greater than 0"
                )
                continue

            sor = pricebook.get(sor_code)
            if sor is None:
                warnings.append(f"SOR code '{sor_code}' not found in pricebook")
                continue
            if scope_unit.casefold() != sor.unit.casefold():
                warnings.append(
                    f"Unit mismatch for scope item {scope_id}: scope unit '{scope_unit}', "
                    f"pricebook unit '{sor.unit}'"
                )
                continue

            line_total = (quantity * sor.unit_rate).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            grand_total += line_total
            line_items.append(BOQLineItem(
                scope_item_id=scope_id,
                sor_code=sor_code,
                description=sor.description,
                category=str(scope.category).strip(),
                unit=sor.unit,
                quantity=quantity,
                unit_rate=sor.unit_rate,
                line_total=line_total,
            ))

        grand_total = grand_total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        boq = BOQ(
            drawing_id=drawing_id,
            grand_total=grand_total,
            warnings=warnings,
            line_items=line_items,
        )
        self.boq_repository.add(boq)
        await self.session.commit()
        await self.session.refresh(boq)
        return boq

    async def get(self, boq_id: str) -> BOQ | None:
        return await self.boq_repository.get_by_id(boq_id)
