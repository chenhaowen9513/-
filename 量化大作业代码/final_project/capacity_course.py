# -*- coding: utf-8 -*-
"""按课件8(主动组合管理)“参与率与策略容量”公式重算容量：
Amax = min_i q*ADVi/|Δwi|
对照：原报告的 sum 简化法
"""
import sys, io
from pathlib import Path
ROOT = Path(r"C:\Users\35330\Desktop\量化大作业")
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
mv = d["total_mv"].reindex(dates)
size = (-np.log(mv.where(mv > 0))).where(pool)
bp = (1 / d["pb"].where(d["pb"] > 0)).reindex(dates).where(pool)
vol60 = (ret_d.rolling(60).std() * np.sqrt(252)).reindex(dates).where(pool)
dist = (price / price.rolling(252, min_periods=252).max()).reindex(dates).where(pool)
rev20 = (-(price / price.shift(20) - 1)).reindex(dates).where(pool)
S = {"SIZE": size.rank(axis=1, pct=True), "BP": bp.rank(axis=1, pct=True),
     "VOL": 1 - vol60.rank(axis=1, pct=True), "DIST": dist.rank(axis=1, pct=True),
     "REV": rev20.rank(axis=1, pct=True)}
SC = sum(S[k] * w for k, w in {"SIZE": 0.40, "BP": 0.25, "VOL": 0.25, "DIST": 0.05, "REV": 0.05}.items())
top = (SC.rank(axis=1, ascending=False) <= N) & SC.notna()
w_eq = top.astype(float); w_eq = w_eq.div(w_eq.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
nav0 = calc_nav(returns.fillna(0), w_eq, comsn=COMSN)["nav"]
t6 = nav0.pct_change(6, fill_method=None)
sig = pd.Series(np.where(t6 < 0, 0.6, 1.0), index=dates).shift(1).fillna(1.0)
w_final = w_eq.mul(sig, axis=0)
adv20 = d["amount"].rolling(20).mean() * 1000      # 元

rows = []
for i in range(1, len(dates)):
    dt, dt_prev = dates[i], dates[i - 1]
    w = w_final.loc[dt]; wp = w_final.loc[dt_prev]
    codes = w[w > 0].index.union(wp[wp > 0].index)
    if len(codes) == 0: continue
    dw = (w.reindex(codes).fillna(0) - wp.reindex(codes).fillna(0)).abs()
    adv = adv20.loc[dt, codes]
    ok = (dw > 1e-6) & adv.notna() & (adv > 0)
    if ok.sum() == 0: continue
    dw = dw[ok]; adv = adv[ok]
    for q in [0.02, 0.05, 0.10, 0.15, 0.20]:
        amax = (q * adv / dw).min()
        rows.append({"date": dt, "q": q, "Amax_yi": amax / 1e8})
cap = pd.DataFrame(rows)
summ = cap.groupby("q")["Amax_yi"].agg(["median", "min", "max", "mean"])
print("===== 课件8公式：Amax = min_i q*ADVi/|Δwi|（亿元）=====")
print(summ.round(2).to_string())
cap.to_csv(OUT / "capacity_course_method.csv", index=False, encoding="utf-8-sig")

# 原 sum 简化法（对照）
rows2 = []
for dt in dates:
    w = w_final.loc[dt]; w = w[w > 0]
    if len(w) == 0: continue
    adv = adv20.loc[dt, w.index]
    for q in [0.05, 0.10]:
        rows2.append({"date": dt, "q": q, "cap_yi": (q * adv).sum() / 1e8})
cap2 = pd.DataFrame(rows2)
print("\n===== 原 sum 简化法（亿元）=====")
print(cap2.groupby("q")["cap_yi"].agg(["median", "min", "max"]).round(2).to_string())
