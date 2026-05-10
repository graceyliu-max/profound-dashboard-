"""
Profound AI Operating Model — Python implementation.

Runs a 60-month simulation for a given case, returns a DataFrame with all KPIs.
"""

import numpy as np
import pandas as pd
import assumptions as A


def year_of_month(month_idx: int) -> str:
    """Return 'y1'..'y5' for a 0-indexed month (0..59)."""
    return f"y{month_idx // 12 + 1}"


def build_monthly_param(by_year: dict, n_months: int = 60) -> np.ndarray:
    """Convert {y1: x, y2: y, ...} dict into 60-month array."""
    return np.array([by_year[year_of_month(m)] for m in range(n_months)])


def run_model(case: str, overrides: dict | None = None, n_months: int = 60) -> pd.DataFrame:
    """
    Run the operating model for a single case.

    Args:
        case: 'bear', 'base', or 'bull'
        overrides: optional dict to override parameters. Keys can include:
            'starting_sdr': int — override starting SDR count
            'asp_y1_start': float — override the Jan-Y1 ASP (scales whole curve proportionally)
            'hire_rate_y1': float — override Y1 hire rate (other years stay at case default)
        n_months: number of months to simulate (default 60)

    Returns:
        DataFrame with one row per month and all KPI columns.
    """
    overrides = overrides or {}

    # ----- Build per-month parameter arrays -----
    hire_rates_yr = dict(A.HIRE_RATES[case])
    if "hire_rate_y1" in overrides:
        hire_rates_yr["y1"] = overrides["hire_rate_y1"]
    hire_rate = build_monthly_param(hire_rates_yr, n_months)

    sdr_churn = np.full(n_months, A.SDR_CHURN[case])

    gm = build_monthly_param(A.GM_BY_YEAR[case], n_months)

    sm_monthly = build_monthly_param(A.SM_MONTHLY_BY_YEAR[case], n_months)

    # ASP — apply optional starting ASP override (scales the curve proportionally)
    asp = np.array(A.ASP_BY_MONTH[case], dtype=float)
    if "asp_y1_start" in overrides:
        scale = overrides["asp_y1_start"] / asp[0]
        asp = asp * scale

    # Wage inflation — compound monthly
    wage_growth_mom = (1 + A.WAGE_INFLATION_ANNUAL[case]) ** (1/12) - 1
    cost_per_head_monthly = np.array(
        [A.COST_PER_HEAD_MONTHLY * (1 + wage_growth_mom) ** m for m in range(n_months)]
    )

    # Misc opex
    misc_opex = np.array([A.STARTING_MISC_OPEX * (1 + A.MISC_OPEX_GROWTH_MOM) ** m for m in range(n_months)])

    # ----- Initialize stocks -----
    starting_sdr = overrides.get("starting_sdr", A.STARTING_SDR)

    # SDR counts
    sdr_bop = np.zeros(n_months)
    new_hires = np.zeros(n_months)
    sdr_churn_count = np.zeros(n_months)
    sdr_eop = np.zeros(n_months)

    # Ramped SDR counts
    ramped_bop = np.zeros(n_months)
    newly_ramped = np.zeros(n_months)
    ramped_eop = np.zeros(n_months)

    # Non-SDR counts
    nonsdr_eop = np.zeros(n_months)

    # ARR / Revenue
    new_arr = np.zeros(n_months)
    arr_bop = np.zeros(n_months)
    arr_eop = np.zeros(n_months)
    revenue = np.zeros(n_months)
    new_contracts = np.zeros(n_months)

    # Bookings cash
    new_bookings_cash = np.zeros(n_months)
    renewal_bookings_cash = np.zeros(n_months)

    # ----- Active contracts cohort tracking (for renewal logic) -----
    # cohorts[m] = number of contracts signed in month m (positive cohort) or starting balance month -1
    # Renewals happen 12 months after the cohort's "signing"
    cohort_starting = A.STARTING_ARR / A.ASP_BASE  # 300 contracts
    new_contracts_history = np.zeros(n_months)

    for m in range(n_months):
        # ---- SDR waterfall ----
        sdr_bop[m] = starting_sdr if m == 0 else sdr_eop[m-1]
        new_hires[m] = sdr_bop[m] * hire_rate[m]
        sdr_churn_count[m] = sdr_bop[m] * sdr_churn[m]
        sdr_eop[m] = sdr_bop[m] + new_hires[m] - sdr_churn_count[m]

        # ---- Ramped SDR waterfall (3-month ramp lag) ----
        ramped_bop[m] = starting_sdr if m == 0 else ramped_eop[m-1]
        # Newly ramped this month = hires from m - ramp_period
        if m >= A.RAMP_PERIOD_MONTHS:
            newly_ramped[m] = new_hires[m - A.RAMP_PERIOD_MONTHS]
        # Churn applies to ramped pool too (per user assumption)
        ramped_churn = ramped_bop[m] * sdr_churn[m]
        ramped_eop[m] = ramped_bop[m] + newly_ramped[m] - ramped_churn

        # ---- New ARR / contracts from ramped reps ----
        new_contracts[m] = ramped_eop[m] * A.DEALS_PER_RAMPED_REP_MONTH
        new_arr[m] = new_contracts[m] * asp[m]
        new_contracts_history[m] = new_contracts[m]

        # ---- ARR balance (no churn under 100% renewal assumption) ----
        arr_bop[m] = A.STARTING_ARR if m == 0 else arr_eop[m-1]
        arr_eop[m] = arr_bop[m] + new_arr[m]

        # ---- Revenue: BoP ARR / 12 ----
        revenue[m] = arr_bop[m] / 12

        # ---- New bookings cash = new ACV signed = new_arr ----
        new_bookings_cash[m] = new_arr[m]

        # ---- Renewal bookings cash ----
        # Y1: 25/month renewing the original 300 contracts evenly
        # Y2+: Original 300 keep renewing AT EVERY anniversary + each prior-year cohort renews on its anniversary
        # Each contract renews every 12 months at current ASP (matches Excel cumulative cohort logic)
        renewal_count = A.RENEWALS_PER_MONTH_Y1  # original 300 contracts always contribute 25/month
        # Add all prior cohorts hitting anniversary this month
        k = 1
        while m - 12*k >= 0:
            renewal_count += new_contracts_history[m - 12*k]
            k += 1
        renewal_bookings_cash[m] = renewal_count * asp[m]

        # ---- Non-SDR FTE: tracked via NET new SDR hires × 5 (1:5 ratio) ----
        # Per user decision in earlier conversation
        net_sdr_hires = new_hires[m] - sdr_churn_count[m]
        nonsdr_hires_this_month = net_sdr_hires / A.SDR_TO_NONSDR_RATIO  # = net × 5
        nonsdr_prev = A.STARTING_NONSDR if m == 0 else nonsdr_eop[m-1]
        nonsdr_churn_this_month = nonsdr_prev * A.NONSDR_CHURN_MONTHLY  # 0 by default
        nonsdr_eop[m] = nonsdr_prev + nonsdr_hires_this_month - nonsdr_churn_this_month

    # ---- Total FTE ----
    total_fte = sdr_eop + nonsdr_eop

    # ---- P&L ----
    cogs = -revenue * (1 - gm)
    gross_profit = revenue + cogs  # cogs is negative

    headcount_cost = -total_fte * cost_per_head_monthly
    total_opex = headcount_cost + sm_monthly + misc_opex

    ebitda = gross_profit + total_opex

    # ---- Cash ----
    cash_in = new_bookings_cash + renewal_bookings_cash
    cash_out_cogs = cogs  # COGS as cash basis = same as P&L COGS (per user assumption)
    cash_out_opex = total_opex
    misc_cash = np.full(n_months, A.MISC_CASH_MONTHLY)

    # Capital injection: if pre-injection cash < min_cash floor, inject to give 24 months runway
    # Matches Excel v19 formula: =IF(pre_inj < $C$9, MAX(24 * MAX(-EBITDA, 0) - pre_inj, 0), 0)
    capital_injection = np.zeros(n_months)
    cash_eop = np.zeros(n_months)
    for m in range(n_months):
        cash_bop = A.STARTING_CASH if m == 0 else cash_eop[m-1]
        pre_inj_cash = cash_bop + cash_in[m] + cash_out_cogs[m] + cash_out_opex[m] + misc_cash[m]
        if pre_inj_cash < A.MIN_CASH:
            monthly_burn = max(-ebitda[m], 0)
            capital_injection[m] = max(24 * monthly_burn - pre_inj_cash, 0)
        cash_eop[m] = pre_inj_cash + capital_injection[m]
    cash_change = cash_in + cash_out_cogs + cash_out_opex + misc_cash + capital_injection

    # ---- Build DataFrame ----
    months = pd.date_range("2026-01-01", periods=n_months, freq="ME")
    df = pd.DataFrame({
        "month": months,
        "year": [m.year for m in months],
        "year_label": [year_of_month(m) for m in range(n_months)],
        # Headcount
        "sdr_bop": sdr_bop, "new_hires": new_hires, "sdr_churn": -sdr_churn_count, "sdr_eop": sdr_eop,
        "ramped_eop": ramped_eop,
        "nonsdr_eop": nonsdr_eop,
        "total_fte": total_fte,
        # Sales
        "asp": asp, "new_contracts": new_contracts,
        # ARR / Revenue
        "new_arr": new_arr, "arr_bop": arr_bop, "arr_eop": arr_eop, "revenue": revenue,
        # Bookings (cash)
        "new_bookings_cash": new_bookings_cash, "renewal_bookings_cash": renewal_bookings_cash,
        "total_bookings_cash": cash_in,
        # P&L
        "gm_pct": gm, "cogs": cogs, "gross_profit": gross_profit,
        "headcount_cost": headcount_cost, "sm_expense": sm_monthly, "misc_expense": misc_opex,
        "total_opex": total_opex, "ebitda": ebitda,
        "ebitda_margin": np.where(revenue != 0, ebitda / revenue, 0),
        # Cash
        "cash_eop": cash_eop, "cash_change": cash_change, "capital_injection": capital_injection,
    })

    return df


def annual_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Roll monthly DataFrame to annual summary (one row per year)."""
    summary = df.groupby("year_label").agg(
        revenue=("revenue", "sum"),
        new_arr=("new_arr", "sum"),
        arr_eop=("arr_eop", "last"),
        gross_profit=("gross_profit", "sum"),
        headcount_cost=("headcount_cost", "sum"),
        sm_expense=("sm_expense", "sum"),
        misc_expense=("misc_expense", "sum"),
        total_opex=("total_opex", "sum"),
        ebitda=("ebitda", "sum"),
        cash_eop=("cash_eop", "last"),
        total_fte_eop=("total_fte", "last"),
        sdr_eop=("sdr_eop", "last"),
        new_bookings_cash=("new_bookings_cash", "sum"),
        renewal_bookings_cash=("renewal_bookings_cash", "sum"),
    ).reset_index()

    summary["gm_pct"] = summary["gross_profit"] / summary["revenue"]
    summary["ebitda_margin"] = summary["ebitda"] / summary["revenue"]
    summary["arr_yoy"] = summary["arr_eop"].pct_change()
    return summary


if __name__ == "__main__":
    # Quick smoke test
    for case in ["bear", "base", "bull"]:
        df = run_model(case)
        s = annual_summary(df)
        print(f"\n===== {case.upper()} =====")
        print(s[["year_label", "revenue", "arr_eop", "ebitda", "ebitda_margin", "cash_eop"]].to_string(index=False))
