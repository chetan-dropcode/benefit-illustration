"""
app/db/repositories.py — Data Access Layer.
PII is encrypted BEFORE calling these functions.
"""
from __future__ import annotations
import json, logging
from typing import Any
from sqlalchemy.orm import Session
from app.core.security import encrypt_pii, decrypt_pii, hash_password
from app.db.orm_models import BulkError, BulkJob, Illustration, IllustrationRow, User
from app.domain.models import IllustrationResult

logger = logging.getLogger(__name__)


# ─── User ─────────────────────────────────────────────────────────────────────

def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()

def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id).first()

def create_user(db: Session, email: str, password: str, name: str, dob: str, mobile: str) -> User:
    user = User(
        email=email,
        hashed_password=hash_password(password),
        encrypted_name=encrypt_pii(name),
        encrypted_dob=encrypt_pii(dob),
        encrypted_mobile=encrypt_pii(mobile),
    )
    db.add(user); db.commit(); db.refresh(user)
    logger.info("User created id=%d email=%s", user.id, email)
    return user

def get_decrypted_user_pii(user: User) -> dict[str, str]:
    return {
        "name":   decrypt_pii(user.encrypted_name),
        "dob":    decrypt_pii(user.encrypted_dob),
        "mobile": decrypt_pii(user.encrypted_mobile),
    }


# ─── Illustration ─────────────────────────────────────────────────────────────

def save_illustration(db: Session, user_id: int, result: IllustrationResult,
                      bulk_job_id: str | None = None) -> Illustration:
    inp = result.policy_input
    illus = Illustration(
        user_id=user_id,
        gender=inp.gender.value,
        sum_assured=inp.sum_assured,
        modal_premium=inp.modal_premium,
        premium_frequency=inp.premium_frequency.value,
        pt=inp.pt,
        ppt=inp.ppt,
        age_at_entry=inp.age_at_entry,
        irr=result.irr,
        encrypted_dob=encrypt_pii(str(inp.date_of_birth)),
        bulk_job_id=bulk_job_id,
    )
    db.add(illus); db.flush()

    for row in result.rows:
        db.add(IllustrationRow(
            illustration_id=illus.id,
            policy_year=row.policy_year,
            premium=row.premium,
            sum_assured=row.sum_assured,
            bonus_rate=row.bonus_rate,
            bonus_amount=row.bonus_amount,
            total_benefit=row.total_benefit,
            net_cashflow=row.net_cashflow,
        ))
    db.commit(); db.refresh(illus)
    return illus

def get_illustration_by_id(db: Session, illustration_id: int, user_id: int) -> Illustration | None:
    return (db.query(Illustration)
            .filter(Illustration.id == illustration_id, Illustration.user_id == user_id)
            .first())

def get_user_illustrations(db: Session, user_id: int, skip: int = 0, limit: int = 20) -> list[Illustration]:
    return (db.query(Illustration)
            .filter(Illustration.user_id == user_id)
            .order_by(Illustration.created_at.desc())
            .offset(skip).limit(limit).all())


# ─── Bulk jobs ────────────────────────────────────────────────────────────────

def create_bulk_job(db: Session, job_id: str, user_id: int, total_records: int) -> BulkJob:
    job = BulkJob(job_id=job_id, user_id=user_id, total_records=total_records, status="pending")
    db.add(job); db.commit(); db.refresh(job)
    return job

def get_bulk_job(db: Session, job_id: str, user_id: int) -> BulkJob | None:
    return db.query(BulkJob).filter(BulkJob.job_id == job_id, BulkJob.user_id == user_id).first()

def update_bulk_job_progress(db: Session, job_id: str, success: int, errors: int) -> None:
    job = db.query(BulkJob).filter(BulkJob.job_id == job_id).first()
    if job:
        job.processed_records += success
        job.error_records += errors
        job.status = "done" if (job.processed_records + job.error_records) >= job.total_records else "running"
        db.commit()

def save_illustration_result(db: Session, job_id: str, result: IllustrationResult) -> None:
    job = db.query(BulkJob).filter(BulkJob.job_id == job_id).first()
    if job:
        save_illustration(db, job.user_id, result, bulk_job_id=job_id)

def save_bulk_error(db: Session, job_id: str, record: dict[str, Any], errors: list[str]) -> None:
    safe = {k: v for k, v in record.items() if k not in ("customer_name", "date_of_birth", "mobile_number")}
    db.add(BulkError(job_id=job_id, record_data=json.dumps(safe), error_messages="; ".join(errors)))
    db.commit()