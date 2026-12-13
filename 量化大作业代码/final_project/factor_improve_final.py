# -*- coding: utf-8 -*-
"""因子改良 + 平滑 + 趋势降仓 组合测试"""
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
mv = d["total_mv"].reindex(dates)

size = (-np.log(mv.where(mv > 0))).where(pool)
bp = (1 / d["pb"].where(d["pb"] > 0)).reindex(dates).where(pool)
vol60 = (ret_d.rolling(60).std() * np.sqrt(252)).reindex(dates).where(pool)
dist = (price / price.rolling(252, min_periods=252).max()).reindex(dates).where(pool)
rev20 = (-(price / price.shift(20) - 1)).reindex(dates).where(pool)
S = {"SIZE": size.rank(axis=1, pct=True), "BP": bp.rank(axis=1, pct=True),
     "VOL": 1 - vol60.rank(axis=1, pct=True), "DIST": dist.rank(axis=1, pct=True),
     "REV": rev20.rank(axis=1, pct=True)}

def smooth(sc, a):
    out = sc.copy().astype(float)
    for i in range(1, len(out)):
        prev, cur = out.iloc[i - 1], sc.iloc[i]
        out.iloc[i] = np.where(cur.notna(), a * prev.fillna(0) + (1 - a) * cur.fillna(0), prev)
    return out

def build(w, a=0.0):
    sc = None
    for k, wt in w.items():
        sc = (S[k] * wt) if sc is None else sc + S[k] * wt
    if a > 0:
        sc = smooth(sc, a)
    top = (sc.rank(axis=1, ascending=False) <= N) & sc.notna()
    ww = top.astype(float)
    return ww.div(ww.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)

def overlay(nav, win=6, pos=0.6):
    t = nav.pct_change(win, fill_method=None)
    return pd.Series(np.where(t < 0, pos, 1.0), index=dates).shift(1).fillna(1.0)

def stat(w, name):
    r = calc_nav(returns.fillna(0), w, comsn=COMSN)
    nav, pnl = r["nav"], r["pnl"]; n = len(nav) - 1
    ann = nav.iloc[-1] ** (12 / n) - 1; v = pnl.std(ddof=1) * np.sqrt(12)
    dd = nav / nav.cummax() - 1
    bm = hs.reindex(pnl.index).ffill().pct_change(fill_method=None).reindex(pnl.index).fillna(0)
    ex = pnl - bm; te = ex.std(ddof=1) * np.sqrt(12); ex_ann = (1 + ex).prod() ** (12 / n) - 1
    return {"方案": name, "年化": ann, "波动": v, "夏普": ann / v, "最大回撤": dd.min(),
            "Calmar": ann / abs(dd.min()), "超额": ex_ann, "IR": ex_ann / te,
            "换手": r["turnover"].mean()}, nav

base5 = {"SIZE": 0.50, "BP": 0.15, "VOL": 0.15, "DIST": 0.10, "REV": 0.10}
defA = {"SIZE": 0.40, "BP": 0.20, "VOL": 0.20, "DIST": 0.10, "REV": 0.10}
defB = {"SIZE": 0.35, "BP": 0.25, "VOL": 0.25, "DIST": 0.05, "REV": 0.10}
defC = {"SIZE": 0.40, "BP": 0.25, "VOL": 0.25, "DIST": 0.05, "REV": 0.05}

cands = {}
for tag, w in [("五因子", base5), ("防御A", defA), ("防御B", defB), ("防御C", defC)]:
    for a in [0.0, 0.3]:
        w0 = build(w, a)
        for pos in [None, 0.6]:
            name = f"{tag}" + (f"+平滑{a}" if a else "") + (f"+趋势{int(pos*100)}" if pos else "")
            if pos:
                nav0 = calc_nav(returns.fillna(0), w0, comsn=COMSN)["nav"]
                w1 = w0.mul(overlay(nav0, 6, pos), axis=0)
                cands[name] = w1
            else:
                cands[name] = w0

rows = []
for name, w in cands.items():
    s, _ = stat(w, name); rows.append(s)
tab = pd.DataFrame(rows).set_index("方案")
tab.to_csv(OUT / "factor_improve_final.csv", encoding="utf-8-sig")
print("===== 因子改良 × 平滑 × 趋势（2016-2025，N=100）=====")
print(tab.round(4).to_string())
print("\n达标 MDD > -30% 的方案:")
ok = tab[tab["最大回撤"] > -0.30]
print(ok[["年化", "夏普", "最大回撤", "Calmar", "换手"]].round(4).to_string() if len(ok) else "无")
print("\n按 Calmar 排序:")
print(tab.sort_values("Calmar", ascending=False)[["年化", "夏普", "最大回撤", "Calmar", "换手"]].head(8).round(4).to_string())
