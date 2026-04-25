"""
tests/test_calculation_engine.py
──────────────────────────────────
Tests verified against the reference Excel sample:
  DOB=1999/12/12, SA=1,200,000, Premium=80,000, PT=18, PPT=10

Expected outputs (from Illustration sheet):
  Total Benefit at year 18 = 2,256,000
  IRR = 8.4%
  Year 1 bonus = 30,000 (2.5% × 1.2M)
  Year 20 bonus = 300,000 (25% × 1.2M)
"""
from __future__ import annotations
from datetime import date
import pytest
from app.domain.calculation_engine import calculate_illustration
from app.domain.models import (
    PolicyInput, PremiumFrequency, Gender,
    BONUS_RATE_SCHEDULE, ILLUSTRATION_YEARS,
)


def _excel_sample(modal_premium=80_000) -> PolicyInput:
    """Replicates the exact sample from the reference Excel."""
    return PolicyInput(
        date_of_birth=date(1999, 12, 12),
        gender=Gender.MALE,
        sum_assured=1_200_000,
        modal_premium=modal_premium,
        premium_frequency=PremiumFrequency.YEARLY,
        pt=18,
        ppt=10,
        age_at_entry=25,  # ~25 in 2025
    )


class TestBonusRateSchedule:
    def test_schedule_has_20_entries(self):
        assert len(BONUS_RATE_SCHEDULE) == 20

    def test_year1_rate_is_2pt5(self):
        assert BONUS_RATE_SCHEDULE[0] == 2.50

    def test_year20_terminal_bonus_is_25(self):
        assert BONUS_RATE_SCHEDULE[19] == 25.0

    def test_sum_of_all_rates_is_88(self):
        # 88% of SA gives 1,056,000 in bonus on 1.2M
        assert sum(BONUS_RATE_SCHEDULE) == pytest.approx(88.0)


class TestCalculateIllustration:
    def test_always_produces_20_rows(self):
        result = calculate_illustration(_excel_sample())
        assert len(result.rows) == ILLUSTRATION_YEARS

    def test_policy_years_are_sequential(self):
        result = calculate_illustration(_excel_sample())
        assert [r.policy_year for r in result.rows] == list(range(1, 21))

    # ── Bonus amounts (verified row by row from Excel) ────────────────────────

    def test_year1_bonus_amount(self):
        """Year 1: 2.50% × 1,200,000 = 30,000"""
        result = calculate_illustration(_excel_sample())
        assert result.rows[0].bonus_amount == pytest.approx(30_000)

    def test_year2_bonus_amount(self):
        """Year 2: 3.00% × 1,200,000 = 36,000"""
        result = calculate_illustration(_excel_sample())
        assert result.rows[1].bonus_amount == pytest.approx(36_000)

    def test_year3_bonus_amount(self):
        """Year 3: 3.50% × 1,200,000 = 42,000"""
        result = calculate_illustration(_excel_sample())
        assert result.rows[2].bonus_amount == pytest.approx(42_000)

    def test_year16_bonus_amount(self):
        """Year 16: 5.00% × 1,200,000 = 60,000"""
        result = calculate_illustration(_excel_sample())
        assert result.rows[15].bonus_amount == pytest.approx(60_000)

    def test_year20_terminal_bonus(self):
        """Year 20: 25.00% × 1,200,000 = 300,000"""
        result = calculate_illustration(_excel_sample())
        assert result.rows[19].bonus_amount == pytest.approx(300_000)

    # ── Total Benefit (key Excel verification) ───────────────────────────────

    def test_total_benefit_matches_excel(self):
        """Total Benefit at PT year 18 must be 2,256,000 (Excel verified)."""
        result = calculate_illustration(_excel_sample())
        pt_row = next(r for r in result.rows if r.policy_year == 18)
        assert pt_row.total_benefit == pytest.approx(2_256_000)

    def test_total_benefit_only_at_pt_year(self):
        result = calculate_illustration(_excel_sample())
        for row in result.rows:
            if row.policy_year != 18:
                assert row.total_benefit == 0.0

    def test_sa_shown_only_at_pt_year(self):
        result = calculate_illustration(_excel_sample())
        for row in result.rows:
            if row.policy_year == 18:
                assert row.sum_assured == pytest.approx(1_200_000)
            else:
                assert row.sum_assured == 0.0

    # ── Premiums ─────────────────────────────────────────────────────────────

    def test_premium_paid_during_ppt(self):
        result = calculate_illustration(_excel_sample())
        for row in result.rows:
            if row.policy_year <= 10:
                assert row.premium == pytest.approx(80_000)

    def test_no_premium_after_ppt(self):
        result = calculate_illustration(_excel_sample())
        for row in result.rows:
            if row.policy_year > 10:
                assert row.premium == 0.0

    # ── Net Cashflows ─────────────────────────────────────────────────────────

    def test_net_cf_negative_during_premium_paying_years(self):
        result = calculate_illustration(_excel_sample())
        for row in result.rows:
            if row.policy_year <= 10:
                assert row.net_cashflow == pytest.approx(-80_000)

    def test_net_cf_zero_between_ppt_and_pt(self):
        result = calculate_illustration(_excel_sample())
        for row in result.rows:
            if 10 < row.policy_year < 18:
                assert row.net_cashflow == 0.0

    def test_net_cf_equals_total_benefit_at_pt(self):
        result = calculate_illustration(_excel_sample())
        pt_row = next(r for r in result.rows if r.policy_year == 18)
        assert pt_row.net_cashflow == pytest.approx(pt_row.total_benefit)

    def test_net_cf_zero_after_pt(self):
        result = calculate_illustration(_excel_sample())
        for row in result.rows:
            if row.policy_year > 18:
                assert row.net_cashflow == 0.0

    # ── IRR ──────────────────────────────────────────────────────────────────

    def test_irr_matches_excel(self):
        """IRR of the sample = 8.4% as shown in the Excel (orange cell)."""
        result = calculate_illustration(_excel_sample())
        assert result.irr == pytest.approx(8.4, abs=0.1)

    # ── Determinism ──────────────────────────────────────────────────────────

    def test_deterministic(self):
        r1 = calculate_illustration(_excel_sample())
        r2 = calculate_illustration(_excel_sample())
        assert r1.irr == r2.irr
        for a, b in zip(r1.rows, r2.rows):
            assert a.total_benefit == b.total_benefit
            assert a.net_cashflow == b.net_cashflow

    def test_total_benefit_formula(self):
        """Total Benefit = SA + SA × Σ(bonus rates) / 100"""
        inp = _excel_sample()
        result = calculate_illustration(inp)
        expected = inp.sum_assured * (1 + sum(BONUS_RATE_SCHEDULE) / 100)
        pt_row = next(r for r in result.rows if r.policy_year == inp.pt)
        assert pt_row.total_benefit == pytest.approx(expected)

    def test_different_pt_changes_maturity_year(self):
        inp = PolicyInput(
            date_of_birth=date(1985, 3, 15), gender=Gender.MALE,
            sum_assured=500_000, modal_premium=30_000,
            premium_frequency=PremiumFrequency.YEARLY,
            pt=15, ppt=10, age_at_entry=40,
        )
        result = calculate_illustration(inp)
        yr15 = next(r for r in result.rows if r.policy_year == 15)
        assert yr15.total_benefit > 0
        for r in result.rows:
            if r.policy_year != 15:
                assert r.total_benefit == 0.0