"""Pipeline completo: baixa dados, calcula indicadores/sinais, roda backtests e
gera o painel único autocontido em docs/index.html (dados embutidos)."""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from backtest import backtest_strategy, buy_and_hold
from data import load_ohlcv, read_tickers
from indicators import compute_all
from signals import STRATEGY_LABELS, compute_signals

HERE = Path(__file__).resolve().parent.parent
DOCS = HERE / "docs"
TEMPLATE = HERE / "templates" / "painel.template.html"

log = logging.getLogger("pipeline")

# osciladores -> (rótulo, séries exportadas, variantes)
OSCILLATORS = [
    dict(key="rsi", label="RSI",
         series={"rsi": "rsi"},
         variants=["rsi_basic", "rsi_trend"]),
    dict(key="stoch", label="Estocástico",
         series={"k": "stoch_k", "d": "stoch_d"},
         variants=["stoch_basic", "stoch_trend"]),
    dict(key="macd", label="MACD",
         series={"macd": "macd", "signal": "macd_signal", "hist": "macd_hist"},
         variants=["macd_signal", "macd_zero"]),
]


def _rs(s: pd.Series, nd: int = 2) -> list:
    return [None if pd.isna(v) else round(float(v), nd) for v in s.to_numpy()]


def process_ticker(ticker: str, start: str, end: str, use_cache: bool):
    df = load_ohlcv(ticker, start, end, use_cache=use_cache)
    if df is None or len(df) < 210:
        log.warning("Pulando %s (dados insuficientes).", ticker)
        return None, None

    ind = compute_all(df)
    sig = compute_signals(ind)
    dates = [d.strftime("%Y-%m-%d") for d in ind.index]
    bh = buy_and_hold(ind)

    osc_out: dict[str, dict] = {}
    active: dict[str, bool] = {}
    for o in OSCILLATORS:
        series = {k: _rs(ind[col], 4 if o["key"] == "macd" else 2)
                  for k, col in o["series"].items()}
        variants = {}
        for vk in o["variants"]:
            bt = backtest_strategy(ind, sig[vk], vk)
            active[vk] = bool(sig[vk].iloc[-1])
            variants[vk] = dict(
                label=STRATEGY_LABELS[vk],
                m=bt["metrics"],
                trades=bt["trades"],
                buys=bt["buys"], sells=bt["sells"], inpos=bt["inpos"],
                active_today=active[vk],
            )
        osc_out[o["key"]] = dict(series=series, variants=variants)

    panel = dict(
        dates=dates,
        price=_rs(ind["close"], 2),
        sma200=_rs(ind["sma200"], 2),
        osc=osc_out,
        buy_hold=bh,
    )
    screen = dict(
        ticker=ticker, name=ticker.replace(".SA", ""),
        last_price=round(float(ind["close"].iloc[-1]), 2),
        last_date=dates[-1],
        buy_hold_return=bh["total_return"],
        active=active,
        returns={vk: osc_out[o["key"]]["variants"][vk]["m"]["total_return"]
                 for o in OSCILLATORS for vk in o["variants"]},
    )
    return panel, screen


def build_site(payload: dict) -> None:
    tpl = TEMPLATE.read_text()
    data = json.dumps(payload).replace("</", "<\\/")  # seguro dentro de <script>
    html = tpl.replace("__DATA__", data)
    (DOCS / "index.html").write_text(html)
    kb = len(html.encode()) / 1024
    log.info("Painel escrito em docs/index.html (%.0f KB)", kb)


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
    log.info("Tickers: %s", ", ".join(tickers))
    log.info("Período: %s a %s", args.start, args.end)

    data, screen_rows = {}, []
    order = []
    for ticker in tickers:
        log.info("Processando %s ...", ticker)
        panel, screen = process_ticker(ticker, args.start, args.end,
                                       use_cache=not args.no_cache)
        if panel is None:
            continue
        data[ticker] = panel
        screen_rows.append(screen)
        order.append(ticker)

    payload = dict(
        meta=dict(
            start=args.start, end=args.end,
            generated=datetime.today().strftime("%Y-%m-%d %H:%M"),
            oscillators=[dict(key=o["key"], label=o["label"],
                              variants=o["variants"]) for o in OSCILLATORS],
            labels=STRATEGY_LABELS,
        ),
        tickers=order,
        data=data,
        screen=screen_rows,
    )
    build_site(payload)
    log.info("Pronto. %d tickers no painel.", len(order))


if __name__ == "__main__":
    main()
