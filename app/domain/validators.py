"""
app/domain/validators.py
─────────────────────────
Exactly 5 input validations as read from the reference Excel 'Inputs' sheet.

Validation 1 — Range checks:
  PPT:     Min 5,     Max 10
  PT:      Min 10,    Max 20
  Premium: Min 10,000 Max 50,000

Validation 2 — PT must be strictly greater than PPT (PT > PPT)

Validation 3 — Premium Frequency must be: Yearly | Half-Yearly | Monthly

Validation 4 — Sum Assured: must be >= 10 × modal_premium AND <= 5,000,000

Validation 5 — Age: Min 23 and Max 56 (ACB logic)
"""
from __future__ import annotations

import logging
from datetime import date

from app.domain.models import PolicyInput, PremiumFrequency
from app.core.security import mask_dob

logger = logging.getLogger(__name__)


# ─── ACB Age Calculation ─────────────────────────────────────────────────────

def calculate_acb_age(dob: date, as_of: date | None = None) -> int:
    """Age Completed Birthday (ACB): number of complete years since birth."""
    reference = as_of or date.today()
    age = reference.year - dob.year
    if (reference.month, reference.day) < (dob.month, dob.day):
        age -= 1
    return age


# ─── Validation 1: Range checks ──────────────────────────────────────────────

def validate_ranges(inp: PolicyInput) -> None:
    """PPT 5–10, PT 10–20, Premium 10,000–50,000."""
    errors = []
    if not (5 <= inp.ppt <= 10):
        errors.append(f"PPT must be between 5 and 10. Got: {inp.ppt}.")
    if not (10 <= inp.pt <= 20):
        errors.append(f"PT must be between 10 and 20. Got: {inp.pt}.")
    if not (10_000 <= inp.modal_premium <= 50_000):
        errors.append(
            f"Premium must be between ₹10,000 and ₹50,000. Got: ₹{inp.modal_premium:,.0f}."
        )
    if errors:
        raise ValueError(" | ".join(errors))


# ─── Validation 2: PT > PPT ───────────────────────────────────────────────────

def validate_pt_greater_than_ppt(inp: PolicyInput) -> None:
    """Policy term must be strictly greater than premium payment term."""
    if inp.pt <= inp.ppt:
        raise ValueError(
            f"PT ({inp.pt}) must be greater than PPT ({inp.ppt})."
        )


# ─── Validation 3: Premium Frequency ─────────────────────────────────────────

def validate_premium_frequency(inp: PolicyInput) -> None:
    """Frequency must be Yearly, Half-Yearly, or Monthly."""
    allowed = {f.value for f in PremiumFrequency}
    freq_val = inp.premium_frequency.value if hasattr(inp.premium_frequency, "value") else inp.premium_frequency
    if freq_val not in allowed:
        raise ValueError(
            f"Premium frequency must be one of {sorted(allowed)}. Got: {freq_val!r}."
        )


# ─── Validation 4: Sum Assured ────────────────────────────────────────────────

def validate_sum_assured(inp: PolicyInput) -> None:
    """SA must be >= 10 × modal_premium AND <= 5,000,000."""
    min_sa = 10 * inp.modal_premium
    max_sa = 5_000_000
    if inp.sum_assured < min_sa:
        raise ValueError(
            f"Sum Assured (₹{inp.sum_assured:,.0f}) must be at least "
            f"10× the modal premium (₹{min_sa:,.0f})."
        )
    if inp.sum_assured > max_sa:
        raise ValueError(
            f"Sum Assured (₹{inp.sum_assured:,.0f}) cannot exceed ₹{max_sa:,.0f}."
        )


# ─── Validation 5: Age ────────────────────────────────────────────────────────

def validate_age(inp: PolicyInput) -> None:
    """Age at entry: Min 23, Max 56 (ACB logic). Sets inp.age_at_entry."""
    age = calculate_acb_age(inp.date_of_birth)
    inp.age_at_entry = age
    logger.debug("ACB age for DOB %s = %d", mask_dob(str(inp.date_of_birth)), age)
    if not (23 <= age <= 56):
        raise ValueError(
            f"Age at entry must be between 23 and 56 years. Calculated ACB age: {age}."
        )


# ─── Master validator — runs all 5 ───────────────────────────────────────────

def validate_policy_input(inp: PolicyInput) -> list[str]:
    """
    Run all 5 validations in order.
    Returns a list of error messages (empty = all passed).
    Sets inp.age_at_entry as a side-effect of validate_age.
    """
    errors: list[str] = []
    for validator in [
        validate_ranges,
        validate_pt_greater_than_ppt,
        validate_premium_frequency,
        validate_sum_assured,
        validate_age,
    ]:
        try:
            validator(inp)
        except ValueError as exc:
            errors.append(str(exc))
    return errors