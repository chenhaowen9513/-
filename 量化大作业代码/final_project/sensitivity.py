# -*- coding: utf-8 -*-
"""最终模型参数敏感性：股票数 N / 趋势窗口 / 降仓比例"""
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
COMSN = 0.0015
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
SC = sum(S[k] * w for k, w in {"SIZE": 0.40, "BP": 0.25, "VOL": 0.25, "DIST": 0.05, "REV": 0.05}.items())

def weights(n):
    top = (SC.rank(axis=1, ascending=False) <= n) & SC.notna()
    w = top.astype(float)
    return w.div(w.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)

def stat(w, win, pos):
    nav0 = calc_nav(returns.fillna(0), w, comsn=COMSN)["nav"]
    t = nav0.pct_change(win, fill_method=None)
    sig = pd.Series(np.where(t < 0, pos, 1.0), index=dates).shift(1).fillna(1.0)
    r = calc_nav(returns.fillna(0), w.mul(sig, axis=0), comsn=COMSN)
    nav, pnl = r["nav"], r["pnl"]; k = len(nav) - 1
    ann = nav.iloc[-1] ** (12 / k) - 1; v = pnl.std(ddof=1) * np.sqrt(12)
    dd = (nav / nav.cummax() - 1).min()
    return ann, ann / v, dd, r["turnover"].mean()

rows = []
for n in [50, 100, 150]:
    a, s_, dd, to = stat(weights(n), 6, 0.6)
    rows.append({"参数": "股票数 N", "取值": str(n), "年化": a, "夏普": s_, "最大回撤": dd, "换手": to})
for win in [3, 6, 12]:
    a, s_, dd, to = stat(weights(100), win, 0.6)
    rows.append({"参数": "趋势窗口（月）", "取值": str(win), "年化": a, "夏普": s_, "最大回撤": dd, "换手": to})
for pos in [0.7, 0.6, 0.5]:
    a, s_, dd, to = stat(weights(100), 6, pos)
    rows.append({"参数": "降仓后仓位", "取值": f"{int(pos*100)}%", "年化": a, "夏普": s_, "最大回撤": dd, "换手": to})
tab = pd.DataFrame(rows)
tab.to_csv(OUT / "sensitivity.csv", index=False, encoding="utf-8-sig")
# ---------- 样本内外绩效（供报告表 3-5 使用） ----------
def subsample_stats(w, win=6, pos=0.6):
    nav0 = calc_nav(returns.fillna(0), w, comsn=COMSN)["nav"]
    t = nav0.pct_change(win, fill_method=None)
    sig = pd.Series(np.where(t < 0, pos, 1.0), index=dates).shift(1).fillna(1.0)
    nav = calc_nav(returns.fillna(0), w.mul(sig, axis=0), comsn=COMSN)["nav"]
    out = []
    for lo, hi, tag in [("2016-02-29", "2020-12-31", "2016–2020（早期样本）"),
                        ("2021-01-29", "2025-12-31", "2021–2025（近期样本）")]:
        sub = nav.loc[lo:hi]; r = sub.pct_change(fill_method=None).dropna(); n = len(r)
        ann = (1 + r).prod() ** (12 / n) - 1
        vol = r.std(ddof=1) * np.sqrt(12)
        mdd = (sub / sub.cummax() - 1).min()
        out.append([tag, f"{ann*100:.1f}%", f"{vol*100:.1f}%", f"{ann/vol:.2f}", f"{mdd*100:.1f}%"])
    return pd.DataFrame(out, columns=["区间", "年化收益", "年化波动", "夏普", "最大回撤"])

sub_df = subsample_stats(weights(100))
sub_df.to_csv(OUT / "subsample.csv", index=False, encoding="utf-8-sig")
print(sub_df.to_string(index=False))
print(tab.round(4).to_string(index=False))
