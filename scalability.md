# Scalability & Performance Design

This document covers the scalability approach required by the assignment
for handling millions of records per bulk run.

---

## Current Implementation (Local / Dev)

- **Single-record calculation:** FastAPI endpoint → domain engine → SQLite
- **Bulk processing:** Python background thread, batches of 1,000 records
- **Database:** SQLite (zero-setup for dev); swap to PostgreSQL for production

---

## Production Scale Design (Millions of Records)

### 1. Asynchronous Processing — Queue + Workers

```
Client → POST /policy/bulk-calculate
           ↓
       FastAPI (job_id returned immediately)
           ↓
       Redis Queue (Celery broker)
           ↓
    ┌──────┴──────┐
  Worker1       Worker2  ...  WorkerN    (horizontally scalable)
    ↓               ↓
  Batch 1-1000   Batch 1001-2000
    ↓
  PostgreSQL (results stored)
           ↓
Client → GET /policy/bulk-status/{job_id}  (poll until done)
```

**Why queues?**
- Decouples submission from execution
- Workers can be scaled independently
- Failed batches can be retried without re-submitting the whole job
- Job survives server restarts (messages persist in Redis)

**Enable Celery (production):**
```bash
pip install celery redis
# In tasks.py, replace threading with @celery_app.task
celery -A app.core.celery_app worker --concurrency=8
```

---

### 2. Batch Processing vs Streaming

| Approach | Use When | Pros | Cons |
|----------|----------|------|------|
| **Batch** (current) | Known dataset, scheduled runs | Simple, predictable memory | Latency before first result |
| **Streaming** | Real-time feed, unknown size | Low latency, constant memory | Complex orchestration |

**Recommendation:** Batch processing in chunks of 1,000–5,000 records is optimal for insurance illustrations — predictable input size, runs nightly/weekly.

---

### 3. Horizontal Scaling of Calculation Engine

The calculation engine is a **pure function** — no shared state, no DB calls:

```python
result = calculate_illustration(policy_input)  # stateless
```

This means it can be:
- Run in parallel across N CPU cores (`multiprocessing.Pool`)
- Distributed across N worker machines (Celery)
- Containerised and auto-scaled on Kubernetes

**Throughput estimate:**
- 1 worker: ~10,000 calculations/second (pure Python, no I/O)
- 8 workers × 4 CPUs: ~320,000 calculations/second
- 1 million records: ~3 seconds compute time (bottleneck is DB writes)

---

### 4. Database Read/Write Optimisation

**Indexes (already applied):**
```sql
CREATE INDEX ix_illustrations_user_id ON illustrations(user_id);
CREATE INDEX ix_illustration_rows_illustration_id ON illustration_rows(illustration_id);
CREATE UNIQUE INDEX uq_bulk_job_id ON bulk_jobs(job_id);
```

**Bulk insert (for million-record runs):**
```python
# Instead of one INSERT per row:
db.bulk_insert_mappings(IllustrationRow, [row.__dict__ for row in rows])
db.commit()
```

**Read separation:**
- Use PostgreSQL read replicas for GET /illustrations queries
- Primary replica handles all writes from bulk workers
- Connection pooling: PgBouncer (pool_size=20, max_overflow=40)

**Partitioning:**
```sql
-- Partition illustration_rows by illustration_id range for fast bulk queries
CREATE TABLE illustration_rows_2024 PARTITION OF illustration_rows
  FOR VALUES FROM (1) TO (10000000);
```

---

### 5. Caching

| Layer | What to Cache | TTL |
|-------|--------------|-----|
| In-memory (Python `lru_cache`) | Settings, bonus rate schedule | Forever (immutable) |
| Redis | Illustration results by ID | 1 hour |
| HTTP | `GET /illustrations/{id}` response | `Cache-Control: max-age=3600` |

The **bonus rate schedule** (20 hardcoded rates) is already cached via the module-level list — no DB lookup needed.

---

### 6. Idempotency & Retry Handling

Every bulk job accepts an `idempotency_key`:

```json
POST /policy/bulk-calculate
{
  "idempotency_key": "batch-2024-01-15-run-001",
  "records": [...]
}
```

- If the same key is submitted twice, the second request returns the existing job (no duplicate processing)
- Individual batch tasks retry up to 3 times with 30-second backoff on transient failures
- Failed records are stored in `bulk_errors` table with their error messages for later inspection

---

### 7. Rate Limiting (Implemented)

Rate limiting is applied at the API layer using `slowapi`:

| Endpoint | Limit |
|----------|-------|
| `POST /auth/register` | 10 requests/minute per IP |
| `POST /auth/login` | 10 requests/minute per IP |
| All other endpoints | 60 requests/minute per IP |

Returns `HTTP 429 Too Many Requests` when exceeded.

For production, move rate limiting to an API Gateway (AWS API Gateway, Kong, Nginx) to enforce limits before requests reach the application server.

---

### 8. Sensitive Data Masking Strategy

| Field | Storage | In Logs | In API Response |
|-------|---------|---------|----------------|
| Name | Fernet-encrypted ciphertext | `R**** S****` | Masked hint only |
| DOB | Fernet-encrypted ciphertext | `****-05-**` | Decrypted only for owner |
| Mobile | Fernet-encrypted ciphertext | `98XXXXXX10` | Masked hint only |
| Password | bcrypt hash (one-way) | Never logged | Never returned |

**Fernet encryption:**
- Symmetric key stored in `ENCRYPTION_KEY` environment variable (never in code)
- Key rotation: re-encrypt all PII fields with new key (script provided separately)
- The key itself should be stored in a secrets manager (AWS Secrets Manager / HashiCorp Vault) in production

---

### 9. Summary Architecture (Production)

```
                    ┌─────────────────┐
                    │   Load Balancer │
                    │  (Nginx / ALB)  │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              ↓              ↓              ↓
         FastAPI #1     FastAPI #2    FastAPI #3    (stateless, N instances)
              │              │              │
              └──────────────┼──────────────┘
                             │
                    ┌────────┴────────┐
                    │  Redis (Queue   │
                    │  + Rate Limit)  │
                    └────────┬────────┘
                             │
         ┌───────────────────┼───────────────────┐
         ↓                   ↓                   ↓
    Celery Worker 1    Celery Worker 2    Celery Worker N
    (Calculation)      (Calculation)      (Calculation)
         │                   │                   │
         └───────────────────┼───────────────────┘
                             │
                    ┌────────┴────────┐
                    │  PostgreSQL     │
                    │  Primary +      │
                    │  Read Replicas  │
                    └─────────────────┘
```