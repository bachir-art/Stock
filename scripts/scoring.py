"""Rule-based buy/hold/sell scoring for a single stock's fundamentals + momentum.

Each metric is linearly mapped onto a -1..+1 scale between two anchor points
(the value that scores -1 and the value that scores +1); anchors encode
direction, so a "lower is better" metric like P/E just lists its anchors in
that order. Category scores average their available metrics; the composite
averages category scores weighted by CATEGORY_WEIGHTS, renormalized over
whichever categories have data. This is a simplified, transparent heuristic
(no sector-relative percentiles) — treat it as a starting point, not advice.
"""

CATEGORY_WEIGHTS = {
    "valuation": 0.20,
    "growth": 0.20,
    "profitability": 0.20,
    "financial_health": 0.20,
    "momentum": 0.10,
    "analyst": 0.10,
}

BUY_THRESHOLD = 0.30
SELL_THRESHOLD = -0.30


def scale(value, at_minus1, at_plus1):
    """Map value to [-1, 1] between two anchors. Anchor order encodes direction."""
    if value is None:
        return None
    span = at_plus1 - at_minus1
    frac = (value - at_minus1) / span
    frac = max(0.0, min(1.0, frac))
    return frac * 2 - 1


def _avg(scores):
    vals = [s for s in scores if s is not None]
    return (sum(vals) / len(vals)) if vals else None


def score_valuation(info):
    metrics = {
        "Trailing P/E": (info.get("trailingPE"), 45, 12),
        "PEG ratio": (info.get("pegRatio") or info.get("trailingPegRatio"), 3.0, 0.8),
        "Price/Book": (info.get("priceToBook"), 8, 1.5),
    }
    detail = {name: scale(v, lo, hi) for name, (v, lo, hi) in metrics.items()}
    return _avg(detail.values()), detail


def score_growth(info):
    metrics = {
        "Revenue growth (YoY)": (info.get("revenueGrowth"), -0.05, 0.20),
        "Earnings growth (YoY)": (info.get("earningsGrowth"), -0.10, 0.25),
    }
    detail = {name: scale(v, lo, hi) for name, (v, lo, hi) in metrics.items()}
    return _avg(detail.values()), detail


def score_profitability(info):
    metrics = {
        "Return on equity": (info.get("returnOnEquity"), 0.05, 0.30),
        "Operating margin": (info.get("operatingMargins"), 0.05, 0.30),
        "Profit margin": (info.get("profitMargins"), 0.02, 0.20),
    }
    detail = {name: scale(v, lo, hi) for name, (v, lo, hi) in metrics.items()}
    return _avg(detail.values()), detail


def score_financial_health(info):
    metrics = {
        "Debt/Equity": (info.get("debtToEquity"), 200, 30),
        "Current ratio": (info.get("currentRatio"), 0.8, 2.5),
    }
    detail = {name: scale(v, lo, hi) for name, (v, lo, hi) in metrics.items()}
    return _avg(detail.values()), detail


def score_momentum(info):
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    dma50 = info.get("fiftyDayAverage")
    dma200 = info.get("twoHundredDayAverage")

    vs50 = (price / dma50 - 1) if price and dma50 else None
    vs200 = (price / dma200 - 1) if price and dma200 else None

    metrics = {
        "Price vs 200-day avg": (vs200, -0.15, 0.15),
        "Price vs 50-day avg": (vs50, -0.10, 0.10),
    }
    detail = {name: scale(v, lo, hi) for name, (v, lo, hi) in metrics.items()}
    return _avg(detail.values()), detail


def score_analyst(info):
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    target = info.get("targetMeanPrice")
    upside = (target / price - 1) if price and target else None

    metrics = {
        "Analyst rating (1=Strong Buy..5=Sell)": (info.get("recommendationMean"), 4.0, 1.5),
        "Upside to analyst target": (upside, -0.10, 0.20),
    }
    detail = {name: scale(v, lo, hi) for name, (v, lo, hi) in metrics.items()}
    return _avg(detail.values()), detail


CATEGORY_SCORERS = {
    "valuation": score_valuation,
    "growth": score_growth,
    "profitability": score_profitability,
    "financial_health": score_financial_health,
    "momentum": score_momentum,
    "analyst": score_analyst,
}


def compute_scores(info):
    """Returns (composite, signal, categories) where categories maps
    category -> {"score": float|None, "detail": {metric: score|None}}."""
    categories = {}
    for name, fn in CATEGORY_SCORERS.items():
        score, detail = fn(info)
        categories[name] = {"score": score, "detail": detail}

    weighted_sum = 0.0
    weight_total = 0.0
    for name, weight in CATEGORY_WEIGHTS.items():
        score = categories[name]["score"]
        if score is not None:
            weighted_sum += weight * score
            weight_total += weight

    composite = (weighted_sum / weight_total) if weight_total > 0 else None

    if composite is None:
        signal = "NO DATA"
    elif composite >= BUY_THRESHOLD:
        signal = "BUY"
    elif composite <= SELL_THRESHOLD:
        signal = "SELL"
    else:
        signal = "HOLD"

    return composite, signal, categories
