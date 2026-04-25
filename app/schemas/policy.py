"""
app/schemas/policy.py — Request/response schemas matching the Excel inputs/outputs.
"""
from __future__ import annotations
from datetime import date
from pydantic import BaseModel, Field, model_validator
from app.domain.models import PolicyInput, PremiumFrequency, Gender


# ─── Request ─────────────────────────────────────────────────────────────────

class PolicyCalculationRequest(BaseModel):
    # Customer PII
    customer_name: str = Field(min_length=2, max_length=100)
    date_of_birth: date
    mobile_number: str = Field(min_length=10, max_length=15)
    gender: Gender

    # Policy details (mirrors Inputs sheet)
    sum_assured: float     = Field(gt=0, description="Sum Assured in ₹")
    modal_premium: float   = Field(gt=0, description="Modal/Annual Premium in ₹")
    premium_frequency: PremiumFrequency
    pt: int                = Field(ge=1, le=30, description="Policy Term in years")
    ppt: int               = Field(ge=1, le=30, description="Premium Payment Term in years")

    @model_validator(mode="after")
    def pt_gt_ppt(self) -> "PolicyCalculationRequest":
        if self.pt <= self.ppt:
            raise ValueError("PT must be greater than PPT.")
        return self


class BulkCalculationRequest(BaseModel):
    records: list[PolicyCalculationRequest] = Field(min_length=1, max_length=500_000)
    idempotency_key: str | None = None


# ─── Response ─────────────────────────────────────────────────────────────────

class IllustrationRowResponse(BaseModel):
    policy_year: int
    premium: float
    sum_assured: float
    bonus_rate: float
    bonus_amount: float
    total_benefit: float
    net_cashflow: float

    model_config = {"from_attributes": True}


class IllustrationResponse(BaseModel):
    illustration_id: int
    date_of_birth: str
    gender: str
    sum_assured: float
    modal_premium: float
    premium_frequency: str
    pt: int
    ppt: int
    age_at_entry: int
    irr: float
    rows: list[IllustrationRowResponse]

    model_config = {"from_attributes": True}


class BulkJobResponse(BaseModel):
    job_id: str
    status: str
    total_records: int
    processed_records: int
    error_records: int

    model_config = {"from_attributes": True}


class ValidationErrorResponse(BaseModel):
    errors: list[str]


# ─── Domain mapper ────────────────────────────────────────────────────────────

def policy_request_to_domain(req: PolicyCalculationRequest) -> PolicyInput:
    return PolicyInput(
        customer_name=req.customer_name,
        date_of_birth=req.date_of_birth,
        mobile_number=req.mobile_number,
        gender=req.gender,
        sum_assured=req.sum_assured,
        modal_premium=req.modal_premium,
        premium_frequency=req.premium_frequency,
        pt=req.pt,
        ppt=req.ppt,
    )