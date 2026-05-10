"""
Profound AI Operating Model — calibrated assumptions extracted from v14.

Three cases: Bear (1), Base (2), Bull (3). All values are MoM percentages or monthly dollar amounts unless noted.
"""

# ----- Starting state -----
STARTING_ARR = 15_000_000
STARTING_CASH = 50_000_000
STARTING_FTE = 100
STARTING_SDR = 22
STARTING_NONSDR = STARTING_FTE - STARTING_SDR  # 78
MIN_CASH = 5_000_000

# ----- Constants -----
ASP_BASE = 50_000               # Used for renewal cash calc and slider default
DEALS_PER_RAMPED_REP_MONTH = 5/3   # 5 deals per quarter
RAMP_PERIOD_MONTHS = 3
SDR_TO_NONSDR_RATIO = 0.2       # 1 SDR : 5 non-SDR
COST_PER_HEAD_ANNUAL = 275_000   # fully-burdened
NONSDR_CHURN_MONTHLY = 0          # not used currently (per user decision)
RENEWAL_RATE = 1.0               # 100%
RENEWALS_PER_MONTH_Y1 = 25      # 300 contracts / 12 months (existing base renews evenly)
STARTING_MISC_OPEX = -200_000   # row 88 Jan-Y1
MISC_OPEX_GROWTH_MOM = 0.02     # 2% MoM (same for all cases)
MISC_CASH_MONTHLY = -20_000     # row 137

# Cost per head per month
COST_PER_HEAD_MONTHLY = COST_PER_HEAD_ANNUAL / 12  # ~22,917

# ----- Per-case parameters -----
# Hire rates: % of BoP SDRs per month, per year
HIRE_RATES = {
    "bear": {"y1": 0.04545, "y2": 0.04545, "y3": 0.04545, "y4": 0.04545, "y5": 0.04545},
    "base": {"y1": 0.14,    "y2": 0.04,    "y3": 0.015,   "y4": 0.005,   "y5": 0.005},
    "bull": {"y1": 0.145,   "y2": 0.045,   "y3": 0.025,   "y4": 0.01,    "y5": 0.01},
}

# SDR churn rates: % of BoP SDRs per month
SDR_CHURN = {
    "bear": 0.026,
    "base": 0.015,
    "bull": 0.010,
}

# Gross Margin: year-level (used to compute COGS = (1 - GM) * Revenue)
GM_BY_YEAR = {
    "bear": {"y1": 0.60, "y2": 0.60, "y3": 0.60, "y4": 0.60, "y5": 0.60},
    "base": {"y1": 0.60, "y2": 0.62, "y3": 0.65, "y4": 0.68, "y5": 0.70},
    "bull": {"y1": 0.60, "y2": 0.63, "y3": 0.67, "y4": 0.71, "y5": 0.73},
}

# Wage inflation: annual rate, compounded monthly across the model
WAGE_INFLATION_ANNUAL = {
    "bear": 0.12,
    "base": 0.10,
    "bull": 0.08,
}

# S&M monthly expense by year (negative = expense). Annual / 12.
SM_MONTHLY_BY_YEAR = {
    "bear": {"y1": -150_000, "y2": -500_000,    "y3": -833_333,    "y4": -1_250_000,  "y5": -1_666_667},
    "base": {"y1": -150_000, "y2": -833_333,    "y3": -1_666_667,  "y4": -2_916_667,  "y5": -3_333_333},
    "bull": {"y1": -150_000, "y2": -833_333,    "y3": -1_666_667,  "y4": -2_916_667,  "y5": -3_333_333},
}

# ASP profile per case: 60 monthly values (Y1 Jan to Y5 Dec)
ASP_BY_MONTH = {
    "bear": [50_000] * 60,  # flat at $50K
    "base": [
        # Y1: +$2K/mo
        50_000, 52_000, 54_000, 56_000, 58_000, 60_000, 62_000, 64_000, 66_000, 68_000, 70_000, 72_000,
        # Y2: +$1.5K/mo (start = O77 + 1.5K = 73.5K)
        73_500, 75_000, 76_500, 78_000, 79_500, 81_000, 82_500, 84_000, 85_500, 87_000, 88_500, 90_000,
        # Y3: +$1K/mo (start = AA77 + 1K = 91K)
        91_000, 92_000, 93_000, 94_000, 95_000, 96_000, 97_000, 98_000, 99_000, 100_000, 101_000, 102_000,
        # Y4: +$0.5K/mo (start = AM77 + 0.5K = 102.5K)
        102_500, 103_000, 103_500, 104_000, 104_500, 105_000, 105_500, 106_000, 106_500, 107_000, 107_500, 108_000,
        # Y5: flat
        108_000, 108_000, 108_000, 108_000, 108_000, 108_000, 108_000, 108_000, 108_000, 108_000, 108_000, 108_000,
    ],
    "bull": [
        # Y1: +$3K/mo
        50_000, 53_000, 56_000, 59_000, 62_000, 65_000, 68_000, 71_000, 74_000, 77_000, 80_000, 83_000,
        # Y2: +$2.5K/mo (start = 85.5K)
        85_500, 88_000, 90_500, 93_000, 95_500, 98_000, 100_500, 103_000, 105_500, 108_000, 110_500, 113_000,
        # Y3: +$2K/mo (start = 115K)
        115_000, 117_000, 119_000, 121_000, 123_000, 125_000, 127_000, 129_000, 131_000, 133_000, 135_000, 137_000,
        # Y4: +$1.5K/mo (start = 138.5K)
        138_500, 140_000, 141_500, 143_000, 144_500, 146_000, 147_500, 149_000, 150_500, 152_000, 153_500, 155_000,
        # Y5: +$0.5K/mo (start = 155.5K)
        155_500, 156_000, 156_500, 157_000, 157_500, 158_000, 158_500, 159_000, 159_500, 160_000, 160_500, 161_000,
    ],
}

CASE_LABELS = {"bear": "Bear (Case 1)", "base": "Base (Case 2)", "bull": "Bull (Case 3)"}
