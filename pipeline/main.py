"""Pipeline completo: baixa dados, calcula indicadores/sinais, roda backtests
e exporta os JSONs do site em docs/data/."""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from backtest import backtest_strategy, buy_and_hold
from data import load_ohlcv, read_tickers
from indicators import compute_all
from signals import STRATEGIES, STRATEGY_LABELS, compute_signals

HERE = Path(__file__).resolve().parent.parent
DATA_DIR = HERE / "docs" / "data"

log = logging.getLogger("pipeline")


def _round_series(s: pd.Series, nd: int = 2) -> list:
    """Série -> lista JSON (None em vez de NaN, arredondada)."""
    return [None if pd.isna(v) else round(float(v), nd) for v in s.to_numpy()]


def process_ticker(ticker: str, start: str, end: str,
                   use_cache: bool) -> dict | None:
    df = load_ohlcv(ticker, start, end, use_cache=use_cache)
    if df is None or len(df) < 210:  # precisa aquecer SMA200
        log.warning("Pulando %s (dados insuficientes).", ticker)
        return None

    ind = compute_all(df)
    sig = compute_signals(ind)
    dates = [d.strftime("%Y-%m-%d") for d in ind.index]

    strategies: dict[str, dict] = {}
    for key in STRATEGIES:
        bt = backtest_strategy(ind, sig[key], key)
        strategies[key] = dict(
            label=STRATEGY_LABELS[key],
            metrics=bt["metrics"],
            trades=bt["trades"],
            active_today=bool(sig[key].iloc[-1]),
        )

    payload = dict(
        ticker=ticker,
        name=ticker.replace(".SA", ""),
        start=dates[0],
        end=dates[-1],
        last_date=dates[-1],
        last_price=round(float(ind["close"].iloc[-1]), 2),
        series=dict(
            dates=dates,
            price=_round_series(ind["close"], 2),
            sma200=_round_series(ind["sma200"], 2),
            rsi=_round_series(ind["rsi"], 2),
            stoch_k=_round_series(ind["stoch_k"], 2),
            stoch_d=_round_series(ind["stoch_d"], 2),
            macd=_round_series(ind["macd"], 4),
            macd_signal=_round_series(ind["macd_signal"], 4),
            macd_hist=_round_series(ind["macd_hist"], 4),
        ),
        strategies=strategies,
        buy_hold=buy_and_hold(ind),
    )
    return payload


def main(argv=None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    end_default = datetime.today().strftime("%Y-%m-%d")
    start_default = (datetime.today() - timedelta(days=365 * 10 + 5)).strftime("%Y-%m-%d")

    p = argparse.ArgumentParser(description="Pipeline de osciladores.")
    p.add_argument("--tickers", default=str(HERE / "tickers.txt"))
    p.add_argument("--start", default=start_default)
    p.add_argument("--end", default=end_default)
    p.add_argument("--no-cache", action="store_true")
    args = p.parse_args(argv)

    tickers = read_tickers(args.tickers)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log.info("Tickers: %s", ", ".join(tickers))
    log.info("Período: %s a %s", args.start, args.end)

    index_rows = []
    for ticker in tickers:
        log.info("Processando %s ...", ticker)
        payload = process_ticker(ticker, args.start, args.end,
                                 use_cache=not args.no_cache)
        if payload is None:
            continue

        (DATA_DIR / f"{ticker}.json").write_text(json.dumps(payload))

        index_rows.append(dict(
            ticker=ticker,
            name=payload["name"],
            last_date=payload["last_date"],
            last_price=payload["last_price"],
            buy_hold_return=payload["buy_hold"]["total_return"],
            active={k: payload["strategies"][k]["active_today"] for k in STRATEGIES},
            returns={k: payload["strategies"][k]["metrics"]["total_return"]
                     for k in STRATEGIES},
            n_trades={k: payload["strategies"][k]["metrics"]["n_trades"]
                      for k in STRATEGIES},
        ))

    index = dict(
        generated=datetime.today().strftime("%Y-%m-%d %H:%M"),
        start=args.start,
        end=args.end,
        strategies=[dict(key=k, label=STRATEGY_LABELS[k]) for k in STRATEGIES],
        tickers=index_rows,
    )
    (DATA_DIR / "index.json").write_text(json.dumps(index))
    log.info("Pronto. %d tickers exportados para %s", len(index_rows), DATA_DIR)


if __name__ == "__main__":
    main()
