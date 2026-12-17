"""Contract tests defining the expected API behavior for the BOQ Assessment."""

from decimal import Decimal

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health(async_client: AsyncClient) -> None:
    """Health endpoint should pass out of the box."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_sor_import_json_upsert_and_validation(async_client: AsyncClient) -> None:
    """Import SOR items via JSON, validate bad rows, and upsert existing codes."""
    payload = {
        "items": [
            {
                "sor_code": "FIB-24C-INST",
                "description": "Install 24-core Fiber Optic Cable",
                "unit": "m",
                "unit_rate": "25.00",
                "category": "FIBER",
            },
            {
                "sor_code": "PWR-ENC-01",
                "description": "Mount Outdoor Power Enclosure",
                "unit": "ea",
                "unit_rate": "450.00",
                "category": "POWER",
            },
            {
                "sor_code": "BAD-RATE",
                "description": "Invalid negative rate item",
                "unit": "ea",
                "unit_rate": "-10.00",
                "category": "POWER",
            },
        ]
    }

    res = await async_client.post("/api/v1/sor/import", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["inserted"] == 2
    assert data["updated"] == 0
    assert data["failed"] == 1
    assert len(data["errors"]) == 1

    # Upsert test: update FIB-24C-INST rate
    upsert_payload = {
        "items": [
            {
                "sor_code": "FIB-24C-INST",
                "description": "Install 24-core Fiber Optic Cable (Updated)",
                "unit": "m",
                "unit_rate": "30.00",
                "category": "FIBER",
            }
        ]
    }
    res2 = await async_client.post("/api/v1/sor/import", json=upsert_payload)
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["inserted"] == 0
    assert data2["updated"] == 1


@pytest.mark.asyncio
async def test_boq_calculate_and_warnings(async_client: AsyncClient) -> None:
    """Calculate BOQ totals, flag unmapped SOR code & unit mismatch warnings, and export CSV."""
    # 1. Seed pricebook
    await async_client.post(
        "/api/v1/sor/import",
        json={
            "items": [
                {
                    "sor_code": "FIB-24C-INST",
                    "description": "Install 24-core Fiber Optic Cable",
                    "unit": "m",
                    "unit_rate": "25.00",
                    "category": "FIBER",
                },
                {
                    "sor_code": "PWR-ENC-01",
                    "description": "Mount Outdoor Power Enclosure",
                    "unit": "ea",
                    "unit_rate": "450.00",
                    "category": "POWER",
                },
            ]
        },
    )

    # 2. Calculate BOQ
    calc_payload = {
        "drawing_id": "DRW-1042",
        "scope_items": [
            {
                "scope_item_id": "S-01",
                "what": "Install 24-core Fiber Cable",
                "where": "Cabinet A to Pole 4",
                "category": "FIBER",
                "sor_code": "FIB-24C-INST",
                "quantity": "150",  # 150 * 25.00 = 3750.00
                "unit": "m",
            },
            {
                "scope_item_id": "S-02",
                "what": "Mount Power Enclosure",
                "where": "Pole 4",
                "category": "POWER",
                "sor_code": "PWR-ENC-01",
                "quantity": "2",  # 2 * 450.00 = 900.00
                "unit": "ea",
            },
            {
                "scope_item_id": "S-03",
                "what": "Unknown Item",
                "where": "Site",
                "category": "CIVIL",
                "sor_code": "MISSING-CODE",
                "quantity": "10",
                "unit": "m",
            },
            {
                "scope_item_id": "S-04",
                "what": "Unit Mismatch Item",
                "where": "Pole 4",
                "category": "POWER",
                "sor_code": "PWR-ENC-01",
                "quantity": "5",
                "unit": "m",  # Pricebook expects 'ea'
            },
        ],
    }

    res = await async_client.post("/api/v1/boq/calculate", json=calc_payload)
    assert res.status_code in (200, 201)
    body = res.json()

    assert body["drawing_id"] == "DRW-1042"
    assert Decimal(str(body["grand_total"])) == Decimal("4650.00")
    assert len(body["items"]) == 2
    assert len(body["warnings"]) == 2

    # 3. Retrieve saved BOQ
    boq_id = body["boq_id"]
    get_res = await async_client.get(f"/api/v1/boq/{boq_id}")
    assert get_res.status_code == 200
    assert get_res.json()["boq_id"] == boq_id

    # 4. Export CSV
    export_res = await async_client.get(f"/api/v1/boq/{boq_id}/export")
    assert export_res.status_code == 200
    assert "text/csv" in export_res.headers.get("content-type", "")
    assert "FIB-24C-INST" in export_res.text


@pytest.mark.asyncio
async def test_boq_invalid_quantity_category_filter_and_404(async_client: AsyncClient) -> None:
    await async_client.post(
        "/api/v1/sor/import",
        json={"items": [{
            "sor_code": "CABLE-01",
            "description": "Cable",
            "unit": "m",
            "unit_rate": "10.00",
            "category": "FIBER",
        }]},
    )
    response = await async_client.post(
        "/api/v1/boq/calculate",
        json={
            "drawing_id": "DRW-EDGE",
            "scope_items": [
                {
                    "scope_item_id": "ZERO",
                    "what": "Zero quantity",
                    "where": "Site",
                    "category": "FIBER",
                    "sor_code": "CABLE-01",
                    "quantity": "0",
                    "unit": "M",
                },
                {
                    "scope_item_id": "VALID",
                    "what": "Valid cable",
                    "where": "Site",
                    "category": "FIBER",
                    "sor_code": "CABLE-01",
                    "quantity": "3",
                    "unit": "m",
                },
            ],
        },
    )
    assert response.status_code in (200, 201)
    body = response.json()
    assert Decimal(str(body["grand_total"])) == Decimal("30.00")
    assert len(body["warnings"]) == 1

    boq_id = body["boq_id"]
    filtered = await async_client.get(f"/api/v1/boq/{boq_id}?category=FIBER&page=1&page_size=1")
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 1

    missing = await async_client.get("/api/v1/boq/not-a-real-boq")
    assert missing.status_code == 404
