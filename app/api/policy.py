"""app/api/policy.py — Policy calculation and illustration endpoints."""
from __future__ import annotations
import logging, uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.dependencies import get_current_user, get_db
from app.db import repositories
from app.db.orm_models import User
from app.domain.calculation_engine import calculate_illustration
from app.domain.validators import validate_policy_input
from app.schemas.policy import (
    BulkCalculationRequest, BulkJobResponse,
    IllustrationResponse, IllustrationRowResponse,
    PolicyCalculationRequest, ValidationErrorResponse,
    policy_request_to_domain,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/policy", tags=["Policy"])


def _build_response(illus_orm) -> IllustrationResponse:
    from app.core.security import decrypt_pii
    return IllustrationResponse(
        illustration_id=illus_orm.id,
        date_of_birth=decrypt_pii(illus_orm.encrypted_dob),
        gender=illus_orm.gender,
        sum_assured=illus_orm.sum_assured,
        modal_premium=illus_orm.modal_premium,
        premium_frequency=illus_orm.premium_frequency,
        pt=illus_orm.pt, ppt=illus_orm.ppt,
        age_at_entry=illus_orm.age_at_entry,
        irr=illus_orm.irr,
        rows=[
            IllustrationRowResponse(
                policy_year=r.policy_year, premium=r.premium,
                sum_assured=r.sum_assured, bonus_rate=r.bonus_rate,
                bonus_amount=r.bonus_amount, total_benefit=r.total_benefit,
                net_cashflow=r.net_cashflow,
            ) for r in illus_orm.rows
        ],
    )


@router.post(
    "/calculate",
    response_model=IllustrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Calculate benefit illustration (matches Excel output)",
    responses={422: {"model": ValidationErrorResponse}},
)
def calculate_policy(
    req: PolicyCalculationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    domain_input = policy_request_to_domain(req)
    errors = validate_policy_input(domain_input)
    if errors:
        raise HTTPException(status_code=422, detail={"errors": errors})
    result = calculate_illustration(domain_input)
    illus_orm = repositories.save_illustration(db, current_user.id, result)
    return _build_response(illus_orm)


@router.get("/illustrations/{illustration_id}", response_model=IllustrationResponse)
def get_illustration(
    illustration_id: int, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    illus = repositories.get_illustration_by_id(db, illustration_id, current_user.id)
    if not illus:
        raise HTTPException(status_code=404, detail="Illustration not found.")
    return _build_response(illus)


@router.get("/illustrations", summary="List saved illustrations")
def list_illustrations(
    skip: int = 0, limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = repositories.get_user_illustrations(db, current_user.id, skip=skip, limit=limit)
    return [{"illustration_id": i.id, "pt": i.pt, "ppt": i.ppt,
             "sum_assured": i.sum_assured, "irr": i.irr,
             "created_at": i.created_at.isoformat()} for i in items]


@router.post("/bulk-calculate", status_code=status.HTTP_202_ACCEPTED,
             summary="Submit a bulk calculation job (runs in background thread)")
def bulk_calculate(
    req: BulkCalculationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.domain.tasks import submit_bulk_job
    job_id = req.idempotency_key or str(uuid.uuid4())
    repositories.create_bulk_job(db, job_id, current_user.id, len(req.records))
    all_records = [r.model_dump(mode="json") for r in req.records]
    submit_bulk_job(job_id, all_records)
    return {"job_id": job_id, "total_records": len(req.records), "status": "pending"}


@router.get("/bulk-status/{job_id}", response_model=BulkJobResponse)
def bulk_status(
    job_id: str, db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = repositories.get_bulk_job(db, job_id, current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return BulkJobResponse(job_id=job.job_id, status=job.status,
                           total_records=job.total_records,
                           processed_records=job.processed_records,
                           error_records=job.error_records)