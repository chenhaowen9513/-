# -*- coding: utf-8 -*-
"""把回撤压得更低：仓位/择时方案扫描（五因子组合为底仓）"""
import sys, io
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    else:
        import io as _io
        sys.stdout = _io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
except Exception:
    pass
import numpy as np, pandas as pd
from data_io import load_data
from utils.utils import calc_nav

OUT = ROOT / "final_project" / "output"
COMSN, N = 0.0015, 100
F = ["close", "adj_factor", "pb", "pe_ttm", "total_mv", "vol", "amount", "is_st", "turnover_rate"]
d = {f: load_data(f, "2015-01-01", "2025-12-31") for f in F}
close = d["close"]; price = close * d["adj_factor"]
dates = pd.DatetimeIndex(pd.Series(price.index).groupby(price.index.to_period("M")).max())
dates = dates[dates >= "2015-12-31"]
ret_d = price.pct_change(fill_method=None)
returns = price.reindex(dates).pct_change(fill_method=None)
tradable = (close > 0) & (d["vol"] > 0) & (d["amount"] >= 10000) & (d["is_st"] == 0)
pool = tradable.reindex(dates) & (d["total_mv"].reindex(dates) > 0)
first = close.apply(lambda s: s.first_valid_index())
listed = pd.DataFrame({c: (dates - pd.Timestamp(first[c])).days if pd.notna(first[c]) else np.nan
                       for c in close.columns}, index=dates)
pool &= (listed >= 252)
hs = pd.read_csv(ROOT / "data" / "benchmark_hs300.csv", index_col=0, parse_dates=True)["close"]
zz = pd.read_csv(ROOT / "data" / "benchmark_zz500.csv", index_col=0, parse_dates=True)["close"]
hs_m = hs.reindex(price.index).ffill()
mv = d["total_mv"].reindex(dates)

size = (-np.log(mv.where(mv > 0))).where(pool)
bp = (1 / d["pb"].where(d["pb"] > 0)).reindex(dates).where(pool)
vol60 = (ret_d.rolling(60).std() * np.sqrt(252)).reindex(dates).where(pool)
dist_high = (price / price.rolling(252, min_periods=252).max()).reindex(dates).where(pool)
rev20 = (-(price / price.shift(20) - 1)).reindex(dates).where(pool)
S = {"SIZE": size.rank(axis=1, pct=True), "BP": bp.rank(axis=1, pct=True),
     "VOL": 1 - vol60.rank(axis=1, pct=True), "DIST": dist_high.rank(axis=1, pct=True),
     "REV": rev20.rank(axis=1, pct=True)}
W5 = {"SIZE": 0.50, "BP": 0.15, "VOL": 0.15, "DIST": 0.10, "REV": 0.10}
sc = None
for k, wt in W5.items():
    term = S[k] * wt
    sc = term if sc is None else sc + term
top = (sc.rank(axis=1, ascending=False) <= N) & sc.notna()
w_base = top.astype(float)
w_base = w_base.div(w_base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)

nav_base = calc_nav(returns.fillna(0), w_base, comsn=COMSN)["nav"]
port_ret = nav_base.pct_change(fill_method=None)

def s_trend(win, pos):
    t = nav_base.pct_change(win, fill_method=None)
    return pd.Series(np.where(t < 0, pos, 1.0), index=dates).shift(1).fillna(1.0)

def s_index_ma(pos, win=200, index=zz):
    idx = index.reindex(dates).ffill()
    ma = index.reindex(price.index).ffill().rolling(win).mean().reindex(dates)
    return pd.Series(np.where(idx < ma, pos, 1.0), index=dates).shift(1).fillna(1.0)

def s_voltarget(target, minpos=0.4):
    rv = port_ret.rolling(12).std() * np.sqrt(12)
    return (target / rv).clip(minpos, 1.0).shift(1).fillna(1.0)

def s_drawdown(p1=0.10, p2=0.15, pos1=0.8, pos2=0.6):
    peak = nav_base.cummax(); dd = nav_base / peak - 1
    pos = np.where(dd < -p2, pos2, np.where(dd < -p1, pos1, 1.0))
    return pd.Series(pos, index=dates).shift(1).fillna(1.0)

def s_combine(*sigs):
    return pd.concat(sigs, axis=1).min(axis=1)

variants = {
    "满仓(基准)": pd.Series(1.0, index=dates),
    "固定90%": pd.Series(0.9, index=dates),
    "固定80%": pd.Series(0.8, index=dates),
    "固定70%": pd.Series(0.7, index=dates),
    "固定60%": pd.Series(0.6, index=dates),
    "趋势3月→80%": s_trend(3, 0.8),
    "趋势3月→70%": s_trend(3, 0.7),
    "趋势6月→70%": s_trend(6, 0.7),
    "中证500<MA200→70%": s_index_ma(0.7, 200, zz),
    "沪深300<MA200→70%": s_index_ma(0.7, 200, hs),
    "波动率目标18%": s_voltarget(0.18),
    "波动率目标15%": s_voltarget(0.15, 0.35),
    "回撤降仓(V1)": s_drawdown(0.10, 0.15, 0.8, 0.6),
    "趋势+MA+回撤": s_combine(s_trend(3, 0.8), s_index_ma(0.8), s_drawdown()),
    "趋势3月→70%+回撤": s_combine(s_trend(3, 0.7), s_drawdown(0.10, 0.15, 0.8, 0.6)),
}

rows, navs = [], {}
for name, s in variants.items():
    w = w_base.mul(s, axis=0)
    r = calc_nav(returns.fillna(0), w, comsn=COMSN)
    nav, pnl = r["nav"], r["pnl"]; n = len(nav) - 1
    ann = nav.iloc[-1] ** (12 / n) - 1; v = pnl.std(ddof=1) * np.sqrt(12)
    dd = nav / nav.cummax() - 1
    bm = hs.reindex(pnl.index).ffill().pct_change(fill_method=None).reindex(pnl.index).fillna(0)
    ex = pnl - bm; te = ex.std(ddof=1) * np.sqrt(12); ex_ann = (1 + ex).prod() ** (12 / n) - 1
    rows.append({"方案": name, "年化": ann, "波动": v, "夏普": ann / v, "最大回撤": dd.min(),
                 "Calmar": ann / abs(dd.min()), "超额": ex_ann, "IR": ex_ann / te,
                 "平均仓位": s.mean(), "换手": r["turnover"].mean()})
    navs[name] = nav
tab = pd.DataFrame(rows).set_index("方案")
tab.to_csv(OUT / "drawdown_control_sweep.csv", encoding="utf-8-sig")
print("===== 回撤控制方案扫描（五因子底仓，2016-2025，N=100）=====")
print(tab.round(4).to_string())
print("\n按最大回撤排序（看要多大代价才能把回撤压到 -30% 以内）:")
print(tab.sort_values("最大回撤", ascending=False)[["年化", "夏普", "最大回撤", "Calmar", "平均仓位", "换手"]].round(4).to_string())
