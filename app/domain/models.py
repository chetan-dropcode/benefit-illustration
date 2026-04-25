"""
app/domain/models.py  —  Pure domain models matching the reference Excel exactly.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class PremiumFrequency(str, Enum):
    YEARLY      = "Yearly"
    HALF_YEARLY = "Half-Yearly"
    MONTHLY     = "Monthly"


class Gender(str, Enum):
    MALE   = "M"
    FEMALE = "F"


FREQUENCY_INSTALLMENTS: dict[PremiumFrequency, int] = {
    PremiumFrequency.YEARLY:      1,
    PremiumFrequency.HALF_YEARLY: 2,
    PremiumFrequency.MONTHLY:     12,
}

# Fixed 20-year Bonus Rate Schedule (%) — read directly from Illustration sheet
# Yr 1-10:  2.5, 3, 3.5, 3.5, 3.5, 3.5, 3, 3, 3, 3
# Yr 11-20: 3, 2.5, 3, 3, 2.5, 5, 4, 4.5, 4, 25
BONUS_RATE_SCHEDULE: list[float] = [
    2.50, 3.00, 3.50, 3.50, 3.50, 3.50, 3.00, 3.00, 3.00, 3.00,
    3.00, 2.50, 3.00, 3.00, 2.50, 5.00, 4.00, 4.50, 4.00, 25.00,
]

ILLUSTRATION_YEARS = 20


@dataclass
class PolicyInput:
    date_of_birth: date
    gender: Gender
    sum_assured: float
    modal_premium: float
    premium_frequency: PremiumFrequency
    pt: int           # Policy Term
    ppt: int          # Premium Payment Term
    customer_name: str = ""
    mobile_number: str = ""
    age_at_entry: int = 0


@dataclass
class IllustrationRow:
    policy_year: int
    premium: float
    sum_assured: float
    bonus_rate: float
    bonus_amount: float
    total_benefit: float
    net_cashflow: float


@dataclass
class IllustrationResult:
    policy_input: PolicyInput
    rows: list[IllustrationRow]
    irr: float   # e.g. 8.4 means 8.4%