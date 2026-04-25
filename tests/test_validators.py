"""
tests/test_validators.py — Tests for all 5 validations matching the reference Excel.
"""
from __future__ import annotations
from datetime import date, timedelta
import pytest
from app.domain.models import PolicyInput, PremiumFrequency, Gender
from app.domain.validators import (
    calculate_acb_age, validate_ranges, validate_pt_greater_than_ppt,
    validate_premium_frequency, validate_sum_assured, validate_age,
    validate_policy_input,
)


def _inp(**overrides) -> PolicyInput:
    defaults = dict(
        customer_name="Test User", date_of_birth=date(1990, 6, 1),
        mobile_number="9876543210", gender=Gender.MALE,
        sum_assured=1_200_000, modal_premium=30_000,
        premium_frequency=PremiumFrequency.YEARLY, pt=18, ppt=10,
    )
    defaults.update(overrides)
    return PolicyInput(**defaults)


# ─── ACB Age ──────────────────────────────────────────────────────────────────

class TestACBAge:
    def test_birthday_passed(self):
        assert calculate_acb_age(date(1999, 12, 12), as_of=date(2025, 6, 1)) == 25

    def test_birthday_not_yet(self):
        assert calculate_acb_age(date(1999, 12, 12), as_of=date(2025, 1, 1)) == 25

    def test_exact_birthday(self):
        assert calculate_acb_age(date(1990, 6, 1), as_of=date(2025, 6, 1)) == 35

    def test_one_day_before_birthday(self):
        assert calculate_acb_age(date(1990, 6, 2), as_of=date(2025, 6, 1)) == 34

    def test_sample_dob(self):
        # DOB 1999/12/12 → age 25 in mid-2025
        age = calculate_acb_age(date(1999, 12, 12), as_of=date(2025, 6, 1))
        assert age == 25


# ─── Validation 1: Range checks ───────────────────────────────────────────────

class TestValidateRanges:
    def test_valid(self):
        validate_ranges(_inp(ppt=10, pt=18, modal_premium=30_000))

    def test_ppt_below_min(self):
        with pytest.raises(ValueError, match="PPT"):
            validate_ranges(_inp(ppt=4, pt=15))

    def test_ppt_above_max(self):
        with pytest.raises(ValueError, match="PPT"):
            validate_ranges(_inp(ppt=11, pt=15))

    def test_pt_below_min(self):
        with pytest.raises(ValueError, match="PT"):
            validate_ranges(_inp(pt=9, ppt=7))

    def test_pt_above_max(self):
        with pytest.raises(ValueError, match="PT"):
            validate_ranges(_inp(pt=21, ppt=10))

    def test_premium_below_min(self):
        with pytest.raises(ValueError, match="Premium"):
            validate_ranges(_inp(modal_premium=9_999, sum_assured=200_000))

    def test_premium_above_max(self):
        with pytest.raises(ValueError, match="Premium"):
            validate_ranges(_inp(modal_premium=50_001, sum_assured=600_000))

    def test_ppt_boundary_min(self):
        validate_ranges(_inp(ppt=5, pt=10, modal_premium=30_000))

    def test_ppt_boundary_max(self):
        validate_ranges(_inp(ppt=10, pt=18, modal_premium=30_000))

    def test_premium_boundary(self):
        validate_ranges(_inp(modal_premium=10_000, sum_assured=200_000))
        validate_ranges(_inp(modal_premium=50_000, sum_assured=1_000_000))


# ─── Validation 2: PT > PPT ──────────────────────────────────────────────────

class TestValidatePTGreaterThanPPT:
    def test_valid(self):
        validate_pt_greater_than_ppt(_inp(pt=18, ppt=10))

    def test_equal_fails(self):
        with pytest.raises(ValueError, match="greater than"):
            validate_pt_greater_than_ppt(_inp(pt=10, ppt=10))

    def test_pt_less_than_ppt_fails(self):
        with pytest.raises(ValueError, match="greater than"):
            validate_pt_greater_than_ppt(_inp(pt=8, ppt=10))

    def test_pt_one_more_than_ppt(self):
        validate_pt_greater_than_ppt(_inp(pt=11, ppt=10))


# ─── Validation 3: Premium Frequency ─────────────────────────────────────────

class TestValidatePremiumFrequency:
    def test_yearly(self):
        validate_premium_frequency(_inp(premium_frequency=PremiumFrequency.YEARLY))

    def test_half_yearly(self):
        validate_premium_frequency(_inp(premium_frequency=PremiumFrequency.HALF_YEARLY))

    def test_monthly(self):
        validate_premium_frequency(_inp(premium_frequency=PremiumFrequency.MONTHLY))


# ─── Validation 4: Sum Assured ────────────────────────────────────────────────

class TestValidateSumAssured:
    def test_valid(self):
        validate_sum_assured(_inp(sum_assured=1_200_000, modal_premium=30_000))

    def test_below_10x_premium(self):
        # SA=100_000, premium=30_000 → SA < 10×30000=300000
        with pytest.raises(ValueError, match="10×"):
            validate_sum_assured(_inp(sum_assured=100_000, modal_premium=30_000))

    def test_exactly_10x_premium(self):
        validate_sum_assured(_inp(sum_assured=300_000, modal_premium=30_000))

    def test_above_max_5m(self):
        with pytest.raises(ValueError, match="5,000,000"):
            validate_sum_assured(_inp(sum_assured=5_100_000, modal_premium=30_000))

    def test_at_max_5m(self):
        validate_sum_assured(_inp(sum_assured=5_000_000, modal_premium=30_000))


# ─── Validation 5: Age ────────────────────────────────────────────────────────

class TestValidateAge:
    def test_valid_age(self):
        inp = _inp(date_of_birth=date(1990, 6, 1))
        validate_age(inp)
        assert inp.age_at_entry == 35  # ACB 2025

    def test_sample_dob_from_excel(self):
        # DOB 1999/12/12 → age ~25 in 2025, which is ≥ 23 ✓
        inp = _inp(date_of_birth=date(1999, 12, 12))
        validate_age(inp)
        assert inp.age_at_entry >= 23

    def test_too_young(self):
        dob = date.today().replace(year=date.today().year - 22)
        with pytest.raises(ValueError, match="23"):
            validate_age(_inp(date_of_birth=dob))

    def test_too_old(self):
        dob = date.today().replace(year=date.today().year - 57)
        with pytest.raises(ValueError, match="56"):
            validate_age(_inp(date_of_birth=dob))

    def test_boundary_23(self):
        dob = date.today().replace(year=date.today().year - 23)
        validate_age(_inp(date_of_birth=dob))

    def test_boundary_56(self):
        dob = date.today().replace(year=date.today().year - 56)
        validate_age(_inp(date_of_birth=dob))


# ─── Master validator ─────────────────────────────────────────────────────────

class TestMasterValidator:
    def test_sample_from_excel_passes(self):
        """DOB=1999/12/12, SA=1.2M, Premium=30K, PT=18, PPT=10 — all valid."""
        inp = _inp(
            date_of_birth=date(1999, 12, 12),
            sum_assured=1_200_000, modal_premium=30_000,
            pt=18, ppt=10,
        )
        errors = validate_policy_input(inp)
        assert errors == [], f"Expected no errors, got: {errors}"

    def test_collects_multiple_errors(self):
        inp = _inp(
            date_of_birth=date(2015, 1, 1),  # too young
            ppt=11,                           # PPT > 10
        )
        errors = validate_policy_input(inp)
        assert len(errors) >= 2

    def test_all_valid_returns_empty_list(self):
        inp = _inp(date_of_birth=date(1985, 3, 15))
        errors = validate_policy_input(inp)
        assert errors == []