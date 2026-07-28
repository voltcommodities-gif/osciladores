"""Detecção dos 6 sinais de COMPRA a partir dos indicadores.

Todo sinal é calculável no FECHAMENTO do dia (usa só dados até o dia t),
portanto não há look-ahead: o cruzamento em t compara t-1 com t.
"""
from __future__ import annotations

import pandas as pd

# chaves canônicas das 6 estratégias
STRATEGIES = [
    "rsi_basic",    # 1. RSI cruzou para cima de 30
    "rsi_trend",    # 2. idem + preço > SMA200
    "stoch_basic",  # 3. %K cruzou acima de %D, ambos < 20
    "stoch_trend",  # 4. idem + preço > SMA200
    "macd_signal",  # 5. MACD cruzou acima da linha de sinal
    "macd_zero",    # 6. MACD cruzou acima da linha zero
]

STRATEGY_LABELS = {
    "rsi_basic":   "RSI cruza 30",
    "rsi_trend":   "RSI cruza 30 + tendência",
    "stoch_basic": "Estocástico <20",
    "stoch_trend": "Estocástico <20 + tendência",
    "macd_signal": "MACD × sinal",
    "macd_zero":   "MACD × zero",
}


def _cross_up(series: pd.Series, level: float) -> pd.Series:
    """True no dia em que a série cruza de baixo para cima de `level`."""
    prev = series.shift(1)
    return (prev < level) & (series >= level)


def _cross_up_series(a: pd.Series, b: pd.Series) -> pd.Series:
    """True no dia em que a série `a` cruza acima da série `b`."""
    prev_a, prev_b = a.shift(1), b.shift(1)
    return (prev_a <= prev_b) & (a > b)


def compute_signals(df: pd.DataFrame) -> dict[str, pd.Series]:
    """Retorna, por estratégia, uma série booleana de sinais de compra."""
    close = df["close"]
    above_trend = close > df["sma200"]

    rsi_cross = _cross_up(df["rsi"], 30.0)

    kd_cross = _cross_up_series(df["stoch_k"], df["stoch_d"])
    both_oversold = (df["stoch_k"] < 20.0) & (df["stoch_d"] < 20.0)
    stoch_cross = kd_cross & both_oversold

    macd_sig_cross = _cross_up_series(df["macd"], df["macd_signal"])
    macd_zero_cross = _cross_up(df["macd"], 0.0)

    sig = {
        "rsi_basic":   rsi_cross,
        "rsi_trend":   rsi_cross & above_trend,
        "stoch_basic": stoch_cross,
        "stoch_trend": stoch_cross & above_trend,
        "macd_signal": macd_sig_cross,
        "macd_zero":   macd_zero_cross,
    }
    # NaN nos indicadores (aquecimento) -> sem sinal
    return {k: v.fillna(False).astype(bool) for k, v in sig.items()}
