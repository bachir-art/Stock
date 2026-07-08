#!/usr/bin/env python3
"""Fetch fundamentals for the watchlist, score each stock, and render the
static dashboard into public/index.html. Run by the scheduled GitHub Action;
safe to run locally too (writes into ./public)."""

import datetime as dt
import pathlib
import sys

import yaml
import yfinance as yf
from jinja2 import Environment, FileSystemLoader

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from scoring import compute_scores  # noqa: E402

ROOT = pathlib.Path(__file__).parent.parent
CATEGORY_LABELS = {
    "valuation": "Valuation",
    "growth": "Growth",
    "profitability": "Profitability",
    "financial_health": "Financial health",
    "momentum": "Momentum",
    "analyst": "Analyst",
}


def load_watchlist():
    with open(ROOT / "watchlist.yml") as f:
        data = yaml.safe_load(f)
    return data["tickers"]


def fetch_one(ticker):
    t = yf.Ticker(ticker)
    try:
        info = t.info
    except Exception as e:
        return {"ticker": ticker, "error": str(e)}

    if not info or info.get("regularMarketPrice") is None and info.get("currentPrice") is None:
        return {"ticker": ticker, "error": "no data returned"}

    price = info.get("currentPrice") or info.get("regularMarketPrice")
    prev_close = info.get("previousClose")
    change_pct = ((price / prev_close) - 1) * 100 if price and prev_close else None

    composite, signal, categories = compute_scores(info)

    return {
        "ticker": ticker,
        "name": info.get("shortName") or info.get("longName") or ticker,
        "sector": info.get("sector"),
        "price": price,
        "currency": info.get("currency", ""),
        "change_pct": change_pct,
        "composite": composite,
        "signal": signal,
        "categories": categories,
        "error": None,
    }


def main():
    tickers = load_watchlist()
    results = []
    for ticker in tickers:
        print(f"Fetching {ticker}...", file=sys.stderr)
        results.append(fetch_one(ticker))

    # Most actionable first: highest composite (BUY candidates) at the top,
    # errored/no-data rows at the bottom.
    results.sort(key=lambda r: (r["composite"] is None, -(r["composite"] or 0)))

    generated_at = dt.datetime.now(dt.timezone.utc)

    env = Environment(loader=FileSystemLoader(str(ROOT / "templates")))
    template = env.get_template("dashboard.html.j2")
    html = template.render(
        stocks=results,
        category_labels=CATEGORY_LABELS,
        generated_at=generated_at,
        buy_count=sum(1 for r in results if r["signal"] == "BUY"),
        hold_count=sum(1 for r in results if r["signal"] == "HOLD"),
        sell_count=sum(1 for r in results if r["signal"] == "SELL"),
        error_count=sum(1 for r in results if r["error"]),
    )

    public_dir = ROOT / "public"
    public_dir.mkdir(exist_ok=True)
    (public_dir / "index.html").write_text(html)
    print(f"Wrote {public_dir / 'index.html'}", file=sys.stderr)


if __name__ == "__main__":
    main()
