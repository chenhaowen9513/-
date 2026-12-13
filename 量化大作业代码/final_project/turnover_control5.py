# -*- coding: utf-8 -*-
"""降低组合换手：分数平滑 / 缓冲区 / 单月限新 / 双月调仓（五因子模型上测试）"""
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

def smooth(sc, a):
    out = sc.copy().astype(float)
    for i in range(1, len(out)):
        prev, cur = out.iloc[i - 1], sc.iloc[i]
        out.iloc[i] = np.where(cur.notna(), a * prev.fillna(0) + (1 - a) * cur.fillna(0), prev)
    return out

def w_from_held(held):
    w = pd.DataFrame(0.0, index=dates, columns=close.columns)
    for dt, names in held.items():
        if len(names) == 0: continue
        w.loc[dt, names] = 1.0 / len(names)
    return w

def select_plain(score):
    held = {}
    for dt in dates:
        s = score.loc[dt].dropna().sort_values(ascending=False)
        held[dt] = list(s.head(N).index)
    return w_from_held(held)

def select_buffer(score, K):
    held, prev = {}, []
    for dt in dates:
        s = score.loc[dt].dropna().sort_values(ascending=False)
        order = list(s.index)
        keep = [c for c in prev if c in order[:K]]
        new = [c for c in order if c not in keep][:max(0, N - len(keep))]
        prev = keep + new
        held[dt] = prev
    return w_from_held(held)

def select_maxnew(score, M):
    held, prev = {}, []
    for dt in dates:
        s = score.loc[dt].dropna().sort_values(ascending=False)
        order = list(s.index)
        topN = order[:N]
        keep = [c for c in prev if c in topN]
        new = [c for c in topN if c not in keep][:max(0, min(M, N - len(keep)))]
        prev = keep + new
        held[dt] = prev
    return w_from_held(held)

def bi_month(w):
    w2 = w.copy()
    for i in range(1, len(dates)):
        if i % 2 == 1:
            w2.loc[dates[i]] = w2.iloc[i - 1].values
    return w2

def overlay(nav, win=6, pos=0.7):
    t = nav.pct_change(win, fill_method=None)
    return pd.Series(np.where(t < 0, pos, 1.0), index=dates).shift(1).fillna(1.0)

variants = {}
variants["五因子 原版"] = select_plain(sc)
for a in [0.3, 0.5]:
    variants[f"分数平滑 a={a}"] = select_plain(smooth(sc, a))
for K in [150, 200]:
    variants[f"缓冲区 持有到{K}"] = select_buffer(sc, K)
for M in [15, 20]:
    variants[f"单月最多换{M}只"] = select_maxnew(sc, M)
variants["双月调仓"] = bi_month(select_plain(sc))
variants["平滑0.5+缓冲150"] = select_buffer(smooth(sc, 0.5), 150)
variants["平滑0.5+单月换10"] = select_maxnew(smooth(sc, 0.5), 10)

def stat(w, name):
    r = calc_nav(returns.fillna(0), w, comsn=COMSN)
    nav, pnl = r["nav"], r["pnl"]; n = len(nav) - 1
    ann = nav.iloc[-1] ** (12 / n) - 1; v = pnl.std(ddof=1) * np.sqrt(12)
    dd = nav / nav.cummax() - 1
    bm = hs.reindex(pnl.index).ffill().pct_change(fill_method=None).reindex(pnl.index).fillna(0)
    ex = pnl - bm; te = ex.std(ddof=1) * np.sqrt(12); ex_ann = (1 + ex).prod() ** (12 / n) - 1
    return {"方案": name, "年化": ann, "波动": v, "夏普": ann / v, "最大回撤": dd.min(),
            "Calmar": ann / abs(dd.min()), "超额": ex_ann, "IR": ex_ann / te,
            "换手": r["turnover"].mean()}, nav, w

rows, navs = [], {}
for name, w in variants.items():
    s, nav, _ = stat(w, name); rows.append(s); navs[name] = nav
    # 叠加 6 月趋势降仓 70%
    w2 = w.mul(overlay(nav), axis=0)
    s2, nav2, _ = stat(w2, name + "+趋势70%")
    rows.append(s2); navs[name + "+趋势70%"] = nav2
tab = pd.DataFrame(rows).set_index("方案")
tab.to_csv(OUT / "turnover_control5.csv", encoding="utf-8-sig")
print("===== 换手控制（五因子模型，2016-2025）=====")
print(tab.round(4).to_string())
print("\n按换手排序（低换手优先）:")
print(tab.sort_values("换手")[["年化", "夏普", "最大回撤", "Calmar", "换手"]].round(4).head(12).to_string())
