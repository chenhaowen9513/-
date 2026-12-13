# -*- coding: utf-8 -*-
"""目标：最大回撤 < 30%。在 平滑a=0.3 五因子底仓上，扫趋势仓位/回撤降仓/均线过滤"""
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
    sc = (S[k] * wt) if sc is None else sc + S[k] * wt

def smooth(sc, a=0.3):
    out = sc.copy().astype(float)
    for i in range(1, len(out)):
        prev, cur = out.iloc[i - 1], sc.iloc[i]
        out.iloc[i] = np.where(cur.notna(), a * prev.fillna(0) + (1 - a) * cur.fillna(0), prev)
    return out

sc_sm = smooth(sc, 0.3)
top = (sc_sm.rank(axis=1, ascending=False) <= N) & sc_sm.notna()
w_base = top.astype(float)
w_base = w_base.div(w_base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
nav_base = calc_nav(returns.fillna(0), w_base, comsn=COMSN)["nav"]

def s_trend(win, pos):
    t = nav_base.pct_change(win, fill_method=None)
    return pd.Series(np.where(t < 0, pos, 1.0), index=dates).shift(1).fillna(1.0)

def s_ma(pos, win, index):
    idx = index.reindex(dates).ffill()
    ma = index.reindex(price.index).ffill().rolling(win).mean().reindex(dates)
    return pd.Series(np.where(idx < ma, pos, 1.0), index=dates).shift(1).fillna(1.0)

def s_dd(levels):
    peak = nav_base.cummax(); dd = nav_base / peak - 1
    pos = np.ones(len(dates))
    for th, p_ in levels:
        pos = np.where(dd < th, p_, pos)
    return pd.Series(pos, index=dates).shift(1).fillna(1.0)

def combo(*s):
    return pd.concat(s, axis=1).min(axis=1)

variants = {
    "平滑0.3 原版": pd.Series(1.0, index=dates),
    "趋势6→70": s_trend(6, 0.7),
    "趋势6→65": s_trend(6, 0.65),
    "趋势6→60": s_trend(6, 0.6),
    "趋势6→55": s_trend(6, 0.55),
    "趋势6→70+回撤": combo(s_trend(6, 0.7), s_dd([(-0.10, 0.6), (-0.15, 0.4)])),
    "趋势6→60+回撤": combo(s_trend(6, 0.6), s_dd([(-0.10, 0.5), (-0.15, 0.35)])),
    "趋势6→65+MA200→65": combo(s_trend(6, 0.65), s_ma(0.65, 200, zz)),
    "趋势6→55+回撤": combo(s_trend(6, 0.55), s_dd([(-0.08, 0.5)])),
}
rows = []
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
tab = pd.DataFrame(rows).set_index("方案")
tab.to_csv(OUT / "dd_below30.csv", encoding="utf-8-sig")
print("===== 目标 MDD < 30%（平滑0.3 五因子底仓）=====")
print(tab.round(4).to_string())
print("\n达标方案（MDD > -30%）:")
ok = tab[tab["最大回撤"] > -0.30]
print(ok[["年化", "夏普", "最大回撤", "Calmar", "平均仓位", "换手"]].round(4).to_string() if len(ok) else "无")
