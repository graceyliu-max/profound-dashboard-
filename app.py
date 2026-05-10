"""
Profound AI — Operating Model Dashboard

At default settings: exact numbers from the calibrated Excel model (v14).
With slider overrides: Python model recomputes (approximate — flagged as estimate).
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

import assumptions as A
from model import run_model, annual_summary as py_annual_summary
from excel_loader import load_case, annual_summary as xl_annual_summary

st.set_page_config(
    page_title="Profound AI Operating Model",
    page_icon="📊",
    layout="wide",
)

st.title("Profound AI — 5-Year Operating Model")
st.caption(
    "Interactive scenario explorer. At default settings, numbers match the calibrated Excel model exactly. "
    "Move a slider and the Python model recomputes with that override."
)

# ----- Sidebar -----
st.sidebar.header("Scenario controls")

case_label_to_key = {v: k for k, v in A.CASE_LABELS.items()}
case_label = st.sidebar.selectbox(
    "Case", options=list(A.CASE_LABELS.values()), index=1,
    help="Bear = downside | Base = expected plan | Bull = upside",
)
case = case_label_to_key[case_label]

st.sidebar.markdown("---")
st.sidebar.markdown("**Assumption toggles**")

default_sdr = A.STARTING_SDR
sdr_count = st.sidebar.slider(
    "Starting SDR count", 15, 35, default_sdr, 1,
    help=f"Default: {default_sdr} (productivity-implied at 68% attainment)",
)

default_asp_y1 = A.ASP_BY_MONTH[case][0]
asp_y1 = st.sidebar.slider(
    "Starting ASP ($K)",
    30, 80, int(default_asp_y1 / 1000), 5,
    help=f"Default for {case_label}: ${default_asp_y1//1000}K. Scales the entire ASP curve proportionally.",
) * 1000

default_hire = A.HIRE_RATES[case]["y1"]
hire_y1_pct = st.sidebar.slider(
    "Y1 hire rate (% MoM)",
    0.0, 25.0, round(default_hire * 100, 2), 0.5,
    help=f"Default for {case_label}: {default_hire*100:.1f}% MoM",
)
hire_y1 = hire_y1_pct / 100

# Detect overrides (with tolerance for slider step rounding)
# Slider steps: SDR = 1 (integer, exact), ASP = $5K (exact on $50K), hire rate = 0.5% (rounds 4.55% to 4.5%)
overrides = {}
if sdr_count != default_sdr:
    overrides["starting_sdr"] = sdr_count
if abs(asp_y1 - default_asp_y1) > 100:  # $100 tolerance on ASP
    overrides["asp_y1_start"] = asp_y1
if abs(hire_y1 - default_hire) > 0.003:  # 0.3pp tolerance on hire rate (covers 0.5pp slider step rounding)
    overrides["hire_rate_y1"] = hire_y1

is_default = len(overrides) == 0

st.sidebar.markdown("---")
if is_default:
    st.sidebar.success("📐 **Calibrated mode** — numbers match Excel v14 exactly")
else:
    st.sidebar.warning("🔧 **Override mode** — Python model recompute (approximate, may differ from Excel by 5-15%)")

# ----- Load data -----
if is_default:
    df = load_case(case)
    summary = xl_annual_summary(df)
    source = "Excel (calibrated)"
else:
    df = run_model(case, overrides=overrides)
    summary = py_annual_summary(df)
    source = "Python (override)"

# ----- Top KPI tiles -----
y5 = summary.iloc[-1]

# Breakeven month (first month EBITDA > 0)
positive_months = df.index[df["ebitda"] > 0]
breakeven_month = positive_months.min() if len(positive_months) > 0 else None
breakeven_label = (
    df.loc[breakeven_month, "month"].strftime("%b %Y") if breakeven_month is not None else "Not in 5y"
)

# Runway: first month cash dips below $5M floor
below_floor = df.index[df["cash_eop"] < A.MIN_CASH]
below_floor_month = below_floor.min() if len(below_floor) > 0 else None
runway_label = f"~{below_floor_month + 1} mo" if below_floor_month is not None else ">60 mo"

col1, col2, col3, col4 = st.columns(4)
col1.metric("Y5 EoP ARR", f"${y5['arr_eop']/1e6:,.0f}M")
col2.metric("Y5 EBITDA Margin", f"{y5['ebitda_margin']*100:,.0f}%")
col3.metric("EBITDA Breakeven", breakeven_label)
col4.metric("Runway (cash > $5M)", runway_label)

st.markdown("---")

# ----- Charts -----
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    st.subheader("ARR & cumulative revenue")
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["arr_eop"]/1e6,
        name="EoP ARR", mode="lines",
        line=dict(color="#3366cc", width=3),
    ))
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["revenue"].cumsum()/1e6,
        name="Cumulative Revenue", mode="lines",
        line=dict(color="#66cc66", width=2, dash="dot"),
    ))
    fig.update_layout(
        height=350, hovermode="x unified", yaxis_title="$M",
        margin=dict(t=10, b=10), legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01),
    )
    st.plotly_chart(fig, use_container_width=True)

with chart_col2:
    st.subheader("Monthly EBITDA")
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["month"], y=df["ebitda"]/1e6,
        marker_color=["#cc4444" if v < 0 else "#44aa44" for v in df["ebitda"]],
        name="EBITDA",
    ))
    fig.add_hline(y=0, line_color="black", line_width=1)
    fig.update_layout(height=350, hovermode="x unified", yaxis_title="$M", margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Cash balance trajectory")
fig = go.Figure()
fig.add_trace(go.Scatter(
    x=df["month"], y=df["cash_eop"]/1e6,
    name="EoP Cash", mode="lines", fill="tozeroy",
    line=dict(color="#3366cc", width=2),
    fillcolor="rgba(51,102,204,0.15)",
))
fig.add_hline(y=A.MIN_CASH/1e6, line_color="red", line_dash="dash", annotation_text="$5M floor")
fig.add_hline(y=0, line_color="black", line_width=1)
fig.update_layout(height=300, hovermode="x unified", yaxis_title="$M", margin=dict(t=10, b=10))
st.plotly_chart(fig, use_container_width=True)


# ----- Annual P&L summary (formatted to match Excel "Profound P&L Output" tab) -----
st.markdown("---")
st.subheader(f"Annual P&L summary — {case_label}")
st.caption(f"Data source: {source}")


def fmt_dollar(val: float, in_millions: bool = True) -> str:
    """Format as $X,XXX.X with parens for negative."""
    if pd.isna(val): return "—"
    divisor = 1_000_000 if in_millions else 1
    suffix = "M" if in_millions else ""
    if val < 0:
        return f"$({-val/divisor:,.1f}{suffix})"
    return f"${val/divisor:,.1f}{suffix}"


def fmt_pct(val: float, decimals: int = 1) -> str:
    if pd.isna(val): return "—"
    if val < 0:
        return f"({-val*100:,.{decimals}f}%)"
    return f"{val*100:,.{decimals}f}%"


def cagr(field: str) -> str:
    y1 = summary.iloc[0][field]; y5 = summary.iloc[-1][field]
    if y1 <= 0 or y5 <= 0: return "n/m"
    return fmt_pct((y5/y1)**(1/4) - 1)


def bps_change(field: str) -> str:
    y1 = summary.iloc[0][field]; y5 = summary.iloc[-1][field]
    return f"{(y5-y1)*10000:+,.0f} bps"


def get_yoy(field: str, year_idx: int) -> str:
    if year_idx == 0: return "—"
    prev = summary.iloc[year_idx-1][field]; cur = summary.iloc[year_idx][field]
    if prev > 0: return fmt_pct(cur/prev - 1)
    return "—"


# Build the P&L as HTML for full styling control
def cell(val, bold=False, indent=False, align="right", color=None):
    style = ["padding: 4px 12px"]
    if bold: style.append("font-weight: 600")
    if indent: style.append("padding-left: 24px")
    style.append(f"text-align: {align}")
    if color: style.append(f"color: {color}")
    return f'<td style="{"; ".join(style)}">{val}</td>'


def header_cell(val, bg="#1F3864", color="white", align="center"):
    return f'<td style="padding: 8px 12px; background:{bg}; color:{color}; text-align:{align}; font-weight:600">{val}</td>'


def section_row(label):
    return f'<tr><td colspan="8" style="padding: 8px 12px; background:#1F3864; color:white; font-weight:600">{label}</td></tr>'


def total_row(label, field, kind="dollar", y0_label="", indent=False, border_top=True):
    cells = []
    border = "border-top: 2px solid #444" if border_top else ""
    label_style = f'padding: 6px 12px; font-weight:600; {"padding-left:24px" if indent else ""}; {border}'
    cells.append(f'<td style="{label_style}">{label}</td>')
    cells.append(f'<td style="padding:6px 12px; text-align:right; {border}">{y0_label}</td>')
    for i in range(5):
        v = summary.iloc[i][field]
        if kind == "dollar":
            txt = fmt_dollar(v)
        elif kind == "pct":
            txt = fmt_pct(v)
        elif kind == "int":
            txt = f"{v:,.0f}"
        else:
            txt = str(v)
        cells.append(f'<td style="padding:6px 12px; text-align:right; font-weight:600; {border}">{txt}</td>')
    if field in ("revenue", "arr_eop", "gross_profit"):
        cells.append(f'<td style="padding:6px 12px; text-align:right; font-style:italic; {border}">{cagr(field)}</td>')
    elif field in ("gm_pct", "ebitda_margin"):
        cells.append(f'<td style="padding:6px 12px; text-align:right; font-style:italic; {border}">{bps_change(field)}</td>')
    else:
        cells.append(f'<td style="{border}"></td>')
    return f'<tr>{"".join(cells)}</tr>'


def detail_row(label, field, kind="dollar", indent=True):
    cells = [f'<td style="padding:4px 12px; padding-left:{"24px" if indent else "12px"}">{label}</td>']
    cells.append('<td></td>')  # Y0 col
    for i in range(5):
        v = summary.iloc[i][field]
        if kind == "dollar":
            txt = fmt_dollar(v)
        elif kind == "pct":
            txt = fmt_pct(v)
        elif kind == "int":
            txt = f"{v:,.0f}"
        else:
            txt = str(v)
        cells.append(f'<td style="padding:4px 12px; text-align:right">{txt}</td>')
    cells.append('<td></td>')
    return f'<tr>{"".join(cells)}</tr>'


def yoy_row_html(label, field):
    cells = [f'<td style="padding:4px 12px; padding-left:24px; color:#666; font-style:italic">{label}</td>']
    cells.append('<td></td>')
    for i in range(5):
        cells.append(f'<td style="padding:4px 12px; text-align:right; color:#666; font-style:italic">{get_yoy(field, i)}</td>')
    cells.append('<td></td>')
    return f'<tr>{"".join(cells)}</tr>'


def memo_row(label, field, kind="dollar", y0_value=""):
    cell_style = "padding:4px 12px; background:#1F3864; color:white"
    cells = [f'<td style="{cell_style}; padding-left:24px">{label}</td>']
    cells.append(f'<td style="{cell_style}; text-align:right">{y0_value}</td>')
    for i in range(5):
        v = summary.iloc[i][field]
        if kind == "dollar":
            txt = fmt_dollar(v)
        elif kind == "int":
            txt = f"{v:,.0f}"
        else:
            txt = str(v)
        cells.append(f'<td style="{cell_style}; text-align:right">{txt}</td>')
    cells.append(f'<td style="{cell_style}"></td>')
    return f'<tr>{"".join(cells)}</tr>'


# Build header rows
year_headers = "".join([
    f'<td style="padding:8px 12px; background:#1F3864; color:white; text-align:center; font-weight:600">{y}</td>'
    for y in ["Year 0"] + [f"Year {i}" for i in range(1, 6)] + ["'25–'30E"]
])
year_label_row = f'<tr><td style="padding:8px 12px; background:#1F3864"></td>{year_headers}</tr>'

cal_headers = "".join([
    f'<td style="padding:6px 12px; background:#1F3864; color:white; text-align:center; border-top: 1px solid #ffffff33">{y}</td>'
    for y in ["2025"] + [str(2026+i) for i in range(5)] + ["CAGR / bps"]
])
cal_year_row = f'<tr><td style="padding:6px 12px; background:#1F3864"></td>{cal_headers}</tr>'

# Build the full table
html_parts = ['<table style="width:100%; border-collapse:collapse; font-family:-apple-system,sans-serif; font-size:14px">']
html_parts.append(f'<tr><td colspan="8" style="padding:10px 12px; background:#1F3864; color:white; font-size:16px; font-weight:700">Income Statement</td></tr>')
html_parts.append(year_label_row)
html_parts.append(cal_year_row)
html_parts.append(total_row("Total Revenue", "revenue"))
html_parts.append(yoy_row_html("% YoY Growth", "revenue"))
html_parts.append('<tr><td colspan="8" style="height:8px"></td></tr>')
html_parts.append(total_row("ARR (EoP)", "arr_eop", y0_label="$15.0M", border_top=False))
html_parts.append(yoy_row_html("% YoY Growth", "arr_eop"))
html_parts.append('<tr><td colspan="8" style="height:8px"></td></tr>')
html_parts.append(total_row("Total Gross Profit", "gross_profit"))
html_parts.append(yoy_row_html("% YoY Growth", "gross_profit"))
html_parts.append(detail_row("% Margin", "gm_pct", kind="pct"))
html_parts.append('<tr><td colspan="8" style="height:8px"></td></tr>')
html_parts.append(detail_row("Headcount Costs", "headcount_cost"))
html_parts.append(detail_row("S&M", "sm_expense"))
html_parts.append(detail_row("Misc. (e.g. Office)", "misc_expense"))
html_parts.append(total_row("Total OpEx", "total_opex"))
html_parts.append('<tr><td colspan="8" style="height:8px"></td></tr>')
html_parts.append(total_row("Adj. EBITDA", "ebitda"))
html_parts.append(detail_row("% Margin", "ebitda_margin", kind="pct"))
html_parts.append('<tr><td colspan="8" style="height:8px"></td></tr>')
html_parts.append(f'<tr><td colspan="8" style="padding:8px 12px; background:#1F3864; color:white; font-weight:600">Memo Items</td></tr>')
html_parts.append(memo_row("EoP Cash Balance", "cash_eop", y0_value="$50.0M"))
html_parts.append(memo_row("EoP Total FTE", "total_fte_eop", kind="int", y0_value="100"))
html_parts.append('</table>')

st.markdown("\n".join(html_parts), unsafe_allow_html=True)


# ----- All cases comparison (transposed: metrics as rows, cases as columns) -----
st.markdown("---")
st.subheader("All cases — Y5 endpoint comparison")

case_summaries = {c: xl_annual_summary(load_case(c)).iloc[-1] for c in ["bear", "base", "bull"]}

metrics = [
    ("Y5 ARR", "arr_eop", "dollar"),
    ("Y5 Revenue", "revenue", "dollar"),
    ("Y5 EBITDA", "ebitda", "dollar"),
    ("Y5 Margin", "ebitda_margin", "pct"),
    ("Y5 EoP Cash", "cash_eop", "dollar"),
]

# Build HTML table for full alignment control
header_cells = '<td style="padding:8px 12px; background:#1F3864; color:white; font-weight:600; text-align:left">Metric</td>'
for c in ["bear", "base", "bull"]:
    header_cells += f'<td style="padding:8px 12px; background:#1F3864; color:white; font-weight:600; text-align:right">{A.CASE_LABELS[c]}</td>'

table_rows = [f'<tr>{header_cells}</tr>']
for label, field, kind in metrics:
    row = f'<td style="padding:6px 12px; font-weight:500; text-align:left">{label}</td>'
    for c in ["bear", "base", "bull"]:
        v = case_summaries[c][field]
        if kind == "dollar":
            txt = fmt_dollar(v)
        elif kind == "pct":
            txt = fmt_pct(v)
        else:
            txt = str(v)
        row += f'<td style="padding:6px 12px; text-align:right; font-variant-numeric:tabular-nums">{txt}</td>'
    table_rows.append(f'<tr style="border-bottom:1px solid #eee">{row}</tr>')

cmp_html = '<table style="width:100%; border-collapse:collapse; font-family:-apple-system,sans-serif; font-size:14px">' + "".join(table_rows) + '</table>'
st.markdown(cmp_html, unsafe_allow_html=True)

st.markdown("---")
st.caption(
    "**Notes.** Default (no overrides) loads pre-extracted monthly results from the calibrated Excel v14 model. "
    "Slider overrides recompute with a Python implementation of the model — directional impact is correct, exact magnitudes may diverge by 5–15% vs. the Excel calibrated baseline. "
    "Cash trajectory excludes the modeled capital-injection trigger from the Excel — view as 'cash before raise'."
)
