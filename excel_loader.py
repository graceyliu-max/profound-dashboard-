"""
Load pre-extracted Excel monthly data for each case.
Provides exact-match numbers at default settings.
"""

from pathlib import Path
import pandas as pd
import numpy as np

DATA_DIR = Path(__file__).parent / "data"


def load_case(case: str) -> pd.DataFrame:
    """Load monthly DataFrame for a case ('bear', 'base', 'bull')."""
    df = pd.read_csv(DATA_DIR / f"{case}.csv")
    # Add date and year_label columns matching the Python model output
    months = pd.date_range("2026-01-01", periods=len(df), freq="ME")
    df["month"] = months
    df["year"] = [m.year for m in months]
    df["year_label"] = [f"y{i // 12 + 1}" for i in range(len(df))]
    # Add EBITDA margin
    df["ebitda_margin"] = np.where(df["revenue"] != 0, df["ebitda"] / df["revenue"], 0)
    df["gm_pct"] = np.where(df["revenue"] != 0, df["gross_profit"] / df["revenue"], 0)
    df["arr_bop"] = df["arr_eop"].shift(1).fillna(15_000_000)
    df["nonsdr_eop"] = df["total_fte"] - df["sdr_eop"]
    df["cogs"] = df["gross_profit"] - df["revenue"]  # GP = Rev - COGS, so COGS = GP - Rev (negative)
    df["total_bookings_cash"] = df["new_bookings_cash"] + df["renewal_bookings_cash"]
    df["cash_change"] = df["cash_eop"].diff().fillna(df["cash_eop"].iloc[0] - 50_000_000)
    return df


def annual_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Roll monthly DataFrame to annual summary."""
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
    for case in ["bear", "base", "bull"]:
        df = load_case(case)
        s = annual_summary(df)
        print(f"\n===== {case.upper()} (Excel) =====")
        print(s[["year_label", "revenue", "arr_eop", "ebitda", "ebitda_margin", "cash_eop"]].to_string(index=False))
