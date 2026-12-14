# Fund Explorer

Search mutual-fund **families** in SEC EDGAR, load share-class tickers and Yahoo Finance metadata, and chart **adjusted** cumulative returns against a few long-history ETF benchmarks.

The UI is a [Dash](https://dash.plotly.com/) app (Plotly charts, no separate Node frontend).

App: [http://127.0.0.1:8050](http://127.0.0.1:8050)

## Setup

Python **3.12+** (developed and tested on 3.14). The SEC requires a real contact in the User-Agent.

```bash
make install
export EDGAR_IDENTITY="Your Name you@example.com"
make run
```

`make install` creates `./venv` with the current `python3` and installs this package. If Ubuntu (or another OS upgrade) changes the system Python, the next `make install` or `make run` rebuilds the virtualenv. `make venv` always recreates it.

Without Make:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -U pip
python -m pip install -e .
export EDGAR_IDENTITY="Your Name you@example.com"
fund-explorer
# equivalent: python -m fund_explorer
# or:         python application.py
```

`requirements.txt` lists the same pinned direct dependencies as `pyproject.toml`. Transitive packages (Flask, NumPy, PyArrow, and the rest) are installed by those pins and are not listed separately.

## Dependencies

| Package | Version | Role |
|---------|---------|------|
| dash | 4.5.2 | UI |
| plotly | 7.2.0 | Charts |
| pandas | 3.1.2 | Tables |
| yfinance | 1.8.0 | Metadata and prices |
| edgartools | 6.6.0 | SEC fund reference data |

## Usage

1. Type a fund-family keyword (e.g. `AQR`, `Vanguard`) → **Search** (or press Enter)
2. **Add** one or more families. Search again to add more — previous picks stay in the basket
3. **Load funds** for every selected family
4. Filter share classes: **All**, **Institutional**, or **Unique (lowest fee)** (one class per fund, cheapest when fees are known)
5. Select table rows and optional benchmarks → chart adjusted cumulative returns

Table filters are case-insensitive. Benchmarks are dashed overlays; prices are cached after the first pick.

| Ticker | Role | ETF history from |
|--------|------|------------------|
| SPY | US stocks (S&P 500) | 1993 |
| EFA | Intl developed | 2001 |
| AGG | US core bonds | 2003 |
| BIL | T-bills (1–3 month) | 2007 |
| GLD | Gold | 2004 |
| VNQ | US REITs | 2004 |

## Data

| Field | Source | Meaning |
|-------|--------|---------|
| Family / series / class / ticker | SEC EDGAR | Share-class identity |
| AUM, expense, category, Morningstar, inception | Yahoo `info` | Fund snapshot when available |
| **YTD** (table) | Yahoo `ytdReturn` | Year-to-date **total return** |
| **Yield** (table) | Yahoo `yield` | Trailing 12-month distribution yield (not adj vs unadj return) |
| Chart | Yahoo adjusted closes | Total return, shared start date across selected series |

## Project layout

```
pyproject.toml       # package metadata and pinned dependencies
requirements.txt     # same direct pins, for pip install -r
fund_explorer/
  app.py             # Dash UI
  assets/style.css   # layout, table, chart
  config.py          # identity, periods, theme, benchmarks
  edgar.py           # SEC family / series / class lookup
  yahoo.py           # Yahoo metadata + price download
  returns.py         # windows + cumulative returns
application.py       # python application.py
Funds.ipynb          # same pipeline, exploratory
Makefile
```

## Environment

| Variable | Purpose |
|----------|---------|
| `EDGAR_IDENTITY` | Name + email sent as SEC User-Agent (set a real contact) |
