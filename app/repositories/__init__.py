"""Async data access repositories."""
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BOQ, BOQLineItem, SORItem


class SORRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_code(self, sor_code: str) -> SORItem | None:
        return await self.session.scalar(select(SORItem).where(SORItem.sor_code == sor_code))

    async def get_by_codes(self, sor_codes: list[str]) -> dict[str, SORItem]:
        if not sor_codes:
            return {}
        unique_codes = list(dict.fromkeys(sor_codes))
        result = await self.session.execute(
            select(SORItem).where(SORItem.sor_code.in_(unique_codes))
        )
        items = result.scalars().all()
        return {item.sor_code: item for item in items}

    def add(self, item: SORItem) -> None:
        self.session.add(item)


class BOQRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def add(self, boq: BOQ) -> None:
        self.session.add(boq)

    async def get_by_id(self, boq_id: str) -> BOQ | None:
        return await self.session.scalar(select(BOQ).where(BOQ.boq_id == boq_id))

    async def get_line_items(
        self, boq_id: str, category: str | None = None, offset: int = 0, limit: int = 20
    ) -> Sequence[BOQLineItem]:
        statement = select(BOQLineItem).where(BOQLineItem.boq_id == boq_id)
        if category:
            statement = statement.where(BOQLineItem.category == category)
        statement = statement.order_by(BOQLineItem.id).offset(offset).limit(limit)
        result = await self.session.execute(statement)
        return result.scalars().all()
