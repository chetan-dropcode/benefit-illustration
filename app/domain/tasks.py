"""
app/domain/tasks.py
────────────────────
Bulk processing without Celery/Redis.

For local runs, bulk jobs are processed synchronously in the background
using Python's built-in threading. No Redis required.

For production scale (millions of records), replace the thread-based
approach with Celery + Redis by installing:
  pip install celery redis
"""
from __future__ import annotations
import logging
import threading
from typing import Any

logger = logging.getLogger(__name__)
BATCH_SIZE = 1000


def process_bulk_batch_sync(job_id: str, records: list[dict[str, Any]]) -> None:
    """Process bulk records synchronously (used in background thread)."""
    from app.db.database import SessionLocal
    from app.db import repositories
    from app.domain.calculation_engine import calculate_illustration
    from app.domain.validators import validate_policy_input
    from app.schemas.policy import PolicyCalculationRequest, policy_request_to_domain

    db = SessionLocal()
    success, errors = 0, 0
    try:
        for record in records:
            try:
                req = PolicyCalculationRequest(**record)
                domain_input = policy_request_to_domain(req)
                errs = validate_policy_input(domain_input)
                if errs:
                    repositories.save_bulk_error(db, job_id, record, errs)
                    errors += 1
                    continue
                result = calculate_illustration(domain_input)
                repositories.save_illustration_result(db, job_id, result)
                success += 1
            except Exception as exc:
                repositories.save_bulk_error(db, job_id, record, [str(exc)])
                errors += 1
        repositories.update_bulk_job_progress(db, job_id, success, errors)
    finally:
        db.close()


def submit_bulk_job(job_id: str, all_records: list[dict[str, Any]]) -> None:
    """Submit a bulk job to run in a background thread."""
    def _run():
        for i in range(0, len(all_records), BATCH_SIZE):
            batch = all_records[i: i + BATCH_SIZE]
            process_bulk_batch_sync(job_id, batch)
        logger.info("Bulk job %s complete.", job_id)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    logger.info("Bulk job %s started in background thread (%d records).", job_id, len(all_records))