from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import quote_plus
from typing import Iterable

import feedparser
import pandas as pd
import yfinance as yf


DEFAULT_SYMBOL = "HFCL.NS"
MARKET_OPEN = "09:15"
OPENING_RANGE_MINUTES = 15

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


@dataclass(frozen=True)
class FVG:
    direction: str
    start_time: pd.Timestamp
    low: float
    high: float


@dataclass(frozen=True)
class NewsItem:
    title: str
    source: str
    link: str
    published: str
    score: int
    tags: list[str]


@dataclass(frozen=True)
class Signal:
    action: str
    direction: str
    confidence: str
    reason: str
    entry_zone: tuple[float, float] | None
    stop: float | None
    target: float | None
    details: list[str]
    news: list[NewsItem]


def fetch_intraday(symbol: str, interval: str, period: str) -> pd.DataFrame:
    data = yf.download(
        symbol,
        interval=interval,
        period=period,
        auto_adjust=False,
        progress=False,
        prepost=True,
        threads=False,
    )
    if data.empty:
        raise RuntimeError(f"No data returned for {symbol}. Check symbol, interval, or network.")

    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)

    data = data.rename(columns=str.title)
    required = {"Open", "High", "Low", "Close", "Volume"}
    missing = required.difference(data.columns)
    if missing:
        raise RuntimeError(f"Downloaded data missing columns: {', '.join(sorted(missing))}")

    if data.index.tz is None:
        data.index = data.index.tz_localize("UTC")
    data.index = data.index.tz_convert("Asia/Kolkata")
    return data.dropna(subset=["Open", "High", "Low", "Close"])


def add_vwap(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    typical = (out["High"] + out["Low"] + out["Close"]) / 3
    session = out.index.date
    pv = typical * out["Volume"].fillna(0)
    out["VWAP"] = pv.groupby(session).cumsum() / out["Volume"].fillna(0).groupby(session).cumsum()
    return out


def resample_ohlcv(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    grouped = df.resample(
        timeframe,
        origin="start_day",
        offset="15min",
        label="right",
        closed="right",
    ).agg(
        {
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum",
            "VWAP": "last",
        }
    )
    return grouped.dropna(subset=["Open", "High", "Low", "Close"])


def current_session(df: pd.DataFrame) -> pd.DataFrame:
    latest_date = df.index[-1].date()
    return df[df.index.date == latest_date]


def previous_session(df: pd.DataFrame) -> pd.DataFrame:
    dates = sorted(set(df.index.date))
    if len(dates) < 2:
        return pd.DataFrame()
    return df[df.index.date == dates[-2]]


def opening_range(session: pd.DataFrame, minutes: int = OPENING_RANGE_MINUTES) -> tuple[float, float] | None:
    if session.empty:
        return None
    start = session.index[0]
    end = start + pd.Timedelta(minutes=minutes)
    chunk = session[(session.index >= start) & (session.index < end)]
    if chunk.empty:
        return None
    return float(chunk["High"].max()), float(chunk["Low"].min())


def equal_levels(session: pd.DataFrame, side: str, lookback: int = 80, tolerance_pct: float = 0.0015) -> list[float]:
    recent = session.tail(lookback)
    series = recent["High"] if side == "high" else recent["Low"]
    levels: list[float] = []
    for value in series:
        if any(abs(value - existing) / existing <= tolerance_pct for existing in levels):
            continue
        near = (series.sub(value).abs() / value) <= tolerance_pct
        if int(near.sum()) >= 2:
            levels.append(float(value))
    return levels[-5:]


def find_fvgs(df: pd.DataFrame, lookback: int = 120) -> list[FVG]:
    candles = df.tail(lookback)
    fvgs: list[FVG] = []
    for i in range(2, len(candles)):
        first = candles.iloc[i - 2]
        third = candles.iloc[i]
        ts = candles.index[i]
        if third["Low"] > first["High"]:
            fvgs.append(FVG("bullish", ts, float(first["High"]), float(third["Low"])))
        if third["High"] < first["Low"]:
            fvgs.append(FVG("bearish", ts, float(third["High"]), float(first["Low"])))
    return fvgs


def candle_stats(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["Range"] = (out["High"] - out["Low"]).replace(0, pd.NA)
    out["Body"] = (out["Close"] - out["Open"]).abs()
    out["BodyPct"] = out["Body"] / out["Range"]
    out["VolumeAvg20"] = out["Volume"].rolling(20, min_periods=5).mean()
    out["BullishImpulse"] = (
        (out["Close"] > out["Open"])
        & (out["BodyPct"] >= 0.60)
        & (out["Volume"] >= out["VolumeAvg20"] * 1.3)
    )
    out["BearishImpulse"] = (
        (out["Close"] < out["Open"])
        & (out["BodyPct"] >= 0.60)
        & (out["Volume"] >= out["VolumeAvg20"] * 1.3)
    )
    return out


def swing_highs_lows(df: pd.DataFrame, lookback: int = 3) -> pd.DataFrame:
    out = df.copy()
    out["SwingHigh"] = out["High"] == out["High"].rolling(lookback * 2 + 1, center=True).max()
    out["SwingLow"] = out["Low"] == out["Low"].rolling(lookback * 2 + 1, center=True).min()
    return out


def nearest_target(levels: Iterable[float], price: float, direction: str) -> float | None:
    clean = sorted({float(x) for x in levels if pd.notna(x)})
    if direction == "long":
        above = [x for x in clean if x > price]
        return min(above) if above else None
    below = [x for x in clean if x < price]
    return max(below) if below else None


def scan_news(symbol_name: str = "HFCL", max_items: int = 8) -> list[NewsItem]:
    queries = [
        f'{symbol_name} stock defence telecom order',
        f'{symbol_name} defence contract',
        f'{symbol_name} telecom equipment order',
        'India defence stocks telecom order HFCL',
    ]
    positive_keywords = {
        "order": 2,
        "contract": 2,
        "defence": 2,
        "defense": 2,
        "army": 2,
        "railway": 1,
        "telecom": 2,
        "5g": 2,
        "export": 1,
        "approval": 1,
        "wins": 2,
        "bags": 2,
        "partnership": 1,
        "revenue": 1,
    }
    negative_keywords = {
        "falls": -2,
        "declines": -2,
        "loss": -2,
        "probe": -3,
        "penalty": -3,
        "downgrade": -2,
        "fraud": -4,
        "delay": -2,
        "cancels": -3,
        "cancelled": -3,
    }
    sector_tags = {
        "defence": ["defence", "defense", "army", "navy", "drdo", "bharat electronics", "paras defence"],
        "telecom": ["telecom", "5g", "fiber", "fibre", "optical", "network", "bsnl", "broadband"],
        "orders": ["order", "contract", "tender", "wins", "bags", "supply"],
        "risk": ["probe", "penalty", "downgrade", "delay", "cancel"],
    }

    seen: set[str] = set()
    items: list[NewsItem] = []
    for query in queries:
        url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"
        feed = feedparser.parse(url)
        for entry in feed.entries[: max_items * 2]:
            title = getattr(entry, "title", "").strip()
            link = getattr(entry, "link", "").strip()
            if not title or title in seen:
                continue
            seen.add(title)
            text = title.lower()
            score = sum(weight for word, weight in positive_keywords.items() if word in text)
            score += sum(weight for word, weight in negative_keywords.items() if word in text)
            tags = [tag for tag, words in sector_tags.items() if any(word in text for word in words)]
            source = getattr(getattr(entry, "source", None), "title", "Google News")
            published = getattr(entry, "published", "")
            if score != 0 or tags:
                items.append(NewsItem(title, source, link, published, score, tags))
            if len(items) >= max_items:
                break
        if len(items) >= max_items:
            break

    return sorted(items, key=lambda item: item.score, reverse=True)[:max_items]


def news_bias(news: list[NewsItem]) -> tuple[str, str]:
    if not news:
        return "neutral", "No relevant HFCL/defence/telecom headlines found in the news scan."
    total = sum(item.score for item in news[:5])
    risk_hits = sum(1 for item in news[:5] if "risk" in item.tags or item.score < 0)
    if risk_hits >= 2 or total <= -3:
        return "negative", "Recent headlines contain risk/negative terms; avoid chasing longs without strong confirmation."
    if total >= 4:
        return "positive", "Recent headlines lean supportive; bullish continuation gets more attention if price reclaims/holds VWAP."
    return "neutral", "News exists, but headline bias is mixed or weak; price confirmation still leads."


def analyze(
    symbol: str = DEFAULT_SYMBOL,
    interval: str = "1m",
    period: str = "5d",
    timeframe: str = "3min",
    include_news: bool = True,
) -> Signal:
    raw = fetch_intraday(symbol, interval, period)
    raw = add_vwap(raw)
    df = candle_stats(swing_highs_lows(resample_ohlcv(raw, timeframe)))
    session = current_session(df)
    prev = previous_session(df)
    if session.empty or len(session) < 25:
        news = scan_news() if include_news else []
        return Signal("WAIT", "none", "low", "Not enough current-session candles yet.", None, None, None, [], news)

    last = session.iloc[-1]
    price = float(last["Close"])
    vwap = float(last["VWAP"]) if pd.notna(last["VWAP"]) else None
    or_levels = opening_range(session)
    prev_high = float(prev["High"].max()) if not prev.empty else None
    prev_low = float(prev["Low"].min()) if not prev.empty else None
    eq_highs = equal_levels(session, "high")
    eq_lows = equal_levels(session, "low")

    buy_side = [x for x in [prev_high, or_levels[0] if or_levels else None, *eq_highs] if x is not None]
    sell_side = [x for x in [prev_low, or_levels[1] if or_levels else None, *eq_lows] if x is not None]

    recent = session.tail(40)
    recent_impulses = recent.tail(12)
    fvgs = find_fvgs(session)
    latest_bull_fvg = next((f for f in reversed(fvgs) if f.direction == "bullish"), None)
    latest_bear_fvg = next((f for f in reversed(fvgs) if f.direction == "bearish"), None)

    high_sweeps = []
    for level in buy_side:
        swept = recent[(recent["High"] > level) & (recent["Close"] < level)]
        if not swept.empty:
            high_sweeps.append((level, swept.index[-1], float(swept.iloc[-1]["High"])))

    low_sweeps = []
    for level in sell_side:
        swept = recent[(recent["Low"] < level) & (recent["Close"] > level)]
        if not swept.empty:
            low_sweeps.append((level, swept.index[-1], float(swept.iloc[-1]["Low"])))

    bearish_displacement = recent_impulses[recent_impulses["BearishImpulse"]]
    bullish_displacement = recent_impulses[recent_impulses["BullishImpulse"]]

    prior_swing_lows = session[session["SwingLow"]].tail(8)
    prior_swing_highs = session[session["SwingHigh"]].tail(8)
    recent_low_break = not prior_swing_lows.empty and price < float(prior_swing_lows["Low"].iloc[-1])
    recent_high_break = not prior_swing_highs.empty and price > float(prior_swing_highs["High"].iloc[-1])

    bearish_fvg_touch = latest_bear_fvg is not None and latest_bear_fvg.low <= price <= latest_bear_fvg.high
    bullish_fvg_touch = latest_bull_fvg is not None and latest_bull_fvg.low <= price <= latest_bull_fvg.high
    above_vwap = vwap is not None and price >= vwap
    below_vwap = vwap is not None and price <= vwap
    volume_holding = bool(pd.notna(last["VolumeAvg20"]) and last["Volume"] >= last["VolumeAvg20"] * 0.9)

    details = [
        f"Last price: {price:.2f}",
        f"VWAP: {vwap:.2f}" if vwap is not None else "VWAP unavailable",
        f"Previous day high/low: {prev_high:.2f}/{prev_low:.2f}" if prev_high and prev_low else "Previous day levels unavailable",
        f"Opening range high/low: {or_levels[0]:.2f}/{or_levels[1]:.2f}" if or_levels else "Opening range unavailable",
        f"Equal highs: {', '.join(f'{x:.2f}' for x in eq_highs) or 'none'}",
        f"Equal lows: {', '.join(f'{x:.2f}' for x in eq_lows) or 'none'}",
    ]
    news = scan_news() if include_news else []
    bias, bias_reason = news_bias(news)
    details.append(f"News bias: {bias} - {bias_reason}")

    if high_sweeps:
        level, sweep_time, sweep_high = high_sweeps[-1]
        stop = sweep_high
        target = nearest_target(sell_side, price, "short")
        missing = []
        if bearish_displacement.empty:
            missing.append("bearish displacement")
        if not recent_low_break:
            missing.append("bearish BOS")
        if not bearish_fvg_touch:
            missing.append("bearish FVG retrace")
        if not below_vwap:
            missing.append("VWAP rejection/failed reclaim")
        if not volume_holding:
            missing.append("volume holding")

        fvg_zone = (latest_bear_fvg.low, latest_bear_fvg.high) if latest_bear_fvg else None
        details.extend(
            [
                f"Bearish sweep: {level:.2f} swept at {sweep_time.strftime('%H:%M')}; sweep high {sweep_high:.2f}",
                "Bearish displacement: yes" if not bearish_displacement.empty else "Bearish displacement: no",
                "Bearish BOS: yes" if recent_low_break else "Bearish BOS: no",
                f"Bearish FVG: {fvg_zone[0]:.2f}-{fvg_zone[1]:.2f}" if fvg_zone else "Bearish FVG: none",
            ]
        )
        if not missing:
            confidence = "high" if bias != "positive" else "medium"
            return Signal("ENTER_SHORT", "short", confidence, "Full bearish sweep-displacement-BOS-FVG model aligned.", fvg_zone, stop, target, details, news)
        return Signal("WATCH_BEARISH", "short", "medium", "Bearish sweep exists; waiting for full confluence: " + ", ".join(missing), fvg_zone, stop, target, details, news)

    if low_sweeps:
        level, sweep_time, sweep_low = low_sweeps[-1]
        stop = sweep_low
        target = nearest_target(buy_side, price, "long")
        missing = []
        if bullish_displacement.empty:
            missing.append("bullish displacement")
        if not recent_high_break:
            missing.append("bullish BOS")
        if not bullish_fvg_touch:
            missing.append("bullish FVG retrace")
        if not above_vwap:
            missing.append("VWAP reclaim/hold")
        if not volume_holding:
            missing.append("volume holding")

        fvg_zone = (latest_bull_fvg.low, latest_bull_fvg.high) if latest_bull_fvg else None
        details.extend(
            [
                f"Bullish sweep: {level:.2f} swept at {sweep_time.strftime('%H:%M')}; sweep low {sweep_low:.2f}",
                "Bullish displacement: yes" if not bullish_displacement.empty else "Bullish displacement: no",
                "Bullish BOS: yes" if recent_high_break else "Bullish BOS: no",
                f"Bullish FVG: {fvg_zone[0]:.2f}-{fvg_zone[1]:.2f}" if fvg_zone else "Bullish FVG: none",
            ]
        )
        if not missing:
            confidence = "high" if bias != "negative" else "medium"
            return Signal("ENTER_LONG", "long", confidence, "Full bullish sweep-displacement-BOS-FVG model aligned.", fvg_zone, stop, target, details, news)
        return Signal("WATCH_BULLISH", "long", "medium", "Bullish sweep exists; waiting for full confluence: " + ", ".join(missing), fvg_zone, stop, target, details, news)

    return Signal(
        "WAIT",
        "none",
        "low",
        "No valid liquidity sweep in the recent window.",
        None,
        None,
        None,
        details,
        news,
    )


def print_signal(signal: Signal) -> None:
    decision_map = {
        "WAIT": "WAIT - no clean buy/sell yet",
        "WATCH_BULLISH": "LOOK FOR BUY - not ready yet",
        "WATCH_BEARISH": "LOOK FOR SELL - not ready yet",
        "ENTER_LONG": "BUY SETUP READY - confirm chart and risk first",
        "ENTER_SHORT": "SELL SETUP READY - confirm chart and risk first",
        "EXIT_LONG": "EXIT LONG - bullish setup invalidated or target reached",
        "EXIT_SHORT": "EXIT SHORT - bearish setup invalidated or target reached",
    }
    plain_decision = decision_map.get(signal.action, signal.action)
    print(f"Decision: {plain_decision}")
    print(f"Why: {signal.reason}")
    if signal.entry_zone:
        print(f"Entry zone: {signal.entry_zone[0]:.2f} - {signal.entry_zone[1]:.2f}")
    if signal.stop is not None:
        print(f"Stop: {signal.stop:.2f}")
    if signal.target is not None:
        print(f"Target: {signal.target:.2f}")
    print("")
    print(f"Action: {signal.action}")
    print(f"Direction: {signal.direction}")
    print(f"Confidence: {signal.confidence}")
    print(f"Reason: {signal.reason}")
    if signal.entry_zone:
        print(f"Entry zone: {signal.entry_zone[0]:.2f} - {signal.entry_zone[1]:.2f}")
    if signal.stop is not None:
        print(f"Stop: {signal.stop:.2f}")
    if signal.target is not None:
        print(f"Target: {signal.target:.2f}")
    print("\nDetails:")
    for detail in signal.details:
        print(f"- {detail}")
    if signal.news:
        print("\nRelevant news scan:")
        for item in signal.news:
            tags = ", ".join(item.tags) if item.tags else "general"
            print(f"- [{item.score:+}] {item.title} ({item.source}; {tags})")
    else:
        print("\nRelevant news scan: none")
    print("\nRisk note: decision support only; confirm on chart before placing any order.")


def main() -> None:
    parser = argparse.ArgumentParser(description="HFCL liquidity sweep trading assistant.")
    parser.add_argument("--symbol", default=DEFAULT_SYMBOL, help="Yahoo Finance symbol, default HFCL.NS")
    parser.add_argument("--interval", default="1m", help="Download interval, default 1m")
    parser.add_argument("--period", default="5d", help="Download period, default 5d")
    parser.add_argument("--timeframe", default="3min", help="Analysis timeframe, default 3min")
    parser.add_argument("--no-news", action="store_true", help="Disable Google News RSS headline scan")
    args = parser.parse_args()

    signal = analyze(args.symbol, args.interval, args.period, args.timeframe, include_news=not args.no_news)
    print_signal(signal)


if __name__ == "__main__":
    main()
