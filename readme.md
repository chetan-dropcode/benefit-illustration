# Benefit Illustration Module

A scalable, secure, and extensible backend system to generate insurance benefit illustrations — with a minimal React frontend. Matches the reference Excel sheet exactly.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.10+ · FastAPI |
| Frontend | React 18 · Vite |
| Database | SQLite (default, zero setup) · PostgreSQL (optional) |
| Auth | JWT Bearer tokens · OAuth2 |
| Security | Fernet encryption (PII) · bcrypt (passwords) |
| Rate Limiting | slowapi (60 req/min API · 10 req/min auth) |
| Testing | pytest · 78 tests |

---

## Project Structure

```
benefit_illustration/
│
├── app/                          Backend (Python / FastAPI)
│   ├── main.py                   App entry point + rate limiting
│   ├── api/
│   │   ├── auth.py               POST /auth/register, POST /auth/login
│   │   └── policy.py             POST /policy/calculate, GET /policy/illustrations
│   ├── core/
│   │   ├── config.py             Environment config (reads .env)
│   │   ├── security.py           JWT · Fernet PII encryption · bcrypt · masking
│   │   └── dependencies.py       FastAPI dependency injection (get_db, get_current_user)
│   ├── db/
│   │   ├── database.py           SQLAlchemy engine (SQLite / PostgreSQL)
│   │   ├── orm_models.py         Normalized ORM tables with indexing
│   │   └── repositories.py       Data access layer (all DB operations)
│   ├── domain/                   Business logic — isolated from transport layer
│   │   ├── models.py             Pure Python dataclasses (no ORM/HTTP imports)
│   │   ├── validators.py         All 5 input validations from Excel
│   │   ├── calculation_engine.py Deterministic illustration engine + IRR
│   │   └── tasks.py              Bulk processing (background threads)
│   └── schemas/
│       ├── auth.py               Pydantic schemas for auth endpoints
│       └── policy.py             Pydantic schemas for policy endpoints
│
├── frontend/                     React UI (Vite)
│   ├── package.json
│   ├── vite.config.js            Dev proxy → backend at :8000
│   ├── index.html
│   └── src/
│       ├── main.jsx              React entry point
│       ├── App.jsx               Root component (routing between views)
│       ├── api.js                Axios API client with JWT interceptor
│       ├── index.css             Global styles
│       └── components/
│           ├── Auth.jsx          Login + Register forms
│           ├── PolicyForm.jsx    Policy input form (matches Excel inputs)
│           ├── IllustrationTable.jsx  20-row output table (matches Excel)
│           └── History.jsx       List of past illustrations
│
├── tests/
│   ├── test_validators.py        30 tests — all 5 Excel validations + ACB age
│   ├── test_calculation_engine.py  25 tests — verified against Excel output
│   └── test_api.py               23 tests — auth, CRUD, security isolation
│
├── setup.py                      One-time setup: generates .env + creates DB
├── run.py                        Windows-friendly server launcher
├── requirements.txt
├── SCALABILITY.md                Production scalability design document
└── .env.example                  Config template
```

---

## Quick Start

### Backend

```bash
# 1. Create and activate virtual environment
python -m venv projenv
projenv\Scripts\activate        # Windows
# source projenv/bin/activate   # Mac/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. One-time setup (generates .env + creates database)
python setup.py

# 4. Start the backend
uvicorn app.main:app --reload
```

Backend runs at: **http://127.0.0.1:8000**
Swagger UI: **http://127.0.0.1:8000/docs**

---

### Frontend

Open a **new terminal** (keep the backend running):

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at: **http://localhost:3000**

---

## API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/auth/register` | No | Register user (PII encrypted at rest) |
| POST | `/auth/login` | No | Login → get JWT token |
| POST | `/policy/calculate` | JWT | Run benefit illustration (matches Excel) |
| GET | `/policy/illustrations/{id}` | JWT | Fetch saved illustration by ID |
| GET | `/policy/illustrations` | JWT | List your illustrations |
| POST | `/policy/bulk-calculate` | JWT | Submit bulk job (background thread) |
| GET | `/policy/bulk-status/{job_id}` | JWT | Poll bulk job status |
| GET | `/health` | No | Health check |
| GET | `/docs` | No | Swagger / OpenAPI UI |

---

## Input Validations (5 rules from Excel)

| # | Field | Rule |
|---|-------|------|
| 1 | PPT / PT / Premium | PPT: 5–10 · PT: 10–20 · Premium: ₹10,000–₹50,000 |
| 2 | PT vs PPT | PT must be strictly greater than PPT |
| 3 | Premium Frequency | Must be: `Yearly` / `Half-Yearly` / `Monthly` |
| 4 | Sum Assured | ≥ 10× modal_premium AND ≤ ₹50,00,000 |
| 5 | Age | Min 23 and Max 56 (ACB — Age Completed Birthday) |

---

## Calculation Logic (Excel Illustration sheet)

**Fixed 20-year bonus rate schedule:**

| Year | Rate | Year | Rate |
|------|------|------|------|
| 1 | 2.50% | 11 | 3.00% |
| 2 | 3.00% | 12 | 2.50% |
| 3 | 3.50% | 13 | 3.00% |
| 4 | 3.50% | 14 | 3.00% |
| 5 | 3.50% | 15 | 2.50% |
| 6 | 3.50% | 16 | 5.00% |
| 7 | 3.00% | 17 | 4.00% |
| 8 | 3.00% | 18 | 4.50% |
| 9 | 3.00% | 19 | 4.00% |
| 10 | 3.00% | 20 | 25.00% ← terminal bonus |

**Formulas:**
- `Bonus Amount` = Sum Assured × Bonus Rate / 100
- `Total Benefit` = Sum Assured + Σ(all 20 bonus amounts) = SA × 1.88
- `Net Cashflow` = −Premium (during PPT) · +Total Benefit (at PT) · 0 (otherwise)
- `IRR` = `numpy_financial.irr(net_cashflows)`

**Excel verification:**  
SA = ₹12,00,000 · Premium = ₹80,000 · PT = 18 · PPT = 10  
→ Total Benefit = **₹22,56,000** ✅ · IRR = **8.4%** ✅

---

## Security Design

| Concern | Implementation |
|---------|---------------|
| Password storage | bcrypt hash (one-way, salted) |
| PII at rest (name, DOB, mobile) | Fernet symmetric encryption |
| PII in logs | Always masked: `R**** S****`, `98XXXXXX10` |
| PII in API responses | Masked hints only (never raw values) |
| Auth tokens | JWT HS256, configurable expiry |
| Secrets | All in `.env` — never hardcoded |
| Rate limiting | 60 req/min (API) · 10 req/min (auth) per IP |
| Input validation | Pydantic + 5 domain-level validators |

---

## Database Design

**Tables:**

| Table | Purpose | Key Indexes |
|-------|---------|-------------|
| `users` | Auth credentials + encrypted PII | `UNIQUE(email)` |
| `illustrations` | One calculation run per policy | `INDEX(user_id)` |
| `illustration_rows` | 20 year-wise rows per illustration | `INDEX(illustration_id)` |
| `bulk_jobs` | Async bulk job tracking | `UNIQUE(job_id)` |
| `bulk_errors` | Failed records in bulk jobs | `INDEX(job_id)` |

**Sensitive data masking strategy:**  
PII fields (`encrypted_name`, `encrypted_dob`, `encrypted_mobile`) are stored as Fernet ciphertext. The encryption key lives only in `.env`. Raw PII never touches the database or log files.

---

## Running Tests

```bash
pytest tests/ -v
```

All **78 tests** should pass (no database or internet required).

```
tests/test_validators.py         30 tests  ← all 5 validations + ACB
tests/test_calculation_engine.py 25 tests  ← verified against Excel
tests/test_api.py                23 tests  ← auth, CRUD, security
```

---

## Scalability

See **[SCALABILITY.md](./SCALABILITY.md)** for the full production design covering:
- Celery + Redis async queue for millions of records
- Horizontal scaling of the stateless calculation engine
- PostgreSQL read replicas + bulk insert optimisation
- Caching strategy (lru_cache + Redis)
- Idempotency and retry handling
- Production architecture diagram

**Current bulk throughput estimate:**
- 1 Python worker: ~10,000 calculations/second
- 8 workers × 4 CPUs: ~320,000 calculations/second
- 1 million records: ~3 seconds compute + DB write time

---

## Switch to PostgreSQL (optional)

```bash
# Install driver
pip install psycopg2-binary

# Create the database
psql -U postgres -c "CREATE DATABASE benefit_illustration;"

# Update .env
DATABASE_URL=postgresql://postgres:yourpassword@localhost:5432/benefit_illustration

# Re-run setup to create tables
python setup.py
```

---

## Environment Variables (.env)

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | SQLAlchemy connection string | `sqlite:///./benefit_illustration.db` |
| `SECRET_KEY` | JWT signing key (min 32 chars) | auto-generated by setup.py |
| `ALGORITHM` | JWT algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token TTL | `60` |
| `ENCRYPTION_KEY` | Fernet key for PII encryption | auto-generated by setup.py |
| `APP_ENV` | `development` / `production` | `development` |
| `LOG_LEVEL` | Python logging level | `INFO` |

> ⚠️ Never commit `.env` to version control. Add it to `.gitignore`.

---

## Frontend Pages

| Page | Route | Description |
|------|-------|-------------|
| Login | `/` (unauthenticated) | Email + password login |
| Register | `/` (toggle) | Create account (PII never stored in plaintext) |
| New Calculation | `/` (authenticated) | Policy input form → generate illustration |
| Illustration Result | auto-shown after calculate | 20-row table matching Excel output |
| History | History tab | All past illustrations with IRR badges |