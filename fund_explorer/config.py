import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# SEC requires a descriptive User-Agent with contact info
EDGAR_IDENTITY = os.environ.get(
    "EDGAR_IDENTITY",
    "Fund Explorer fund.explorer@example.com",
)

START_DATE = "2000-01-01"

PERIODS = {
    "ytd": "ytd",
    "1m": 1,
    "3m": 3,
    "1y": 12,
    "3y": 36,
    "5y": 60,
    "10y": 120,
    "max": "max",
}

THEME = {
    "primary": "#0f766e",
    "secondary": "#334155",
    "background": "#f1f5f9",
    "surface": "#ffffff",
    "text": "#0f172a",
    "muted": "#64748b",
    "header": "#0b1220",
}

# Distinct hues, similar weight — readable on white, ok for 8–10 series
CHART_COLORS = (
    "#0d9488",
    "#2563eb",
    "#e11d48",
    "#7c3aed",
    "#d97706",
    "#0891b2",
    "#4f46e5",
    "#db2777",
    "#65a30d",
    "#334155",
)

# Long-history ETFs used as chart overlays (Yahoo adjusted). Keep this list short.
# Inception: SPY 1993, EFA 2001, AGG 2003, GLD 2004, VNQ 2004, BIL 2007.
BENCHMARKS = (
    {"ticker": "SPY", "label": "US stocks"},
    {"ticker": "EFA", "label": "Intl stocks"},
    {"ticker": "AGG", "label": "US bonds"},
    {"ticker": "BIL", "label": "T-bills"},
    {"ticker": "GLD", "label": "Gold"},
    {"ticker": "VNQ", "label": "REITs"},
)

BENCHMARK_COLORS = (
    "#0f172a",
    "#0369a1",
    "#57534e",
    "#a8a29e",
    "#b45309",
    "#3f6212",
)

# Yahoo info fields we surface in the table
YAHOO_META = (
    "longName",
    "category",
    "fundFamily",
    "totalAssets",
    "netAssets",
    "annualReportExpenseRatio",
    "netExpenseRatio",
    "yield",
    "ytdReturn",
    "morningStarOverallRating",
    "morningStarRiskRating",
    "beta3Year",
    "fundInceptionDate",
    "quoteType",
)
