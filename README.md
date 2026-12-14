# BOQ Pricebook & Costing Service (Backend Assessment)

Welcome! This is the starter repository for the **Python Backend Developer** technical assessment.

Your goal is to implement a **BOQ Pricebook & Costing Service** using **FastAPI**, **SQLAlchemy 2.0 (Async)**, and **Pydantic v2**, following a clean layered architecture (`Routers -> Services -> Repositories -> Models`).

---

## 1. Domain Context (For Candidates)

You do **not** need prior telecom or construction experience to complete this task. Here is how the domain works (using dummy data):

1. **Engineering Drawing (`drawing_id`):**
   When a telecom company builds a new cell tower or fiber network (e.g., *MetroFiber Rollout – Site North-04*), engineers create a site drawing (e.g., `DRW-1042`).
2. **Engineering Scope Items:**
   From that drawing, a list of required work items is extracted—such as *"Install 150 meters of 24-core fiber cable"* or *"Mount 2 outdoor power enclosures"*. Each item has a `sor_code`, `quantity`, and `unit`.
3. **SOR (Schedule of Rates) Pricebook:**
   The company maintains a master rate card (Pricebook) that defines the standard unit price for every type of work. For example:
   - `FIB-24C-INST`: Install 24-core Fiber Optic Cable — `25.00` per `m`
   - `PWR-ENC-01`: Mount Outdoor Power Enclosure — `450.00` per `ea`
4. **BOQ (Bill of Quantities):**
   Your service takes the **Engineering Scope Items** for a drawing, matches each item to the **SOR Pricebook**, calculates exact line totals (`quantity * unit_rate`), flags any **missing codes or unit mismatches** as warnings, and saves/exports the final itemized cost sheet (**BOQ**).

### Quick Dummy Example
- **Pricebook has:** `FIB-24C-INST` at `25.00 / m`, `PWR-ENC-01` at `450.00 / ea`.
- **Drawing `DRW-1042` needs:**
  1. `150 m` of `FIB-24C-INST` → `150 × 25.00` = **`3750.00`**
  2. `2 ea` of `PWR-ENC-01` → `2 × 450.00` = **`900.00`**
  3. `10 m` of `UNKNOWN-99` → Not found in Pricebook → skipped from totals and recorded in `warnings`.
- **Final BOQ Total:** `grand_total = 4650.00` (with 1 warning).

---

## 2. Quick Start

### Step 1: Create Virtual Environment & Install Dependencies
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### Step 2: Run the API Server
```bash
uvicorn app.main:app --reload
```
Open Swagger UI at: `http://127.0.0.1:8000/docs`

### Step 3: Run the Test Suite
```bash
pytest -v
```
> Note: Only `test_health` passes out of the box. The contract tests in `tests/test_boq_contract.py` define the expected API behavior and will pass once you implement the endpoints.

---

## 3. What You Need to Build

Organize your code cleanly across the starter folders:
- `app/models/` — SQLAlchemy 2.0 ORM models (`SORItem`, `BOQ`, `BOQLineItem`)
- `app/schemas/` — Pydantic v2 request/response schemas
- `app/repositories/` — Async database queries (no raw DB queries inside routers)
- `app/services/` — Business logic (validation, upsert, BOQ calculation)
- `app/api/v1/` — FastAPI routers & endpoints (mounted at `/api/v1` in `app/main.py`)

---

### Endpoint 1: SOR Pricebook Import — `POST /api/v1/sor/import`
Import or update Pricebook items using a JSON payload.

- **Request Body (`application/json`):**
  ```json
  {
    "items": [
      {
        "sor_code": "FIB-24C-INST",
        "description": "Install 24-core Fiber Optic Cable",
        "unit": "m",
        "unit_rate": "25.00",
        "category": "FIBER"
      }
    ]
  }
  ```
- **Fields per item:**
  - `sor_code` (non-empty string, unique)
  - `description` (non-empty string)
  - `unit` (non-empty string, e.g. `m`, `ea`, `hr`)
  - `unit_rate` (decimal `> 0`)
  - `category` (non-empty string)
- **Rules:**
  - Validate each row individually. Invalid rows must be skipped and reported in `errors` (do not crash the whole import).
  - **Upsert:** If `sor_code` already exists, update its fields; otherwise insert a new record.
- **Expected Response (`200 OK`):**
  ```json
  {
    "inserted": 5,
    "updated": 1,
    "failed": 1,
    "errors": [
      { "row": 3, "sor_code": "BAD-01", "error": "unit_rate must be greater than 0" }
    ]
  }
  ```

---

### Endpoint 2: Calculate BOQ — `POST /api/v1/boq/calculate`
Match a drawing's Engineering Scope items against the Pricebook and save the calculated BOQ.

- **Request Body:**
  ```json
  {
    "drawing_id": "DRW-1042",
    "scope_items": [
      {
        "scope_item_id": "S-01",
        "what": "Install 24-core Fiber Cable",
        "where": "Cabinet A to Pole 4",
        "category": "FIBER",
        "sor_code": "FIB-24C-INST",
        "quantity": "150",
        "unit": "m"
      }
    ]
  }
  ```
- **Rules:**
  1. Batch-fetch all matching `sor_code` records from the Pricebook in a **single query** (avoid N+1 queries).
  2. Use **`Decimal`** for all quantity and currency calculations (never `float`).
  3. Validate `quantity > 0`.
  4. For each valid matched item:
     - `line_total = (quantity * unit_rate)` rounded to 2 decimal places (`ROUND_HALF_UP`).
  5. **Warnings (do not crash):**
     - If `sor_code` is not found in the Pricebook, add a clear message to `warnings` and skip pricing that item.
     - If the scope item's `unit` does not match the Pricebook `unit` (case-insensitive), add a clear message to `warnings` and skip pricing that item.
  6. Persist the calculated BOQ and its line items in the database.
- **Expected Response (`201 Created` or `200 OK`):**
  ```json
  {
    "boq_id": "uuid-string",
    "drawing_id": "DRW-1042",
    "grand_total": "3750.00",
    "items": [
      {
        "scope_item_id": "S-01",
        "sor_code": "FIB-24C-INST",
        "description": "Install 24-core Fiber Optic Cable",
        "category": "FIBER",
        "unit": "m",
        "quantity": "150",
        "unit_rate": "25.00",
        "line_total": "3750.00"
      }
    ],
    "warnings": []
  }
  ```

---

### Endpoint 3: View & Export BOQ
- **`GET /api/v1/boq/{boq_id}`**
  - Return the saved BOQ summary and its line items (`404` if `boq_id` does not exist).
  - Support optional query parameters: `category` (filter items by category), `page` (default `1`), `page_size` (default `20`).
- **`GET /api/v1/boq/{boq_id}/export`**
  - Return the priced BOQ line items as a downloadable **CSV** (`text/csv`, `Content-Disposition: attachment; filename="boq_<boq_id>.csv"`).

---

## 4. Sample Data
Dummy sample JSON files are provided in `data/`:
- [`data/sample_sor_pricebook.json`](data/sample_sor_pricebook.json) (use with `POST /api/v1/sor/import`)
- [`data/sample_scope_request.json`](data/sample_scope_request.json) (use with `POST /api/v1/boq/calculate`)

---

## 5. Submission Checklist
- [ ] Clean separation of **Routers**, **Services**, **Repositories**, and **Models**.
- [ ] All contract tests in `tests/test_boq_contract.py` pass (`pytest -v`).
- [ ] Additional unit/API tests added for edge cases (e.g., invalid quantities, category filtering, 404 handling).
- [ ] GitHub Actions workflow (`.github/workflows/grade.yml`) is green.
