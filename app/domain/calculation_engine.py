"""
app/domain/calculation_engine.py
──────────────────────────────────
Benefit illustration engine — matches the reference Excel EXACTLY.

Algorithm (verified against the sample sheet):
───────────────────────────────────────────────
Inputs (from 'Inputs' sheet):
  SA = Sum Assured = 1,200,000
  Modal Premium = 80,000
  PT (Policy Term) = 18
  PPT (Premium Payment Term) = 10

Illustration (from 'Illustration' sheet, 20 rows):
  For each year y in 1..20:
    premium[y]      = modal_premium   if y <= PPT  else 0
    sum_assured[y]  = SA              if y == PT   else 0
    bonus_rate[y]   = BONUS_RATE_SCHEDULE[y-1]     (fixed 20-yr table)
    bonus_amount[y] = SA × bonus_rate[y] / 100
    total_benefit[y]= SA + Σ(bonus_amount[1..20])  if y == PT  else 0
    net_cashflow[y] = -premium[y]                  if y < PT
                      total_benefit[y]             if y == PT
                      0                            otherwise

IRR = numpy_financial.irr(net_cashflow_series)

Verification with sample data:
  Total bonus = SA × Σ(bonus rates) / 100
              = 1,200,000 × 88% = 1,056,000
  Total Benefit = 1,200,000 + 1,056,000 = 2,256,000  ✓
  IRR = 8.4%  ✓
"""
from __future__ import annotations

import numpy_financial as npf

from app.domain.models import (
    BONUS_RATE_SCHEDULE,
    ILLUSTRATION_YEARS,
    IllustrationResult,
    IllustrationRow,
    PolicyInput,
)


def _round2(v: float) -> float:
    return round(v, 2)


def calculate_illustration(inp: PolicyInput) -> IllustrationResult:
    """
    Core benefit illustration.

    Args:
        inp: Validated PolicyInput with age_at_entry already set.

    Returns:
        IllustrationResult with 20 rows and computed IRR.
    """
    sa = inp.sum_assured
    premium = inp.modal_premium
    pt = inp.pt
    ppt = inp.ppt

    # ── Pre-compute all 20 bonus amounts (needed for total_benefit) ───────────
    bonus_amounts: list[float] = [
        _round2(sa * rate / 100)
        for rate in BONUS_RATE_SCHEDULE
    ]
    total_bonus = sum(bonus_amounts)
    total_benefit_at_maturity = _round2(sa + total_bonus)

    # ── Build year-by-year rows ───────────────────────────────────────────────
    rows: list[IllustrationRow] = []
    net_cashflows: list[float] = []

    for y in range(1, ILLUSTRATION_YEARS + 1):
        prem_this_year = premium if y <= ppt else 0.0
        sa_this_year   = sa if y == pt else 0.0
        bonus_rate     = BONUS_RATE_SCHEDULE[y - 1]
        bonus_amt      = bonus_amounts[y - 1]
        tot_benefit    = total_benefit_at_maturity if y == pt else 0.0

        # Net cashflow:
        #   - premium-paying years before maturity → outflow
        #   - maturity year → inflow (total benefit)
        #   - post-maturity years → 0
        if y < pt:
            net_cf = -prem_this_year   # 0 if already past PPT
        elif y == pt:
            net_cf = tot_benefit
        else:
            net_cf = 0.0

        rows.append(IllustrationRow(
            policy_year=y,
            premium=_round2(prem_this_year),
            sum_assured=_round2(sa_this_year),
            bonus_rate=bonus_rate,
            bonus_amount=_round2(bonus_amt),
            total_benefit=_round2(tot_benefit),
            net_cashflow=_round2(net_cf),
        ))
        net_cashflows.append(net_cf)

    # ── IRR ──────────────────────────────────────────────────────────────────
    try:
        irr_decimal = npf.irr(net_cashflows)
        irr_pct = _round2(irr_decimal * 100) if irr_decimal is not None else 0.0
    except Exception:
        irr_pct = 0.0

    return IllustrationResult(
        policy_input=inp,
        rows=rows,
        irr=irr_pct,
    )