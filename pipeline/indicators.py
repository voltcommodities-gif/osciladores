"""Osciladores em pandas puro (sem TA-Lib), para portabilidade."""
from __future__ import annotations

import numpy as np
import pandas as pd


def rsi_wilder(close: pd.Series, period: int = 14) -> pd.Series:
    """RSI de Wilder com suavização exponencial (alpha = 1/period).

    Wilder usa média exponencial dos ganhos/perdas. Quando a perda média é 0,
    o RSI satura em 100 (nunca há divisão por zero exposta).
    """
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    # perda média 0 e ganho > 0 -> RSI 100; ambos 0 -> 50 (mercado parado)
    rsi = rsi.where(avg_loss != 0.0, 100.0)
    rsi = rsi.where((avg_loss != 0.0) | (avg_gain != 0.0), 50.0)
    return rsi


def stochastic_slow(high: pd.Series, low: pd.Series, close: pd.Series,
                    k_period: int = 14, k_smooth: int = 3,
                    d_period: int = 3) -> tuple[pd.Series, pd.Series]:
    """Estocástico LENTO.

    %K rápido = 100 * (close - min(low,14)) / (max(high,14) - min(low,14))
    %K lento  = média móvel simples de k_smooth (3) do %K rápido
    %D        = média móvel simples de d_period (3) do %K lento
    """
    lowest = low.rolling(k_period).min()
    highest = high.rolling(k_period).max()
    rng = (highest - lowest).replace(0.0, np.nan)  # evita divisão por zero
    fast_k = 100.0 * (close - lowest) / rng
    fast_k = fast_k.fillna(50.0)  # faixa nula (preço constante) -> neutro
    slow_k = fast_k.rolling(k_smooth).mean()
    slow_d = slow_k.rolling(d_period).mean()
    return slow_k, slow_d


def macd(close: pd.Series, fast: int = 12, slow: int = 26,
         signal: int = 9) -> tuple[pd.Series, pd.Series, pd.Series]:
    """MACD (12, 26, 9): linha MACD, linha de sinal e histograma."""
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def sma(close: pd.Series, period: int = 200) -> pd.Series:
    """Média móvel simples (filtro de tendência)."""
    return close.rolling(period).mean()


def compute_all(df: pd.DataFrame) -> pd.DataFrame:
    """Anexa todos os indicadores ao DataFrame OHLCV e retorna a cópia."""
    out = df.copy()
    out["rsi"] = rsi_wilder(out["close"], 14)
    out["stoch_k"], out["stoch_d"] = stochastic_slow(
        out["high"], out["low"], out["close"], 14, 3, 3)
    out["macd"], out["macd_signal"], out["macd_hist"] = macd(out["close"], 12, 26, 9)
    out["sma200"] = sma(out["close"], 200)
    return out
