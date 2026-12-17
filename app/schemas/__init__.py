"""Pydantic v2 request and response schemas."""
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


def decimal_string(value: Decimal) -> str:
    return format(value, ".2f")


class SORImportRequest(BaseModel):
    items: list[dict[str, Any]]


class SORImportError(BaseModel):
    row: int
    sor_code: str | None = None
    error: str


class SORImportResponse(BaseModel):
    inserted: int
    updated: int
    failed: int
    errors: list[SORImportError]


class ScopeItemRequest(BaseModel):
    scope_item_id: str
    what: str
    where: str
    category: str
    sor_code: str
    quantity: Any
    unit: str


class BOQCalculateRequest(BaseModel):
    drawing_id: str
    scope_items: list[ScopeItemRequest]

    @field_validator("drawing_id")
    @classmethod
    def drawing_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("drawing_id must not be empty")
        return value.strip()


class BOQLineItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scope_item_id: str
    sor_code: str
    description: str
    category: str
    unit: str
    quantity: Decimal
    unit_rate: Decimal
    line_total: Decimal


class BOQResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    boq_id: str
    drawing_id: str
    grand_total: Decimal
    items: list[BOQLineItemResponse]
    warnings: list[str]
