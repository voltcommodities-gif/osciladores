"""Testes: anti-look-ahead, sanidade dos indicadores e do backtest."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backtest import backtest_strategy, buy_and_hold  # noqa: E402
from indicators import compute_all, rsi_wilder  # noqa: E402
from signals import STRATEGIES, compute_signals  # noqa: E402


def synthetic(n=800, seed=7) -> pd.DataFrame:
    """Random walk OHLCV determinístico."""
    rng = np.random.default_rng(seed)
    ret = rng.normal(0.0005, 0.02, n)
    close = 100 * np.exp(np.cumsum(ret))
    high = close * (1 + np.abs(rng.normal(0, 0.01, n)))
    low = close * (1 - np.abs(rng.normal(0, 0.01, n)))
    idx = pd.bdate_range("2018-01-01", periods=n)
    return pd.DataFrame({"open": close, "high": high, "low": low,
                         "close": close, "volume": 1_000}, index=idx)


def test_rsi_bounds():
    df = synthetic()
    rsi = rsi_wilder(df["close"], 14).dropna()
    assert rsi.min() >= 0.0 and rsi.max() <= 100.0


def test_stoch_bounds():
    ind = compute_all(synthetic())
    k = ind["stoch_k"].dropna()
    assert k.min() >= 0.0 and k.max() <= 100.0


def test_no_lookahead_signals():
    """Sinal no dia T só pode usar dados até T: truncar a série em T não pode
    mudar o valor do sinal em T (invariância à truncagem)."""
    df = synthetic()
    ind_full = compute_all(df)
    sig_full = compute_signals(ind_full)
    for cut in (300, 450, 600, 799):
        ind_cut = compute_all(df.iloc[: cut + 1])
        sig_cut = compute_signals(ind_cut)
        for key in STRATEGIES:
            assert bool(sig_full[key].iloc[cut]) == bool(sig_cut[key].iloc[cut]), \
                f"{key} muda em T={cut} ao truncar -> look-ahead!"


def test_backtest_trade_consistency():
    ind = compute_all(synthetic())
    sig = compute_signals(ind)
    for key in STRATEGIES:
        bt = backtest_strategy(ind, sig[key], key)
        for t in bt["trades"]:
            assert t["exit_date"] >= t["entry_date"]   # saída nunca antes da entrada
            assert t["days"] >= 1
        m = bt["metrics"]
        assert m["n_trades"] == len(bt["trades"])
        assert 0.0 <= m["win_rate"] <= 100.0


def test_backtest_no_trades_safe():
    """Sem sinais: sem divisão por zero, métricas zeradas."""
    ind = compute_all(synthetic())
    empty = pd.Series(False, index=ind.index)
    bt = backtest_strategy(ind, empty, "rsi_basic")
    assert bt["metrics"]["n_trades"] == 0
    assert bt["metrics"]["avg_return"] == 0.0
    assert bt["metrics"]["total_return"] == 0.0


def test_buy_and_hold():
    ind = compute_all(synthetic())
    bh = buy_and_hold(ind)
    assert "total_return" in bh and "max_drawdown" in bh
    assert bh["max_drawdown"] <= 0.0
