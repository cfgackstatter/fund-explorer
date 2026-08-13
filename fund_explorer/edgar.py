"""SEC EDGAR fund family / series / class lookup via edgartools."""

from __future__ import annotations

import re
from functools import lru_cache

import pandas as pd
from edgar import set_identity
from edgar.funds.reference import get_fund_reference_data

from fund_explorer.config import EDGAR_IDENTITY

# Class names that typically mean institutional / low-load share classes
_INST_RE = re.compile(
    r"(class\s*i\b|institutional|\binst\b|admiral|\br6\b|\by\b)",
    re.IGNORECASE,
)


@lru_cache(maxsize=1)
def _reference():
    set_identity(EDGAR_IDENTITY)
    return get_fund_reference_data()


def search_managers(query: str, limit: int = 40) -> pd.DataFrame:
    """Search registered investment companies (fund families) by name fragment."""
    q = (query or "").strip()
    if len(q) < 2:
        return pd.DataFrame(columns=["cik", "name", "city", "state", "file_number"])

    hits = _reference().find_by_name(q, search_type="company")[:limit]
    return pd.DataFrame(
        [
            {
                "cik": h.cik,
                "name": h.name,
                "city": h.city or "",
                "state": h.state or "",
                "file_number": h.file_number or "",
            }
            for h in hits
        ]
    )


def funds_for_companies(ciks: list[str]) -> pd.DataFrame:
    """All share classes with tickers for the given company CIKs."""
    ref = _reference()
    rows: list[dict] = []
    for cik in ciks:
        company = ref.get_company(cik)
        company_name = company.name if company else cik
        for series in ref.get_series_for_company(cik) or []:
            for cls in ref.get_classes_for_series(series.series_id) or []:
                ticker = (cls.ticker or "").strip()
                if not ticker:
                    continue
                rows.append(
                    {
                        "ticker": ticker.upper(),
                        "series_name": series.name,
                        "class_name": cls.name,
                        "company_name": company_name,
                        "cik": cik,
                        "series_id": series.series_id,
                        "class_id": cls.class_id,
                        "institutional": bool(_INST_RE.search(cls.name or "")),
                    }
                )
    if not rows:
        return pd.DataFrame(
            columns=[
                "ticker",
                "series_name",
                "class_name",
                "company_name",
                "cik",
                "series_id",
                "class_id",
                "institutional",
            ]
        )
    return pd.DataFrame(rows).drop_duplicates(subset=["ticker"]).reset_index(drop=True)


def is_institutional(class_name: str) -> bool:
    return bool(_INST_RE.search(class_name or ""))
