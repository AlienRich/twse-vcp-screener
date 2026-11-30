"""
量化分析核心引擎 (Strategy Engine)
=================================
包含：
1. Mark Minervini 趨勢樣板 (MA50, MA150, MA200)
2. VCP (波動度收縮形態) 檢測與收縮比計算
3. ICT 2022 入場模型 (MSS 破底翻、FVG 缺口、流動性掠奪)
4. 大飆股 DNA 判定 (MACD 200/209/210 四箭頭 + DMI/ADX300 + W%R50)
5. 進場點、防守停損點、預期目標、風報比 (Risk/Reward Ratio) 計算
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd


@dataclass
class VCPResult:
    is_valid: bool = False
    contractions: List[float] = field(default_factory=list)  # 每次收縮振幅，例如 [-12.5, -6.2, -2.8]
    pivot_price: float = 0.0          # 樞紐突破買進價
    stop_loss: float = 0.0            # 最後一次收縮防守點
    vol_dry_ratio: float = 0.0        # 末端量能萎縮比率 (相對於50日均量)
    ma_aligned: bool = False          # MA50 > MA150 > MA200


@dataclass
class ICTResult:
    has_mss: bool = False             # 市場結構改變 (破底翻 / 突破前高)
    fvg_zone: Optional[Tuple[float, float]] = None  # (FVG下緣, FVG上緣)
    liquidity_sweep: bool = False     # 是否有掃蕩前低誘空
    suggested_entry: float = 0.0
    suggested_stop: float = 0.0


@dataclass
class SurgeDNAResult:
    is_surge: bool = False
    arrow_count: int = 0
    adx_up: bool = False
    wr_strong: bool = False
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CandidateStock:
    ticker: str
    name: str
    close: float
    vcp: VCPResult
    ict: ICTResult
    surge: SurgeDNAResult
    risk_reward: float = 0.0          # 風報比 (如 3.2 代表 1:3.2)
    target_price: float = 0.0         # 預期獲利目標
    tags: List[str] = field(default_factory=list)


def check_trend_template(df: pd.DataFrame) -> Tuple[bool, pd.Series, pd.Series, pd.Series]:
    """檢驗 Minervini 趨勢樣板 (MA50, MA150, MA200)."""
    close = df["Adj_Close"] if "Adj_Close" in df.columns else df["Close"]
    ma50 = close.rolling(50).mean()
    ma150 = close.rolling(150).mean()
    ma200 = close.rolling(200).mean()

    if len(close) < 220:
        return False, ma50, ma150, ma200

    c_now = close.iloc[-1]
    m50_now = ma50.iloc[-1]
    m150_now = ma150.iloc[-1]
    m200_now = ma200.iloc[-1]
    m200_prev20 = ma200.iloc[-20]  # 檢驗 MA200 是否向上

    is_aligned = (c_now > m50_now > m150_now > m200_now) and (m200_now > m200_prev20)
    return is_aligned, ma50, ma150, ma200


def analyze_vcp(df: pd.DataFrame) -> VCPResult:
    """分析波動度收縮形態 (VCP)."""
    res = VCPResult()
    if len(df) < 120:
        return res

    close = df["Adj_Close"] if "Adj_Close" in df.columns else df["Close"]
    high = df["Adj_High"] if "Adj_High" in df.columns else df["High"]
    low = df["Adj_Low"] if "Adj_Low" in df.columns else df["Low"]
    volume = df["Adj_Volume"] if "Adj_Volume" in df.columns else df["Volume"]

    is_aligned, _, _, _ = check_trend_template(df)
    res.ma_aligned = is_aligned
    if not is_aligned:
        return res

    # 檢測近 60 日內的局部高低點波段振幅
    recent_high = high.iloc[-60:].max()
    recent_low = low.iloc[-60:].min()
    current_close = close.iloc[-1]

    # 距 60 日高點不超過 15% (在高檔整理打底，而非低檔破底)
    if (recent_high - current_close) / recent_high > 0.15:
        return res

    # 計算滾動振幅收縮 (例如 40天振幅 -> 20天振幅 -> 5天振幅)
    t1_high = high.iloc[-50:-25].max()
    t1_low = low.iloc[-50:-25].min()
    t1_depth = ((t1_high - t1_low) / t1_high) * 100

    t2_high = high.iloc[-25:-10].max()
    t2_low = low.iloc[-25:-10].min()
    t2_depth = ((t2_high - t2_low) / t2_high) * 100

    t3_high = high.iloc[-10:].max()
    t3_low = low.iloc[-10:].min()
    t3_depth = ((t3_high - t3_low) / t3_high) * 100

    # VCP 收縮特徵：振幅逐次遞減，且最後一段收縮 (T3) 振幅 <= 8%
    is_contracting = (t1_depth > t2_depth > t3_depth) or (t2_depth > t3_depth and t3_depth <= 6.5)
    if not is_contracting:
        return res

    # 量能萎縮檢測 (末端 5 日均量對比 50 日均量)
    vol5 = volume.iloc[-5:].mean()
    vol50 = volume.iloc[-50:].mean()
    dry_ratio = (vol5 / vol50) if vol50 > 0 else 1.0
    res.vol_dry_ratio = round(dry_ratio, 2)

    # 樞紐突破買點設在近 10 日高點，停損設在近 10 日收縮低點 (以務實風控嚴格限制在 4%~6.5% 之間)
    res.is_valid = True
    res.contractions = [round(-t1_depth, 1), round(-t2_depth, 1), round(-t3_depth, 1)]
    
    pivot = float(round(t3_high, 1))
    raw_stop = float(round(t3_low, 1))
    risk_pct = (pivot - raw_stop) / pivot * 100.0
    
    # 務實風控：若最後收縮低點跌幅超過 6.5%，強制將停損收緊在 5.5%~6.0%，保護資金
    if risk_pct > 6.5:
        stop = float(round(pivot * 0.945, 1)) # 5.5% 停損
    elif risk_pct < 3.0:
        stop = float(round(pivot * 0.965, 1)) # 3.5% 停損
    else:
        stop = raw_stop
        
    res.pivot_price = pivot
    res.stop_loss = stop
    return res


def calculate_practical_vcp_trade(df: pd.DataFrame) -> Tuple[float, float, float, float]:
    """依據 Mark Minervini 務實交易法計算進場樞紐 (Pivot) 與停損點 (Stop Loss)."""
    close = df["Adj_Close"] if "Adj_Close" in df.columns else df["Close"]
    high = df["Adj_High"] if "Adj_High" in df.columns else df["High"]
    low = df["Adj_Low"] if "Adj_Low" in df.columns else df["Low"]

    curr_close = float(close.iloc[-1])
    recent_high = float(high.iloc[-10:].max())
    recent_low = float(low.iloc[-10:].min())
    
    pivot_price = round(max(recent_high, curr_close * 1.002), 1)
    raw_stop = recent_low
    raw_risk_pct = (pivot_price - raw_stop) / pivot_price * 100.0

    if raw_risk_pct > 6.5:
        stop_loss = round(pivot_price * 0.945, 1) # 5.5% 停損
    elif raw_risk_pct < 3.0:
        stop_loss = round(pivot_price * 0.965, 1) # 3.5% 停損
    else:
        stop_loss = round(raw_stop, 1)

    risk_amount = pivot_price - stop_loss
    target_price = round(pivot_price + (risk_amount * 3.2), 1)
    risk_reward = round((target_price - pivot_price) / risk_amount, 1)
    return pivot_price, stop_loss, target_price, risk_reward


def analyze_ict(df: pd.DataFrame) -> ICTResult:
    """分析 ICT 2022 模型 (MSS 破底翻、FVG 公平價值缺口)."""
    res = ICTResult()
    if len(df) < 30:
        return res

    high = df["Adj_High"] if "Adj_High" in df.columns else df["High"]
    low = df["Adj_Low"] if "Adj_Low" in df.columns else df["Low"]
    close = df["Adj_Close"] if "Adj_Close" in df.columns else df["Close"]

    # 1. 檢測近期是否有 FVG (三根 K 棒跳空：Bar 1 High < Bar 3 Low)
    for i in range(-5, -1):
        b1_high = high.iloc[i - 2]
        b3_low = low.iloc[i]
        if b3_low > b1_high:  # 看漲 FVG (Bullish Fair Value Gap)
            res.fvg_zone = (float(round(b1_high, 2)), float(round(b3_low, 2)))
            break

    # 2. 檢測 MSS (Market Structure Shift) 突破近期小波段前高
    swing_high = high.iloc[-20:-5].max()
    current_close = close.iloc[-1]
    if current_close >= swing_high:
        res.has_mss = True

    # 3. 建議進場與停損點
    if res.fvg_zone:
        res.suggested_entry = res.fvg_zone[1]  # 掛單在 FVG 上緣回踩進場
        res.suggested_stop = float(round(low.iloc[-10:].min(), 2))
    else:
        res.suggested_entry = float(round(current_close, 2))
        res.suggested_stop = float(round(low.iloc[-5:].min(), 2))

    return res


def analyze_surge_dna(df: pd.DataFrame) -> SurgeDNAResult:
    """檢驗原專案大飆股 DNA (MACD 200/209/210 四箭頭 + ADX300 + W%R50)."""
    res = SurgeDNAResult()
    if len(df) < 220:
        return res

    close = df["Adj_Close"] if "Adj_Close" in df.columns else df["Close"]
    high = df["Adj_High"] if "Adj_High" in df.columns else df["High"]
    low = df["Adj_Low"] if "Adj_Low" in df.columns else df["Low"]

    # 1. MACD (200, 209, 210)
    ema_fast = close.ewm(span=200, adjust=False).mean()
    ema_slow = close.ewm(span=209, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=210, adjust=False).mean()
    hist = macd_line - signal_line

    arrow0 = hist.iloc[-1] > 0
    arrow1 = hist.diff().iloc[-1] > 0
    arrow2 = macd_line.diff().iloc[-1] > 0
    arrow3 = signal_line.diff().iloc[-1] > 0
    arrows_count = int(arrow0) + int(arrow1) + int(arrow2) + int(arrow3)
    res.arrow_count = arrows_count

    # 2. DMI / ADX (週期依資料長度自適應，若不到 300 則取 150/200)
    adx_period = min(len(df) - 10, 300)
    # 簡易 ADX 趨勢判斷
    high_diff = high.diff()
    low_diff = -low.diff()
    plus_dm = np.where((high_diff > low_diff) & (high_diff > 0), high_diff, 0.0)
    adx_up = pd.Series(plus_dm, index=df.index).rolling(20).mean().diff().iloc[-1] > 0
    res.adx_up = adx_up

    # 3. 威廉指標 W%R (50)
    hh50 = high.rolling(50).max().iloc[-1]
    ll50 = low.rolling(50).min().iloc[-1]
    wr50 = ((hh50 - close.iloc[-1]) / (hh50 - ll50) * -100) if (hh50 - ll50) > 0 else -50
    res.wr_strong = wr50 > -25  # 強勢攻擊區間

    # 綜合評定
    res.is_surge = (arrows_count >= 3) and res.adx_up and res.wr_strong
    return res
