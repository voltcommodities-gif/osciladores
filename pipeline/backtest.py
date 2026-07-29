"""Backtest simples por estratégia, sem sobreposição de trades.

Regras:
- Entrada: no FECHAMENTO do dia do sinal (preço conhecido no fechamento).
- Retorno diário só acumula ENQUANTO posicionado (mark-to-market), do dia
  seguinte à entrada até o dia da saída. Isso evita look-ahead.
- Saída (o que vier primeiro):
    * RSI  (estrat. 1-2): RSI > 70
    * Estoc (estrat. 3-4): %K > 80
    * MACD (estrat. 5-6): MACD cruza abaixo da linha de sinal
    * Stop-loss de 8% (avaliado no fechamento)
    * Fim dos dados
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STOP_LOSS = 0.08  # 8%


def _exit_condition(df: pd.DataFrame, strat: str) -> pd.Series:
    """Série booleana: True nos dias em que a condição de saída (do indicador)
    está satisfeita para a estratégia."""
    if strat in ("rsi_basic", "rsi_trend"):
        return df["rsi"] > 70.0
    if strat in ("stoch_basic", "stoch_trend"):
        return df["stoch_k"] > 80.0
    if strat in ("macd_signal", "macd_zero"):
        # MACD cruza abaixo do sinal: macd < sinal (estado, checado dia a dia)
        return df["macd"] < df["macd_signal"]
    raise ValueError(f"estratégia desconhecida: {strat}")


def _max_drawdown(equity: np.ndarray) -> float:
    """Max drawdown (fração negativa) de uma curva de equity."""
    if len(equity) == 0:
        return 0.0
    peak = np.maximum.accumulate(equity)
    dd = equity / peak - 1.0
    return float(dd.min())


def _sharpe_vol(daily: np.ndarray, rf: float = 0.0) -> tuple[float, float]:
    """Índice Sharpe anualizado (rf=0) e volatilidade anual a partir da série
    de retornos diários. Retorna (sharpe, vol_anual em fração)."""
    d = np.asarray(daily, dtype=float)
    if d.size < 2:
        return 0.0, 0.0
    std = float(np.std(d, ddof=1))
    if not np.isfinite(std) or std < 1e-12:
        return 0.0, 0.0
    excess = float(np.mean(d)) - rf / 252.0
    sharpe = excess / std * np.sqrt(252.0)
    ann_vol = std * np.sqrt(252.0)
    return float(sharpe), float(ann_vol)


def backtest_strategy(df: pd.DataFrame, signals: pd.Series,
                      strat: str) -> dict:
    """Roda o backtest de uma estratégia. Retorna trades + métricas."""
    close = df["close"].to_numpy(dtype=float)
    dates = df.index
    exit_cond = _exit_condition(df, strat).to_numpy()
    sig = signals.to_numpy()
    n = len(close)

    trades: list[dict] = []
    in_pos = np.zeros(n, dtype=bool)  # dias marcados a mercado (p/ equity)
    buy_idx: list[int] = []           # índices de entrada (marcadores no gráfico)
    sell_idx: list[int] = []          # índices de saída

    i = 0
    while i < n:
        if not sig[i]:
            i += 1
            continue
        entry_price = close[i]
        stop_price = entry_price * (1.0 - STOP_LOSS)
        exit_idx, exit_reason = None, None
        j = i + 1
        while j < n:
            if close[j] <= stop_price:
                exit_idx, exit_reason = j, "stop 8%"
                break
            if exit_cond[j]:
                exit_idx, exit_reason = j, "indicador"
                break
            j += 1
        if exit_idx is None:  # não saiu: fecha no último dia
            exit_idx, exit_reason = n - 1, "fim"

        ret = close[exit_idx] / entry_price - 1.0
        in_pos[i + 1:exit_idx + 1] = True  # dias a mercado (retorno diário)
        buy_idx.append(int(i))
        sell_idx.append(int(exit_idx))
        trades.append(dict(
            entry_date=dates[i].strftime("%Y-%m-%d"),
            entry_price=round(entry_price, 2),
            exit_date=dates[exit_idx].strftime("%Y-%m-%d"),
            exit_price=round(close[exit_idx], 2),
            return_pct=round(ret * 100.0, 2),
            days=int(exit_idx - i),
            reason=exit_reason,
        ))
        i = exit_idx + 1  # sem sobreposição

    # equity diário mark-to-market
    daily_ret = np.zeros(n)
    px_ret = np.diff(close) / close[:-1]
    daily_ret[1:] = np.where(in_pos[1:], px_ret, 0.0)
    equity = np.cumprod(1.0 + daily_ret)

    rets = np.array([t["return_pct"] / 100.0 for t in trades])
    n_trades = len(trades)
    if n_trades > 0:
        win_rate = float((rets > 0).mean())
        avg_return = float(rets.mean())
    else:  # sem trades: evita divisão por zero
        win_rate = 0.0
        avg_return = 0.0

    sharpe, ann_vol = _sharpe_vol(daily_ret)
    metrics = dict(
        n_trades=n_trades,
        win_rate=round(win_rate * 100.0, 1),
        avg_return=round(avg_return * 100.0, 2),
        total_return=round((float(equity[-1]) - 1.0) * 100.0, 2),
        max_drawdown=round(_max_drawdown(equity) * 100.0, 2),
        sharpe=round(sharpe, 3),
        ann_vol=round(ann_vol * 100.0, 2),
    )
    inpos_str = "".join("1" if x else "0" for x in in_pos)
    return dict(trades=trades, metrics=metrics,
                buys=buy_idx, sells=sell_idx, inpos=inpos_str)


def buy_and_hold(df: pd.DataFrame) -> dict:
    """Métricas do buy & hold no mesmo período."""
    close = df["close"].to_numpy(dtype=float)
    if len(close) < 2:
        return dict(total_return=0.0, max_drawdown=0.0, sharpe=0.0, ann_vol=0.0)
    total = close[-1] / close[0] - 1.0
    daily = np.diff(close) / close[:-1]
    sharpe, ann_vol = _sharpe_vol(daily)
    return dict(
        total_return=round(total * 100.0, 2),
        max_drawdown=round(_max_drawdown(close) * 100.0, 2),
        sharpe=round(sharpe, 3),
        ann_vol=round(ann_vol * 100.0, 2),
    )
