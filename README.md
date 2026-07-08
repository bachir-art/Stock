# Stock Watchlist Dashboard

A static, self-updating dashboard that scores a watchlist of stocks Buy /
Hold / Sell from public fundamentals + price momentum, and publishes to
GitHub Pages on a schedule.

## How it works

1. `watchlist.yml` lists the tickers to track.
2. A GitHub Actions workflow (`.github/workflows/update-dashboard.yml`) runs
   every 4 hours on weekdays (and on manual dispatch, and on pushes that
   touch the watchlist/scripts/templates), fetching fundamentals for each
   ticker via [`yfinance`](https://github.com/ranaroussi/yfinance).
3. `scripts/scoring.py` maps each metric onto a -1..+1 scale and combines six
   weighted categories into a composite score:

   | Category | Weight | Metrics |
   |---|---|---|
   | Valuation | 20% | Trailing P/E, PEG ratio, Price/Book |
   | Growth | 20% | Revenue growth YoY, Earnings growth YoY |
   | Profitability | 20% | ROE, operating margin, profit margin |
   | Financial health | 20% | Debt/Equity, current ratio |
   | Momentum | 10% | Price vs. 50-day / 200-day moving average |
   | Analyst sentiment | 10% | Mean analyst rating, upside to mean target |

   Composite ≥ +0.30 → **Buy**, ≤ -0.30 → **Sell**, otherwise **Hold**.
   Missing metrics/categories are skipped and remaining weights renormalized.

4. `scripts/fetch_and_score.py` renders `templates/dashboard.html.j2` into
   `public/index.html`, which the workflow publishes to GitHub Pages.

This is a rule-based heuristic over public data, not investment advice — it
doesn't account for sector-relative valuation, qualitative factors, or your
own risk tolerance.

## Editing the watchlist

Edit `watchlist.yml` and push to `main` — the dashboard rebuilds
automatically. You can also trigger a rebuild manually from the Actions tab
("Update stock dashboard" → Run workflow).

## One-time setup

In the repo settings: **Settings → Pages → Source: GitHub Actions**. After
the next workflow run, the dashboard is live at the URL shown there (and in
the workflow run summary).

## Running locally

```bash
pip install -r requirements.txt
python scripts/fetch_and_score.py
open public/index.html   # or just open the file in a browser
```

## Tuning the scoring model

Anchor values and category weights live in `scripts/scoring.py` — adjust
`CATEGORY_WEIGHTS`, `BUY_THRESHOLD`/`SELL_THRESHOLD`, or the per-metric
anchors in each `score_*` function to match your own investment criteria.
