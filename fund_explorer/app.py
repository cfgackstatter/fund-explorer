"""Dash UI: search managers → load funds → chart adjusted returns."""

from __future__ import annotations

import io

import pandas as pd
import plotly.graph_objects as go
from dash import ALL, Dash, Input, Output, State, ctx, dash_table, dcc, html
from dash.exceptions import PreventUpdate

from fund_explorer.config import BENCHMARK_COLORS, BENCHMARKS, CHART_COLORS, PERIODS, THEME
from fund_explorer.edgar import funds_for_companies, search_managers
from fund_explorer.returns import multi_fund_returns
from fund_explorer.yahoo import (
    download_prices,
    fetch_metadata,
    format_aum,
    format_pct,
    inception_str,
)

# In-process caches (populated after "Load funds" / first benchmark pick)
_FUNDS: pd.DataFrame = pd.DataFrame()
_PRICES: pd.DataFrame = pd.DataFrame()
_BENCHMARK_PRICES: pd.DataFrame = pd.DataFrame()

_BENCH_LABEL = {b["ticker"]: f"{b['label']} ({b['ticker']})" for b in BENCHMARKS}

_FONT = "Inter, Segoe UI, system-ui, sans-serif"


def _expense_ratio(row) -> float:
    # annualReportExpenseRatio is a ratio (0.0177); netExpenseRatio is often percent points (1.77)
    ar = row.get("annualReportExpenseRatio")
    if pd.notna(ar):
        return float(ar)
    ne = row.get("netExpenseRatio")
    if pd.notna(ne):
        return float(ne) / 100.0
    return float("nan")


def _enrich(edgar_funds: pd.DataFrame) -> pd.DataFrame:
    meta = fetch_metadata(edgar_funds["ticker"].tolist())
    merged = edgar_funds.merge(meta, on="ticker", how="left")
    merged["aum_label"] = merged["aum"].map(format_aum)
    merged["expense_ratio"] = merged.apply(_expense_ratio, axis=1)
    merged["expense_label"] = merged["expense_ratio"].map(
        lambda v: format_pct(v, as_ratio=True)
    )
    merged["yield_label"] = merged["yield"].map(lambda v: format_pct(v, as_ratio=True))
    merged["ytd_label"] = merged["ytdReturn"].map(lambda v: format_pct(v, as_ratio=False))
    merged["inception"] = merged["fundInceptionDate"].map(inception_str)
    return merged.sort_values("aum", ascending=False, na_position="last").reset_index(drop=True)


def _unique_lowest_fee(df: pd.DataFrame) -> pd.DataFrame:
    """One share class per fund (series), preferring the lowest expense ratio."""
    if df.empty:
        return df
    work = df.copy()
    if "expense_ratio" not in work.columns:
        work["expense_ratio"] = float("nan")
    work["_fee"] = pd.to_numeric(work["expense_ratio"], errors="coerce")
    work["_inst"] = work["institutional"].fillna(False).astype(bool).astype(int)
    work["_aum"] = pd.to_numeric(work.get("aum"), errors="coerce")
    key = "series_id" if "series_id" in work.columns else "series_name"
    work = work.sort_values(
        by=["_fee", "_inst", "_aum"],
        ascending=[True, False, False],
        na_position="last",
    )
    work = work.drop_duplicates(subset=[key], keep="first")
    return (
        work.drop(columns=["_fee", "_inst", "_aum"])
        .sort_values("aum", ascending=False, na_position="last")
        .reset_index(drop=True)
    )


def _table_records(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []
    cols = [
        "ticker",
        "series_name",
        "class_name",
        "company_name",
        "aum_label",
        "category",
        "expense_label",
        "yield_label",
        "ytd_label",
        "morningStarOverallRating",
        "inception",
    ]
    view = df.copy()
    for c in cols:
        if c not in view.columns:
            view[c] = ""
    view = view[cols].fillna("")
    view["morningStarOverallRating"] = view["morningStarOverallRating"].apply(
        lambda x: "" if x == "" or pd.isna(x) else str(int(x)) if float(x) == int(float(x)) else str(x)
    )
    return view.to_dict("records")


def _family_record(row) -> dict:
    return {
        "cik": str(row["cik"]),
        "name": row["name"],
        "city": row.get("city") or "",
        "state": row.get("state") or "",
    }


def _loc(rec: dict) -> str:
    return ", ".join(p for p in (rec.get("city"), rec.get("state")) if p)


def _chips(selected: list[dict]) -> list:
    if not selected:
        return [html.P("None yet — search and add families. Picks stay across searches.", className="hint")]
    chips = []
    for rec in selected:
        cik = str(rec["cik"])
        loc = _loc(rec)
        title = rec["name"] + (f" ({loc})" if loc else "")
        chips.append(
            html.Span(
                [
                    html.Span(rec["name"], title=title),
                    html.Button(
                        "×",
                        id={"type": "remove-family", "cik": cik},
                        className="chip-x",
                        n_clicks=0,
                        title="Remove",
                    ),
                ],
                className="chip",
            )
        )
    return chips


def _hits(results: list[dict] | None, selected_ciks: set[str]):
    hint_style = {"padding": "8px 10px"}
    if results is None:
        return html.P(
            "Type a family name (AQR, Vanguard, …) and press Search or Enter.",
            className="hint",
            style=hint_style,
        )
    if not results:
        return html.P("No matching families.", className="hint", style=hint_style)
    rows = []
    for rec in results:
        cik = str(rec["cik"])
        added = cik in selected_ciks
        loc = _loc(rec)
        meta = f"{cik}" + (f"  ·  {loc}" if loc else "")
        rows.append(
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(rec["name"], className="hit-name", title=rec["name"]),
                            html.Span(meta, className="hit-meta"),
                        ],
                        className="hit-text",
                    ),
                    html.Button(
                        "Added" if added else "Add",
                        id={"type": "add-family", "cik": cik},
                        className="btn btn-sm " + ("btn-added" if added else "btn-ghost"),
                        n_clicks=0,
                    ),
                ],
                className="hit" + (" is-added" if added else ""),
            )
        )
    return rows


def _chart_layout(**extra) -> dict:
    layout = dict(
        font=dict(family=_FONT, size=12, color=THEME["text"]),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="rgba(15, 23, 42, 0.94)",
            bordercolor="rgba(255,255,255,0.06)",
            font=dict(family=_FONT, size=12, color="#f8fafc"),
            align="left",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.04,
            x=0,
            xanchor="left",
            font=dict(size=11, color=THEME["text"]),
            bgcolor="rgba(0,0,0,0)",
            itemsizing="constant",
            itemwidth=32,
            tracegroupgap=4,
        ),
        xaxis=dict(
            title=None,
            showgrid=False,
            showline=False,
            zeroline=False,
            ticks="",
            showspikes=True,
            spikemode="across",
            spikesnap="cursor",
            spikecolor="#cbd5e1",
            spikethickness=1,
            spikedash="dot",
            tickfont=dict(size=11, color=THEME["muted"]),
            hoverformat="%b %d, %Y",
        ),
        yaxis=dict(
            title=None,
            side="right",
            showgrid=True,
            gridcolor="rgba(15, 23, 42, 0.07)",
            gridwidth=1,
            zeroline=True,
            zerolinecolor="rgba(15, 23, 42, 0.22)",
            zerolinewidth=1,
            ticksuffix="%",
            tickfont=dict(size=11, color=THEME["muted"]),
            separatethousands=True,
            fixedrange=False,
        ),
        margin=dict(t=48, b=28, l=12, r=56),
        height=420,
    )
    layout.update(extra)
    return layout


def _empty_chart(title: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        **_chart_layout(
            title=dict(
                text=title,
                x=0.5,
                xanchor="center",
                y=0.55,
                font=dict(size=13, color=THEME["muted"]),
            ),
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            showlegend=False,
            margin=dict(t=24, b=24, l=24, r=24),
        )
    )
    return fig


def _ensure_benchmark_prices(tickers: list[str]) -> None:
    """Download any missing benchmark series and keep them across fund loads."""
    global _BENCHMARK_PRICES
    missing = [t for t in tickers if t not in _BENCHMARK_PRICES.columns]
    if not missing:
        return
    fresh = download_prices(missing, auto_adjust=True)
    if fresh.empty:
        return
    if _BENCHMARK_PRICES.empty:
        _BENCHMARK_PRICES = fresh
    else:
        _BENCHMARK_PRICES = _BENCHMARK_PRICES.join(fresh, how="outer")


def _chart_prices(fund_tickers: list[str], bench_tickers: list[str]) -> pd.DataFrame:
    _ensure_benchmark_prices(bench_tickers)
    frame = pd.DataFrame()
    if fund_tickers and not _PRICES.empty:
        cols = [t for t in fund_tickers if t in _PRICES.columns]
        if cols:
            frame = _PRICES[cols].copy()
    for t in bench_tickers:
        if t in _BENCHMARK_PRICES.columns:
            frame[t] = _BENCHMARK_PRICES[t]
    return frame


def _add_return_trace(fig: go.Figure, series: pd.Series, name: str, color: str, dashed: bool) -> None:
    fig.add_trace(
        go.Scatter(
            x=series.index,
            y=series,
            mode="lines",
            name=name,
            line=dict(
                width=1.85 if dashed else 2.15,
                color=color,
                dash="dash" if dashed else "solid",
                shape="linear",
            ),
            hovertemplate="<b>%{y:.2f}%</b><extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[series.index[-1]],
            y=[series.iloc[-1]],
            mode="markers",
            marker=dict(size=7 if dashed else 8, color=color, line=dict(width=1.6, color="#ffffff")),
            name=name,
            showlegend=False,
            hoverinfo="skip",
            cliponaxis=False,
        )
    )


def create_app() -> Dash:
    app = Dash(
        __name__,
        suppress_callback_exceptions=True,
        title="Fund Explorer",
        meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}],
        external_stylesheets=[
            "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"
        ],
    )

    app.layout = html.Div(
        [
            html.Header(
                [
                    html.Div(
                        [
                            html.Span(className="mark"),
                            html.Div(
                                [
                                    html.H1("Fund Explorer"),
                                    html.P("SEC families · Yahoo adjusted returns"),
                                ]
                            ),
                        ],
                        className="brand",
                    ),
                    html.Div(
                        [
                            dcc.Input(
                                id="manager-query",
                                type="text",
                                placeholder="Search fund family…",
                                debounce=True,
                                n_submit=0,
                                autoComplete="off",
                            ),
                            html.Button("Search", id="search-btn", n_clicks=0, className="btn btn-secondary"),
                            html.Button(
                                "Load funds",
                                id="load-btn",
                                n_clicks=0,
                                className="btn btn-primary",
                                disabled=True,
                            ),
                        ],
                        className="search-row",
                    ),
                ],
                className="topbar",
            ),
            html.Section(
                [
                    html.Div(
                        [
                            html.Span("Families to load", className="panel-title"),
                            html.Div(
                                [
                                    html.Span(id="selected-count", className="panel-meta"),
                                    html.Button("Clear", id="clear-families", n_clicks=0, className="btn btn-text"),
                                ],
                                style={"display": "flex", "alignItems": "center", "gap": "4px"},
                            ),
                        ],
                        className="panel-head",
                    ),
                    html.Div(id="family-chips", className="chips"),
                    html.Div(id="search-hits", className="hits"),
                    dcc.Loading(
                        html.Div(id="load-status", className="status"),
                        type="circle",
                        color=THEME["primary"],
                    ),
                ],
                className="panel",
            ),
            html.Section(
                [
                    html.Div(
                        [
                            html.Span("Share classes", className="panel-title"),
                            html.Div(
                                dcc.RadioItems(
                                    id="class-filter",
                                    options=[
                                        {"label": "All", "value": "all"},
                                        {"label": "Institutional", "value": "inst"},
                                        {"label": "Unique (lowest fee)", "value": "unique"},
                                    ],
                                    value="unique",
                                    inline=True,
                                ),
                                className="seg",
                                title="Unique keeps one share class per fund, the cheapest when fees are known",
                            ),
                        ],
                        className="panel-head",
                    ),
                    dash_table.DataTable(
                        id="funds-table",
                        columns=[
                            {"name": "Ticker", "id": "ticker"},
                            {"name": "Series", "id": "series_name"},
                            {"name": "Class", "id": "class_name"},
                            {"name": "Family", "id": "company_name"},
                            {"name": "AUM", "id": "aum_label"},
                            {"name": "Category", "id": "category"},
                            {"name": "Expense", "id": "expense_label"},
                            {"name": "Yield", "id": "yield_label"},
                            {"name": "YTD", "id": "ytd_label"},
                            {"name": "★", "id": "morningStarOverallRating"},
                            {"name": "Inception", "id": "inception"},
                        ],
                        data=[],
                        row_selectable="multi",
                        selected_rows=[],
                        page_size=10,
                        sort_action="native",
                        filter_action="native",
                        filter_options={"case": "insensitive", "placeholder_text": "Filter…"},
                        cell_selectable=False,
                        style_as_list_view=True,
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "fontSize": "12px",
                            "fontFamily": _FONT,
                            "padding": "5px 8px",
                            "textAlign": "left",
                            "minWidth": "52px",
                            "maxWidth": "200px",
                            "overflow": "hidden",
                            "textOverflow": "ellipsis",
                            "border": "none",
                            "borderBottom": f"1px solid {THEME['background']}",
                        },
                        style_header={
                            "fontWeight": "600",
                            "backgroundColor": THEME["header"],
                            "color": "#f8fafc",
                            "fontSize": "10.5px",
                            "letterSpacing": "0.04em",
                            "textTransform": "uppercase",
                            "padding": "8px",
                            "border": "none",
                        },
                        style_filter={
                            "fontSize": "11px",
                            "padding": "4px 8px",
                            "backgroundColor": "#f8fafc",
                            "color": THEME["text"],
                            "border": "none",
                            "borderBottom": f"1px solid {THEME['background']}",
                        },
                        style_data_conditional=[
                            {"if": {"row_index": "odd"}, "backgroundColor": "#f8fafc"},
                            {
                                "if": {"state": "selected"},
                                "backgroundColor": "#ccfbf1",
                                "border": "none",
                            },
                        ],
                        css=[{"selector": ".dash-spreadsheet-inner tr", "rule": "border: none;"}],
                    ),
                ],
                className="panel",
            ),
            html.Section(
                [
                    html.Div(
                        [
                            html.Span("Cumulative return", className="panel-title"),
                            html.Div(
                                dcc.RadioItems(
                                    id="period",
                                    options=[{"label": k.upper(), "value": k} for k in PERIODS],
                                    value="3y",
                                    inline=True,
                                ),
                                className="seg",
                            ),
                        ],
                        className="panel-head",
                    ),
                    html.Div(
                        [
                            html.Span("Benchmarks", className="panel-title"),
                            html.Div(
                                dcc.Checklist(
                                    id="benchmarks",
                                    options=[
                                        {"label": b["ticker"], "value": b["ticker"]}
                                        for b in BENCHMARKS
                                    ],
                                    value=[],
                                    inline=True,
                                ),
                                className="seg",
                                title=" · ".join(f"{b['ticker']} {b['label']}" for b in BENCHMARKS),
                            ),
                        ],
                        className="panel-head",
                    ),
                    dcc.Loading(
                        dcc.Graph(
                            id="returns-chart",
                            config={"displayModeBar": False, "responsive": True},
                            style={"height": "100%"},
                        ),
                        type="circle",
                        color=THEME["primary"],
                        className="chart-wrap",
                    ),
                ],
                className="panel",
            ),
            dcc.Store(id="funds-store"),
            dcc.Store(id="search-results"),
            dcc.Store(id="selected-managers", data=[]),
        ],
        className="app",
    )

    @app.callback(
        Output("search-results", "data"),
        Input("search-btn", "n_clicks"),
        Input("manager-query", "n_submit"),
        State("manager-query", "value"),
        prevent_initial_call=True,
    )
    def on_search(_clicks, _submit, query):
        df = search_managers(query or "")
        if df.empty:
            return []
        return [_family_record(r) for _, r in df.iterrows()]

    @app.callback(
        Output("family-chips", "children"),
        Output("search-hits", "children"),
        Output("selected-count", "children"),
        Output("load-btn", "children"),
        Output("load-btn", "disabled"),
        Input("selected-managers", "data"),
        Input("search-results", "data"),
    )
    def render_families(selected, results):
        selected = selected or []
        ciks = {str(s["cik"]) for s in selected}
        n = len(selected)
        count = f"{n} selected" if n else ""
        load_label = "Load funds" if n == 0 else f"Load {n} {'family' if n == 1 else 'families'}"
        return _chips(selected), _hits(results, ciks), count, load_label, n == 0

    @app.callback(
        Output("selected-managers", "data"),
        Input({"type": "add-family", "cik": ALL}, "n_clicks"),
        Input({"type": "remove-family", "cik": ALL}, "n_clicks"),
        Input("clear-families", "n_clicks"),
        State("selected-managers", "data"),
        State("search-results", "data"),
        prevent_initial_call=True,
    )
    def update_selected(_add, _remove, clear_n, selected, results):
        tid = ctx.triggered_id
        triggered_val = ctx.triggered[0]["value"] if ctx.triggered else None
        if not triggered_val:
            raise PreventUpdate

        selected = list(selected or [])
        if tid == "clear-families":
            return [] if clear_n else selected

        if not isinstance(tid, dict):
            raise PreventUpdate

        cik = str(tid["cik"])
        if tid["type"] == "remove-family" or (
            tid["type"] == "add-family" and any(str(s["cik"]) == cik for s in selected)
        ):
            return [s for s in selected if str(s["cik"]) != cik]

        if tid["type"] == "add-family":
            hit = next((r for r in (results or []) if str(r["cik"]) == cik), None)
            if hit:
                selected.append(hit)
            return selected

        raise PreventUpdate

    @app.callback(
        Output("funds-store", "data"),
        Output("load-status", "children"),
        Input("load-btn", "n_clicks"),
        State("selected-managers", "data"),
        prevent_initial_call=True,
    )
    def on_load(_n, selected):
        global _FUNDS, _PRICES
        ciks = [str(s["cik"]) for s in (selected or [])]
        if not ciks:
            return None, "Select at least one fund family."

        edgar_df = funds_for_companies(ciks)
        if edgar_df.empty:
            _FUNDS, _PRICES = pd.DataFrame(), pd.DataFrame()
            return None, "No tickers found for those families."

        enriched = _enrich(edgar_df)
        prices = download_prices(enriched["ticker"].tolist(), auto_adjust=True)
        _FUNDS, _PRICES = enriched, prices

        n_px = prices.shape[1] if not prices.empty else 0
        n_fam = enriched["company_name"].nunique() if "company_name" in enriched.columns else len(ciks)
        status = (
            f"Loaded {len(enriched)} share classes from {n_fam} "
            f"{'family' if n_fam == 1 else 'families'} "
            f"({n_px} with Yahoo price history). Select rows to chart."
        )
        return enriched.to_json(date_format="iso", orient="split"), status

    @app.callback(
        Output("funds-table", "data"),
        Output("funds-table", "selected_rows"),
        Input("funds-store", "data"),
        Input("class-filter", "value"),
    )
    def refresh_table(store, class_filter):
        if not store:
            return [], []
        df = pd.read_json(io.StringIO(store), orient="split")
        if class_filter == "inst":
            df = df[df["institutional"].astype(bool)]
        elif class_filter == "unique":
            df = _unique_lowest_fee(df)
        records = _table_records(df)
        n = min(3, len(records))
        return records, list(range(n))

    @app.callback(
        Output("returns-chart", "figure"),
        Input("funds-table", "selected_rows"),
        Input("funds-table", "data"),
        Input("period", "value"),
        Input("benchmarks", "value"),
    )
    def update_chart(selected_rows, table_data, period, benchmarks):
        fund_tickers = []
        if table_data and selected_rows:
            fund_tickers = [table_data[i]["ticker"] for i in selected_rows if i < len(table_data)]
        bench_tickers = [t for t in (benchmarks or []) if t in _BENCH_LABEL]
        if not fund_tickers and not bench_tickers:
            return _empty_chart("Select funds or a benchmark to chart")

        prices = _chart_prices(fund_tickers, bench_tickers)
        rets = multi_fund_returns(prices, fund_tickers + bench_tickers, period)
        if rets.empty:
            return _empty_chart("No price data for the selection")

        label_map = {r["ticker"]: f"{r['series_name']} ({r['ticker']})" for r in (table_data or [])}
        label_map.update(_BENCH_LABEL)

        fig = go.Figure()
        fund_i = 0
        bench_i = 0
        for t in rets.columns:
            s = rets[t].dropna()
            if s.empty:
                continue
            is_bench = t in _BENCH_LABEL and t in bench_tickers
            if is_bench:
                color = BENCHMARK_COLORS[bench_i % len(BENCHMARK_COLORS)]
                bench_i += 1
            else:
                color = CHART_COLORS[fund_i % len(CHART_COLORS)]
                fund_i += 1
            _add_return_trace(fig, s, label_map.get(t, t), color, dashed=is_bench)
        fig.update_layout(
            **_chart_layout(
                title=None,
                colorway=list(CHART_COLORS),
                spikedistance=-1,
            )
        )
        return fig

    return app
